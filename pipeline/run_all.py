"""
【中文】一条命令跑完骨架模型的全部结果，按依赖顺序执行，失败即停，记录每步耗时，日志写到 data/logs/。
    python -m pipeline.run_all                 # 全部（约 4–5 小时，--jobs 3）
    python -m pipeline.run_all --quick         # 每步少量运行，检查流程（约 15 分钟）
    python -m pipeline.run_all --from report   # 从某一步开始（前面的结果已在）
    python -m pipeline.run_all --only core extremes

步骤：tests → core → extremes → (极端档、三组热浪、contrib、variants、其他两档、validate 并行，默认 3 个) → report → registry → atlas。
validate 先跑下界（--lower），再跑主结果，使 data/standard/results/validation_runs.npz 是主结果的逐次运行。
core 之后的模拟步骤互不依赖，--jobs 3（默认）时同时跑三个；只有极端档是 10,000 次，8 GB 内存可承受。

Runs every stage of the core results in dependency order; stops on the first failure.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from .build import ROOT

# 【中文】实际热浪：每年 6–8 月全县平均日最高气温（网格气温场，pipeline.temperature）5 日均值最高的一段，前后各加一天
# （2026-12-01 起；之前按 BNA 选，2022 年为 6 月 21–25 日）/ hottest 5 days of county-mean daily maximum (gridded field) ± 1 day
HEATWAVES = {"hw2024aug": ("2024-08-25", "2024-08-31", "2024 Aug 26–30"),
             "hw2022jul": ("2022-07-19", "2022-07-25", "2022 Jul 20–24"),
             "hw2025aug": ("2025-08-14", "2025-08-20", "2025 Aug 15–19"),
             "hw2023aug": ("2023-08-21", "2023-08-27", "2023 Aug 22–26"),
             # 【中文】压力测试（2026-12-04）：有记录以来最热的 2012 年热浪（BNA 109 °F），URMA 之前，网格气温为重建
             # stress test: the record 2012 heat wave, before URMA; gridded temperature reconstructed (scripts/reconstruct_heatwave.py)
             "hw2012jun": ("2012-06-27", "2012-07-08", "2012 Jun 28–Jul 7 (reconstructed)")}
# 【中文】复合事件的风暴类型：hot = 高温雷暴日经验分布；derecho = 2020 年 5 月强风暴的规模与恢复曲线（压力测试）
# compound storm kinds: hot-day thunderstorms (sampled) and the 2020 derecho (stress test)
STORMS = {"storm": "hot", "derecho": "derecho2020"}


def stages(quick: bool) -> dict:
    n = (lambda full, q: str(q if quick else full))  # noqa: E731
    py = [sys.executable, "-u", "-m"]
    # 【中文】实际热浪与复合事件：+0 / +4 °C，每组 5,000 次（尾部需要更多运行，见 pipeline/tails.py）；三组分开并行
    # heat waves and compound events at +0 / +4 °C, 5,000 runs each (tails need more runs); three stages that run in parallel
    def hw(kind=None):
        return [py + ["pipeline.core", "--runs", n(5000, 60), "--scenarios", "0,4", "--start", a, "--end", b,
                      "--tag", tag + (f"_{kind}" if kind else "")] + (["--compound", "--storm", STORMS[kind]] if kind else [])
                for tag, (a, b, _) in HEATWAVES.items()]
    tier = lambda c, runs: [py + ["pipeline.core", "--runs", n(runs, 100), "--calibration", c, "--tag", f"calib_{c}"]]  # noqa: E731
    return {
        "tests": [py + ["pytest", "-q", "tests"]],
        "core": [py + ["pipeline.core", "--runs", n(10000, 100)]],
        "extremes": [py + ["pipeline.extremes", "--boot", n(500, 50)]],
        "contrib": [py + ["pipeline.contrib", "--runs", n(500, 40), "--scenarios", "2,4"]],
        "variants": [py + ["pipeline.contrib", "--variants", "--runs", n(300, 40), "--scenarios", "4"]],
        "heatwaves": hw(), "hw_storm": hw("storm"), "hw_derecho": hw("derecho"),
        # 【中文】分档（2026-12-04）：极端档是报告的最坏情况，10,000 次；风暴期恢复与未校准对照只作参照，各 2,000 次
        # tiers: the extreme tier is the reported worst case (10,000 runs); storm restoration and uncalibrated are references
        "tier_extreme": tier("extreme", 10000), "tier_upper": tier("upper", 2000), "tier_none": tier("none", 2000),
        "validate": [py + ["pipeline.validate", "--extreme", "--runs", n(300, 30)], py + ["pipeline.validate", "--runs", n(300, 30)]],
        "report": [[sys.executable, str(ROOT / "scripts/calibration_tiers.py")],
                   [sys.executable, str(ROOT / "scripts/extreme_scenarios.py")], py + ["pipeline.report"],
                   py + ["pipeline.validate", "--report-only"],
                   [sys.executable, str(ROOT / "scripts/build_results.py")]],
        "registry": [py + ["pipeline.registry"]],
        "atlas": [[sys.executable, str(ROOT / "scripts/build_atlas.py")]],
    }


ORDER = ["tests", "core", "extremes", ("tier_extreme", "hw_derecho", "heatwaves", "hw_storm", "contrib", "variants", "tier_upper",
                                      "tier_none", "validate"), "report", "registry", "atlas"]


def run_stage(name: str, cmds: list, log) -> float:
    t0 = time.time()
    for c in cmds:
        log.write(f"\n$ {' '.join(c)}\n")
        log.flush()
        p = subprocess.run(c, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        if p.returncode != 0:
            raise SystemExit(f"[run_all] {name} failed (exit {p.returncode}); see the log")
    return time.time() - t0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Run every stage of the core model results")
    ap.add_argument("--quick", action="store_true", help="few runs per stage, to check the workflow")
    ap.add_argument("--from", dest="start", help="start at this stage")
    ap.add_argument("--only", nargs="+", help="run only these stages")
    ap.add_argument("--jobs", type=int, default=3, help="parallel simulation stages after core (default 3)")
    args = ap.parse_args(argv)
    S = stages(args.quick)
    flat = [s for g in ORDER for s in (g if isinstance(g, tuple) else (g,))]
    want = set(args.only) if args.only else set(flat[flat.index(args.start):] if args.start else flat)
    bad = want - set(flat)
    if bad:
        raise SystemExit(f"unknown stages {sorted(bad)}; choose from {flat}")
    logdir = ROOT / "data/logs"
    logdir.mkdir(parents=True, exist_ok=True)
    path = logdir / f"run_all_{dt.datetime.now():%Y%m%dT%H%M%S}{'_quick' if args.quick else ''}.log"
    print(f"[run_all] log: {path}")
    t_all = time.time()
    with open(path, "w", encoding="utf-8") as log:
        for g in ORDER:
            group = [s for s in (g if isinstance(g, tuple) else (g,)) if s in want]
            if not group:
                continue
            print(f"[run_all] {' + '.join(group)} …", flush=True)
            if len(group) == 1 or args.jobs < 2:
                for s in group:
                    print(f"[run_all] {s} done in {run_stage(s, S[s], log) / 60:.1f} min", flush=True)
            else:
                # 【中文】各并行步骤写各自的日志，结束后并入总日志 / separate logs per parallel stage, merged afterwards
                parts = {s: path.with_name(f"{path.stem}_{s}.log") for s in group}
                with ThreadPoolExecutor(max_workers=args.jobs) as ex:
                    fut = {s: ex.submit(lambda s=s: run_stage(s, S[s], open(parts[s], "w", encoding="utf-8"))) for s in group}
                    for s, f in fut.items():
                        print(f"[run_all] {s} done in {f.result() / 60:.1f} min", flush=True)
                for s, p in parts.items():
                    log.write(f"\n===== {s} =====\n" + p.read_text(encoding="utf-8"))
                    p.unlink()
    print(f"[run_all] all done in {(time.time() - t_all) / 60:.1f} min")


if __name__ == "__main__":
    main()
