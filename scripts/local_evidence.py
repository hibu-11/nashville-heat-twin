"""
【中文】本地基础设施证据（2026-12-03 数据检索）：
- NES 供电可靠性（EIA-861 Reliability，utility 13216）：含/不含重大事件日的 SAIDI、SAIFI、CAIDI，2015–2024；
  不含重大事件日的 CAIDI（每次停电平均恢复时间）用来对照停电模块的恢复时间 C-P6。
- hubNashville 311「Traffic Light Issue」投诉（2017-07 起）：6–9 月逐日数量，比较 BNA 最高气温 ≥ 95 °F 的日子与其他日子，
  并排除有雷暴的日子（NOAA WT03）——只发布汇总值（311 许可）。
- NES Fiscal Facts、Metro Water 年报与干旱管理计划中的设备和储水数字（手工摘录，注明页面）。
    .venv/bin/python scripts/local_evidence.py
输入 raw/local/（不进 git），输出 twin/evidence/local_infrastructure.json。

Local infrastructure evidence: NES reliability (EIA-861), 311 traffic-light complaints vs hot days (aggregates only),
and NES / Metro Water facility figures.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def reliability():
    r = pd.read_csv(ROOT / "raw/local/nes_eia861_reliability_2013_2024.csv", na_values=".")
    r = r[r["SAIDI_noMED"].notna()]
    cols = ["SAIDI_wMED", "SAIFI_wMED", "CAIDI_wMED", "SAIDI_noMED", "SAIFI_noMED", "CAIDI_noMED", "customers"]
    rows = {int(y): {c: (None if pd.isna(v) or v == 0 else round(float(v), 2)) for c, v in g[cols].iloc[0].items()}
            for y, g in r.groupby("data_year")}
    caidi = [v["CAIDI_noMED"] for v in rows.values() if v["CAIDI_noMED"]]
    return {"source": "EIA-861 Reliability files 2015–2024, utility 13216 (Nashville Electric Service); IEEE 1366 with and "
                      "without major event days (MED). 2024 with-MED reported as 0 (treated as missing).",
            "url": "https://www.eia.gov/electricity/data/eia861/", "by_year": rows,
            "CAIDI_noMED_min_range": [min(caidi), max(caidi)], "CAIDI_noMED_h_median": round(float(np.median(caidi)) / 60, 2)}


def signals(rng=np.random.default_rng(0)):
    s = pd.read_csv(ROOT / "raw/local/hub311_traffic_light_issue_2017_2026.csv", usecols=["Date_Time_Opened"])
    t = pd.to_datetime(s["Date_Time_Opened"], utc=True).dt.tz_convert("America/Chicago").dt.date
    daily = t.value_counts().rename("n")
    w = pd.read_csv(ROOT / "raw/noaa_BNA_daily_2017-07_2024-11.csv", usecols=["DATE", "TMAX", "WT03"])
    w["date"] = pd.to_datetime(w["DATE"]).dt.date
    w = w.set_index("date")
    d = w.join(daily, how="left").fillna({"n": 0})
    d = d[pd.to_datetime(d.index).month.isin([6, 7, 8, 9])]
    calm = d[d["WT03"].isna()]                       # 【中文】无雷暴日 / days without thunder
    hot, rest = calm[calm["TMAX"] >= 95]["n"].to_numpy(), calm[calm["TMAX"] < 95]["n"].to_numpy()
    boot = [rng.choice(hot, len(hot)).mean() / rng.choice(rest, len(rest)).mean() for _ in range(2000)]
    thunder = d[d["WT03"].notna()]["n"].mean() / calm["n"].mean()
    return {"source": "hubNashville (311) service requests, subrequest 'Traffic Light Issue', 2017-07 to 2026-12 "
                      "(27,727 requests); NOAA GHCN-Daily BNA TMAX and WT03 (thunder). Aggregates only.",
            "requests_total": int(len(s)), "days_jun_sep": int(len(d)),
            "mean_per_day_no_thunder": round(float(calm["n"].mean()), 2),
            "hot_days_tmax_ge_95F": int(len(hot)), "ratio_hot_vs_other_no_thunder": round(float(hot.mean() / rest.mean()), 3),
            "ratio_ci95": [round(float(x), 3) for x in np.percentile(boot, [2.5, 97.5])],
            "ratio_thunder_vs_no_thunder": round(float(thunder), 3)}


FACILITIES = {
    "nes": {"source": "NES Fiscal Facts FY2024 and FY2025 (nespower.com annual reports)",
            "customers_fy2025": 472930, "distribution_substations_fy2025": 195, "distribution_substations_fy2024": 201,
            "distribution_transformers_fy2025": 99864, "circuit_miles_fy2025": 6028,
            "summer_peak_kw": {"2023-08-25": 2603943, "2024-07-15": 2539414, "all_time_2007-08-09": 2712356},
            "winter_peak_kw_all_time_2025-01-22": 2840846, "circuits_eia861_2024": 512},
    "water": {"source": "Metro Water Services Drought Management Plan (2016), 2019 Annual Report, CurrentSystem summary",
              "reservoirs": 36, "storage_net_MG": 58.8, "storage_total_MG": 62.8, "average_demand_MGD": 90,
              "summer_peak_MGD": [107, 130], "peak_2019_MG": 115.07, "plants_MGD": {"Omohundro": 90, "K.R. Harrington": 90},
              "omohundro_backup_generation_MW_added_2019": 10},
    "signals": {"source": "WSMV 2025-12-13 and Kurrant (news): Lebanon Pike smart signals; Choose How You Move Signals_592 layer",
                "cabinet_battery_h": [2, 3], "signals_slated_for_upgrade": 592, "tier": "T3"},
}


def main():
    out = {"nes_reliability": reliability(), "signals_311": signals(), "facilities": FACILITIES}
    dst = ROOT / "twin/evidence/local_infrastructure.json"
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: out["nes_reliability"][k] for k in ("CAIDI_noMED_min_range", "CAIDI_noMED_h_median")}),
          json.dumps(out["signals_311"], indent=1), sep="\n")


if __name__ == "__main__":
    main()
