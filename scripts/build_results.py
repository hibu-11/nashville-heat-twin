"""
【中文】生成成果展示页面（纯英文）：把骨架模型结果、敲除贡献、极端运行、假设情景、实际热浪、复合事件与三档结果注入模板，
写出 site/results.html。页面上的数字在加载时从注入的数据计算，模型重跑后再执行本脚本即可。
    .venv/bin/python scripts/build_results.py

Builds the results page from docs/results/results.template.html and the latest model outputs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.run_all import HEATWAVES  # noqa: E402
CORE = ROOT / "site/data/twin/core"
TEMPLATE = ROOT / "docs/results/results.template.html"
OUT = ROOT / "site/results.html"
PLACEHOLDER = "  const DATA = null;   // filled by scripts/build_results.py"
SCEN_KEYS = ["thermal", "pop_hours", "max_subs_down", "signal_dark_hours", "hospital_power_hours", "hospital_water_hours",
             "water_out_hours", "indoor_no_ac_pop_hours", "indoor_outage_pop_hours", "indoor_outage_elderly_hours",
             "indoor_outage_poverty_hours", "dep_visits", "heat_visits_excess", "peak_day_extra_visits", "peak_day_open_share",
             "share_runs_with_any_failure", "share_runs_with_any_outage", "indoor_ac_max_c", "max_air_temp_c",
             "time_to_care_min", "ed_travel_increase_min", "ed_congestion_min", "ed_rutting_min", "wait_increase_min",
             "share_visits_at_cap"]


def read(p: Path):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def collect() -> dict:
    """【中文】页面用的数据切片（也供本地独立版页面使用） / the data slice the page needs"""
    s, c, v, ex = (read(CORE / n) for n in ("summary.json", "contrib.json", "contrib_variants.json", "extremes.json"))
    assert s, "site/data/twin/core/summary.json missing: run python -m pipeline.core first"
    data = {
        "run_id": s["run_id"], "created": s["created"][:10], "runs": s["runs"], "period": s["period"],
        "network": s["network"], "population": s["population_in_zones"], "elderly": s["elderly_in_zones"],
        "poverty": s["poverty_in_zones"], "validation": s["validation"], "sensitivity": s["sensitivity"][:6],
        "scenarios": {k: {f: sc[f] for f in SCEN_KEYS if f in sc} | {
            "degraded": sc["access"]["runs_with_degraded_segments"], "decomposition": sc["decomposition"]["all"]}
            for k, sc in s["scenarios"].items()},
        "contrib": {"runs": c["runs"], "relations": {k: {kk: r["contribution"][kk]["time_to_care_min"] for kk in ("+2", "+4")}
                                                     for k, r in c["relations"].items()},
                    "tiers": {k: n["tier"] for k, n in c["nodes"].items() if n.get("tier")}} if c else None,
        "variants": {"runs": v["runs"], "results": v["results"]} if v else None,
        "extremes": {"bins": ex["scenarios"]["+4"]["bins"], "chain": ex["scenarios"]["+4"]["chain"],
                     "path": {"r2": ex["scenarios"]["+4"]["path"]["r2"]["Y"],
                              "effects": [{"variable": e["variable"], "total": e["total"], "share": e.get("share_of_explained")}
                                          for e in ex["scenarios"]["+4"]["path"]["effects"]]}}
        if ex and ex.get("run_id") == s["run_id"] else None,
        "heatwaves": [],
    }
    for tag, (_, _, label) in HEATWAVES.items():
        h = read(CORE / tag / "summary.json")
        if h:
            data["heatwaves"].append({"label": label, "runs": h["runs"], "scenarios": {k: {
                "outage": x["share_runs_with_any_outage"], "pop_hours": x["pop_hours"]["mean"],
                "ttc": x["time_to_care_min"]} for k, x in h["scenarios"].items()}})
    data["heatwaves"].sort(key=lambda h: h["label"])
    # 【中文】验证：重新校准后（validation.json）与校准前（证据存档）对照，加上校准依据 / validation before and after
    hm = read(ROOT / "twin/evidence/outage_history_match.json")
    rs, ls = read(ROOT / "twin/evidence/eaglei_restoration.json"), read(ROOT / "twin/evidence/load_saturation.json")
    data["checks"] = {"after": read(CORE / "validation.json"), "before": read(ROOT / "twin/evidence/validation_precalibration.json"),
                      "history": {"share_rejected": hm["share_rejected"], "cut_c": hm["T50_cut_for_5pct_rejected"],
                                  "share_below": hm["share_runs_below_cut"]} if hm else None,
                      "calib": {"restoration": rs.get("lognormal_fit") if rs else None,
                                "load": {"Ts_f": ls["Ts_f"], "g": ls["g"]} if ls else None}}
    data["tiers"] = read(CORE / "tiers.json")
    data["extreme_scen"] = read(CORE / "extreme_scenarios.json")
    return data


def main():
    data = collect()
    t = TEMPLATE.read_text(encoding="utf-8")
    assert t.count(PLACEHOLDER) == 1, "placeholder line not found in the template"
    line = "  const DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";"
    OUT.write_text(t.replace(PLACEHOLDER, line), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} (summary {data['run_id']}, contrib {'yes' if data['contrib'] else 'no'}, "
          f"variants {'yes' if data['variants'] else 'no'}, extremes {'yes' if data['extremes'] else 'no'}, heat waves {len(data['heatwaves'])})")


if __name__ == "__main__":
    main()
