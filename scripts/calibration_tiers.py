"""
【中文】三档报告（2026-12-01）：主结果（恢复时长 + 负荷饱和两项校准，不做脆弱性筛选）、下界（再加历史匹配筛选 C-P3.T50min）、
上界（主结果 + 风暴期恢复时长，抢修力量不足）、对照（未校准，已被验证否定）。从各档 summary.json 指向的逐次运行结果
（data/standard/results/<run_id>/runs_<情景>.npz）计算就医时间的中位数、p95、均值、最坏 5% 与最坏 1% 的平均，
写到 site/data/twin/core/tiers.json，供 pipeline.report、结果页、PPT 使用。
    .venv/bin/python scripts/calibration_tiers.py

Calibration tiers: main, lower bound, upper bound and the rejected uncalibrated reference → tiers.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import sys

ROOT_ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_))
from pipeline.tails import tail_stats  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "site/data/twin/core"
TIERS = [("main", "Main result", "", "Evidence-based parameters (2026-12-03): fitted restoration and load saturation; transformer, water, indoor and ED parameters from data and literature"),
         ("upper", "Storm-stretched restoration", "calib_upper", "Main + restoration drawn from storm-period outages (crews stretched)"),
         ("extreme", "Extreme (worst case consistent with observations)", "calib_extreme", "Pessimistic transformer priors (K_design 0.70–1.00, θ50 130–150 °C, σ 5–12 K), filtered by history matching against 2015–2025 outages, with storm-period restoration"),
         ("none", "Uncalibrated (rejected)", "calib_none", "Original parameters: 3× too long restoration, unbounded cooling load, pessimistic transformer priors without the history-matching filter")]


def main():
    out = {"note": "Added minutes per ED visit on each run's peak day. Worst 5% / 1% / 0.1% = mean over runs at or above the 95th / 99th / 99.9th percentile; 95% intervals from resampling runs (pipeline/tails.py).",
           "tiers": []}
    for key, label, tag, desc in TIERS:
        s_p = CORE / tag / "summary.json"
        if not s_p.exists():
            print(f"[tiers] {key}: missing {s_p.relative_to(ROOT)}")
            continue
        s = json.loads(s_p.read_text(encoding="utf-8"))
        row = {"key": key, "label": label, "description": desc, "run_id": s["run_id"], "runs": s["runs"], "scenarios": {}}
        for sc, x in s["scenarios"].items():
            p = ROOT / "data/standard/results" / s["run_id"] / f"runs_{sc}.npz"
            t = np.load(p)["ed:time"] if p.exists() else None
            ts = tail_stats(t, nd=1) if t is not None else {}
            row["scenarios"][sc] = {
                "median": x["time_to_care_min"]["50"], "p95": x["time_to_care_min"]["95"], "mean": x["time_to_care_min"]["mean"],
                **{k: ts.get(k) for k in ("worst5", "worst1", "worst01", "p99", "p999")},
                "ci": {k: ts.get(k + "_ci") for k in ("worst5", "worst1", "worst01", "p99", "p999")},
                "outage_share": x["share_runs_with_any_outage"], "pop_hours": round(x["pop_hours"]["mean"]),
                "dep_visits": x["dep_visits"]["mean"], "share_visits_at_cap": x["share_visits_at_cap"]["mean"]}
        out["tiers"].append(row)
        f = row["scenarios"].get("+4", {})
        print(f"[tiers] {label:26s} +4 °C median {f.get('median')} p95 {f.get('p95')} worst1 {f.get('worst1')} {f.get('ci', {}).get('worst1')} worst0.1 {f.get('worst01')} {f.get('ci', {}).get('worst01')}")
    (CORE / "tiers.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("[tiers] wrote site/data/twin/core/tiers.json")


if __name__ == "__main__":
    main()
