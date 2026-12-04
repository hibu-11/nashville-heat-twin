"""
【中文】复合事件证据：Nashville 高温日的雷暴停电有多大。EAGLE-I Davidson 15 分钟停电户数（减去 7 天滚动中位数背景），
按当地日期取每天的峰值；BNA 日最高气温（NOAA GHCN-Daily）与雷暴记录（WT03），6–9 月，2017-07 至 2024-11（2018 年剔除）。
- 高温日：TMAX ≥ 91 °F（≈ 33 °C）；风暴：当天有雷暴。
- 输出：高温日中有雷暴的比例；高温雷暴日的峰值停电户数占比（NES 用户总数）分布；作为复合情景（pipeline.core --compound）
  抽样的经验分布。只发布汇总值。
    .venv/bin/python scripts/hot_storm_outages.py
输出 twin/evidence/hot_storm_outages.json。

Compound-event evidence: peak share of customers out on hot (TMAX >= 91 F) days with thunder, Davidson EAGLE-I.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
HOT_F = 91.0


def main():
    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    oc = next(d for d in cfg["datasets"] if d["id"] == "eaglei_davidson")
    n_cust = float(oc["customers_total"])
    tz = cfg["project"].get("timezone", "America/Chicago")
    e = pd.read_csv(ROOT / "raw/eaglei/eaglei_davidson_2014_2025.csv", parse_dates=["run_start_time"])
    s = e.set_index(pd.DatetimeIndex(e["run_start_time"]).tz_localize("UTC").tz_convert(tz))["customers_out"]
    s = s.resample("15min").max().fillna(0)
    bg = s.rolling("7D", min_periods=96).median().fillna(0)
    ex = (s - bg).clip(lower=0)
    peak = ex.groupby(ex.index.date).max()
    w = pd.read_csv(ROOT / "raw/noaa_BNA_daily_2017-07_2024-11.csv", usecols=["DATE", "TMAX", "WT03"])
    w.index = pd.to_datetime(w["DATE"]).dt.date
    d = w.join(peak.rename("peak"), how="inner")
    dts = pd.to_datetime(pd.Series(d.index, index=d.index))
    d = d[dts.dt.month.isin([6, 7, 8, 9]) & (dts.dt.year != 2018)]
    hot = d[d["TMAX"] >= HOT_F]
    hs = hot[hot["WT03"].notna()]
    hc = hot[hot["WT03"].isna()]
    share = (hs["peak"] / n_cust).to_numpy()
    q = lambda a: {f"p{p}": round(float(np.percentile(a, p)), 5) for p in (10, 25, 50, 75, 90, 95, 99)} | {  # noqa: E731
        "max": round(float(a.max()), 5), "mean": round(float(a.mean()), 5)}
    out = {"source": "EAGLE-I county customers out (eaglei2023), Davidson FIPS 47037, minus 7-day rolling median; "
                     "NOAA GHCN-Daily BNA TMAX and WT03; June–September 2017-07 to 2024-11, 2018 excluded",
           "customers_total": n_cust, "hot_threshold_F": HOT_F,
           "hot_days": int(len(hot)), "hot_days_with_thunder": int(len(hs)),
           "share_hot_days_with_thunder": round(len(hs) / len(hot), 3),
           "peak_share_hot_thunder": q(share), "peak_share_hot_calm": q((hc["peak"] / n_cust).to_numpy()),
           "peak_customers_hot_thunder_top5": sorted([int(x) for x in hs["peak"]], reverse=True)[:5],
           "samples_peak_share_hot_thunder": [round(float(x), 6) for x in np.sort(share)]}
    dst = ROOT / "twin/evidence/hot_storm_outages.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "samples_peak_share_hot_thunder"}, indent=1))


if __name__ == "__main__":
    main()
