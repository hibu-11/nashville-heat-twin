"""
【中文】run_all 的实时进度条（只读日志，不影响运行）。每个模拟命令在开始每个情景时打印 "[core] +X °C: N runs …"、
结束时打印 run_id；按各命令的预计耗时（上次完整运行）加权，当前情景内按已用时间插值，给出各步与总体进度和预计完成时间。
    .venv/bin/python scripts/progress.py [--every 20]

Live progress bars for pipeline.run_all, read from its logs only. Each simulation step is weighted by its expected
duration (from the last full run); within a scenario, progress is interpolated by elapsed time.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.run_all import ORDER, stages  # noqa: E402

# 【中文】每个命令的预计分钟数（完整运行；按运行次数 × 情景数 × 时段长度估算）/ expected minutes per command
EXPECT = {"tests": [0.2], "core": [85], "extremes": [0.3], "contrib": [51], "variants": [9], "validate": [7, 7],
          "tier_extreme": [95], "tier_upper": [20], "tier_none": [22], "report": [0.2] * 5, "registry": [0.1], "atlas": [0.1]}
HW_MIN = {"hw2012jun": 24}            # 【中文】2012 年热浪 12 天，其余 7 天 / the 2012 wave is 12 days, others 7
RX_START = re.compile(r"^\[core\] ([+-]\d+) °C: (\d+) runs")
RX_END = re.compile(r"^\[core\] core-\S+: ")


def expected(name: str, cmds: list) -> list[float]:
    if name in EXPECT and len(EXPECT[name]) == len(cmds):
        return EXPECT[name]
    if name.startswith("hw") or name == "heatwaves":
        return [HW_MIN.get(next((t for t in HW_MIN if t in " ".join(c)), ""), 14) for c in cmds]
    return [5.0] * len(cmds)


def bar(f: float, w: int) -> str:
    f = max(0.0, min(1.0, f))
    full = int(f * w)
    part = " ▏▎▍▌▋▊▉"[int((f * w - full) * 8)] if full < w else ""
    return "█" * full + part + " " * (w - full - len(part))


def scen_count(cmd: list) -> int:
    if "--scenarios" in cmd:
        return len(cmd[cmd.index("--scenarios") + 1].split(","))
    return 3 if any("pipeline.core" == c for c in cmd) else 1


class Track:
    def __init__(self):
        self.seen: dict[tuple, float] = {}     # 【中文】(步骤, 命令序号, 情景序号) → 开始时间 / start time of each scenario
        self.first = True                      # 【中文】监视器第一次读日志：已在进行的情景按预计耗时推算开始时间

    def stage(self, name: str, text: str | None, cmds: list, exp: list[float], start: float) -> float:
        """【中文】返回该步已完成的预计分钟数；start = 该步开始时间（估计）/ expected minutes done; start = stage start"""
        if text is None:
            return 0.0
        blocks = text.split("\n$ ")[1:]          # 【中文】run_all 在每个命令前写 "$ 命令" / one block per command
        if len(blocks) > len(cmds):              # 【中文】后面还有别的步骤的命令：本步已完成 / a later stage has started
            return sum(exp)
        got = 0.0
        for i, b in enumerate(blocks[: len(cmds)]):
            lines = b.splitlines()
            if any(RX_END.match(x) for x in lines) or (i < len(blocks) - 1):
                got += exp[i]
                continue
            ns = scen_count(cmds[i])
            per = exp[i] / ns
            k = max(0, len([x for x in lines if RX_START.match(x)]) - 1)
            key = (name, i, k)
            if key not in self.seen:
                est = start + (sum(exp[:i]) + k * per) * 60
                self.seen[key] = min(time.time(), est) if self.first else time.time()
            got += k * per + min(0.95, (time.time() - self.seen[key]) / 60 / per) * per
        return got


def find_log() -> Path | None:
    logs = sorted((ROOT / "data/logs").glob("run_all_*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    main = [p for p in logs if re.fullmatch(r"run_all_\d{8}T\d{6}(_quick)?\.log", p.name)]
    return main[0] if main else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=float, default=20)
    a = ap.parse_args()
    tr = Track()
    while True:
        log = find_log()
        if log is None:
            print("no run_all log yet")
            time.sleep(a.every)
            continue
        quick = log.stem.endswith("_quick")
        S = stages(quick)
        main_text = log.read_text(encoding="utf-8", errors="replace")
        t0 = dt.datetime.strptime(re.search(r"(\d{8}T\d{6})", log.name).group(1), "%Y%m%dT%H%M%S")
        rows, tot_exp, tot_got = [], 0.0, 0.0
        seq_start = t0.timestamp()               # 【中文】顺序步骤的开始时间按预计耗时累加 / sequential stage starts, estimated
        for g in ORDER:
            group = g if isinstance(g, tuple) else (g,)
            g_exp = []
            for s in group:
                cmds = S[s]
                exp = expected(s, cmds)
                if quick:
                    exp = [x / 15 for x in exp]
                part = log.with_name(f"{log.stem}_{s}.log")
                key = "\n$ " + " ".join(cmds[0])
                merged = f"===== {s} =====" in main_text
                if part.exists():
                    txt, start = "\n" + part.read_text(encoding="utf-8", errors="replace"), part.stat().st_birthtime
                elif key in main_text and not merged:
                    txt, start = main_text[main_text.find(key):], seq_start
                else:
                    txt, start = None, seq_start
                got = sum(exp) if merged else tr.stage(s, txt, cmds, exp, start)
                rows.append((s, got / sum(exp) if sum(exp) else 1.0, txt is not None or merged))
                tot_exp += sum(exp)
                tot_got += got
                g_exp.append(sum(exp))
            seq_start += (sum(g_exp) / 3 if len(group) > 1 else sum(g_exp)) * 60
        tr.first = False
        running = subprocess.run(["pgrep", "-f", "pipeline.run_all"], capture_output=True).returncode == 0
        finished = not running and all(f >= 0.999 for _, f, _ in rows)
        failed = not running and not finished
        frac = 1.0 if finished else tot_got / tot_exp
        el = (dt.datetime.now() - t0).total_seconds() / 60
        # 【中文】剩余时间：并行组按 3 个同时跑粗估 / remaining time, the parallel group counted as 3 at once
        par = {s for g in ORDER if isinstance(g, tuple) for s in g}
        rem = sum((1 - f) * sum(expected(s, S[s])) / (3 if s in par else 1) for s, f, _ in rows) * (1 / 15 if quick else 1)
        W = max(20, min(50, shutil.get_terminal_size((100, 30)).columns - 46))
        out = ["\033[2J\033[H", f"Nashville heat twin · run_all {'(quick) ' if quick else ''}· log {log.name}",
               f"started {t0:%H:%M} · elapsed {el:.0f} min · now {dt.datetime.now():%H:%M:%S}", ""]
        for s, f, started in rows:
            state = "done" if f >= 0.999 else ("running" if started else "waiting")
            out.append(f"  {s:13s} {bar(f, W)} {f * 100:5.1f}%  {state}")
        out += ["", f"  {'TOTAL':13s} {bar(frac, W)} {frac * 100:5.1f}%",
                ("  STOPPED before all stages finished: see the log" if failed else "  finished" if finished else
                 f"  about {rem:.0f} min left (rough), finish ≈ {(dt.datetime.now() + dt.timedelta(minutes=rem)):%H:%M}"),
                "", "  Progress is estimated from expected durations; Ctrl-C closes this view, not the run."]
        sys.stdout.write("\n".join(out) + "\n")
        sys.stdout.flush()
        if finished or failed:
            break
        time.sleep(a.every)


if __name__ == "__main__":
    main()
