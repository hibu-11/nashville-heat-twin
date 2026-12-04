"""
【中文】极端情景汇总（2026-12-03）：研究重点是极端高温的危害，所以按尾部报告。
- 整个夏季（主结果、极端档）；
- 4 次实际热浪（+0 / +2 / +4 °C）；
- 同一热浪叠加复合事件：最热那天下午雷暴停电（pipeline.core --compound，停电比例按 Davidson 高温雷暴日经验分布抽样）。
每项给出就医时间增量（每次急诊就诊，分钟）的中位数、p95、p99、p99.9、最坏 5% / 1% / 0.1% 的平均，
无电人·时、医院停电小时、设备用户就诊、最坏 1% 的原因构成。
    .venv/bin/python scripts/extreme_scenarios.py
输出 site/data/twin/core/extreme_scenarios.json。

Extreme-scenario summary: season (main, extreme tier), real heat waves at +0/+2/+4 °C, and compound storm events;
tail statistics of added time to care and the cause mix of the worst 1% → extreme_scenarios.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "site/data/twin/core"
sys.path.insert(0, str(ROOT))
from pipeline.run_all import HEATWAVES  # noqa: E402
from pipeline.tails import tail_stats  # noqa: E402

CAUSES = ("heat", "device", "power", "water", "congestion")


def row(tag: str, label: str, kind: str) -> dict | None:
    s_p = CORE / tag / "summary.json"
    if not s_p.exists():
        print(f"[extreme] missing {s_p.relative_to(ROOT)}")
        return None
    s = json.loads(s_p.read_text(encoding="utf-8"))
    out = {"tag": tag or "main", "label": label, "kind": kind, "run_id": s["run_id"], "runs": s["runs"],
           "period": s["period"], "scenarios": {}}
    for sc, x in s["scenarios"].items():
        p = ROOT / "data/standard/results" / s["run_id"] / f"runs_{sc}.npz"
        z = np.load(p) if p.exists() else None
        t = z["ed:time"] if z is not None else None
        r = {"median": x["time_to_care_min"]["50"], "p95": x["time_to_care_min"]["95"],
             "p99": x["time_to_care_min"].get("99"), "p999": x["time_to_care_min"].get("99.9"),
             "mean": x["time_to_care_min"]["mean"], "max": x["time_to_care_min"].get("max"),
             "outage_share": x["share_runs_with_any_outage"], "pop_hours_mean": round(x["pop_hours"]["mean"]),
             "pop_hours_p95": round(x["pop_hours"]["95"]), "hospital_power_hours_mean": x["hospital_power_hours"]["mean"],
             "dep_visits_mean": x["dep_visits"]["mean"], "max_air_temp_c": x.get("max_air_temp_c"),
             "worst1_causes": {k: x["decomposition"]["top1"].get(k) for k in CAUSES} if "decomposition" in x else None}
        if t is not None:
            ts = tail_stats(t)
            r |= {k: ts[k] for k in ("worst5", "worst1", "worst01")} | {"p99": ts["p99"], "p999": ts["p999"]}
            r["ci"] = {k: ts[k + "_ci"] for k in ("p99", "p999", "worst5", "worst1", "worst01")}
            r["tail_runs"] = ts["tail_runs"]
        out["scenarios"][sc] = r
    f = out["scenarios"].get("+4", {})
    print(f"[extreme] {label:55s} +4 °C median {f.get('median')} p95 {f.get('p95')} worst1 {f.get('worst1')} worst0.1 {f.get('worst01')} {(f.get('ci') or {}).get('worst01')}")
    return out


def main():
    rows = [row("", "Summer 2023, main result", "season"), row("calib_extreme", "Summer 2023, extreme tier", "season")]
    for tag, (_, _, label) in HEATWAVES.items():
        rows.append(row(tag, f"Heat wave {label}", "heatwave"))
        rows.append(row(f"{tag}_storm", f"Heat wave {label} + storm on the hottest day", "compound"))
        rows.append(row(f"{tag}_derecho", f"Heat wave {label} + derecho-scale outage", "stress"))
    ev = json.loads((ROOT / "twin/evidence/hot_storm_outages.json").read_text(encoding="utf-8"))
    de = json.loads((ROOT / "twin/evidence/derecho_2020.json").read_text(encoding="utf-8"))
    out = {"note": "Added minutes per ED visit on each run's peak day. Worst 5% / 1% / 0.1% = mean over runs at or above "
                   "the 95th / 99th / 99.9th percentile. Compound runs place a thunderstorm outage at 16:00 on the hottest "
                   "day of the heat wave; its customer share is drawn from hot-day storm peaks in Davidson EAGLE-I. Derecho stress tests use "
                   "the 3 May 2020 Nashville derecho instead (34.5% of customers, restoration curve from EAGLE-I). The 2012 heat wave "
                   "predates the URMA analysis; its temperature field is reconstructed. 95% intervals from resampling runs.",
           "storm_evidence": {k: ev[k] for k in ("hot_days", "hot_days_with_thunder", "share_hot_days_with_thunder",
                                                  "peak_share_hot_thunder", "peak_customers_hot_thunder_top5")},
           "derecho_evidence": {k: de[k] for k in ("peak_customers", "peak_share", "hours_to_half", "hours_to_10pct", "hours_to_1pct", "start_local")},
           "rows": [r for r in rows if r]}
    (CORE / "extreme_scenarios.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print("[extreme] wrote site/data/twin/core/extreme_scenarios.json")


if __name__ == "__main__":
    main()
