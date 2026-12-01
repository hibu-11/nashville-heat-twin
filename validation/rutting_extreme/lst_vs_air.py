"""
Check whether road surface temperature (hourly LST frames, July 2023) tracks BNA air temperature, i.e. whether
"pavement temperature rises one-for-one with air temperature" (the twin's assumption for C-T8) is supported locally.

    .venv/bin/python validation/rutting_extreme/lst_vs_air.py

Road pixels = LST sampled at the midpoints of road segments (raw/nashville_roads_lst_full). Pixel-identical frames
(known duplicates) are dropped. Writes lst_vs_air.json (aggregates only).
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent


def asos_hourly() -> pd.Series:
    a = pd.read_csv(ROOT / "raw/asos_bna_hourly.csv", usecols=["valid", "tmpf"], na_values="M")
    a["t"] = pd.to_datetime(a["valid"], utc=True)          # ASOS 'valid' is UTC
    a["c"] = (pd.to_numeric(a["tmpf"], errors="coerce") - 32) / 1.8
    return a.set_index("t")["c"].dropna()


def main():
    roads = gpd.read_file(ROOT / "raw/nashville_roads_lst_full.shp").to_crs(32616)
    mid = roads.geometry.interpolate(0.5, normalized=True)
    xy = list(zip(mid.x, mid.y))
    air = asos_hourly()
    rows, seen = [], {}
    for f in sorted((ROOT / "raw/lst_hourly_2023").glob("LST10m_2023-07-*_UTC*.tif")):
        m = re.search(r"(2023-07-\d\d)_UTC(\d\d)", f.name)
        t = pd.Timestamp(f"{m.group(1)} {m.group(2)}:00", tz="UTC")
        with rasterio.open(f) as r:
            arr = r.read(1)
            h = hashlib.md5(arr.tobytes()).hexdigest()
            v = np.array([x[0] for x in r.sample(xy)], float) - 273.15
        dup = h in seen
        seen.setdefault(h, f.name)
        v = v[np.isfinite(v) & (v > -50)]
        near = air[(air.index >= t - pd.Timedelta("40min")) & (air.index <= t + pd.Timedelta("40min"))]
        rows.append({"frame": f.name, "utc": t, "dup": dup, "valid_share": len(v) / len(xy),
                     "road_p50": np.median(v) if len(v) else np.nan, "road_p90": np.percentile(v, 90) if len(v) else np.nan,
                     "air": near.mean() if len(near) else np.nan})
    d = pd.DataFrame(rows)
    d["hour_local"] = d.utc.dt.tz_convert("America/Chicago").dt.hour
    ok = d[~d.dup & (d.valid_share > 0.5) & d.air.notna()]
    d["excess"] = d.road_p50 - d.air
    ok = ok.assign(excess=ok.road_p50 - ok.air)
    by_h = ok.groupby("hour_local").agg(n=("excess", "size"), road_p50=("road_p50", "mean"), air=("air", "mean"),
                                        excess=("excess", "mean")).round(2)
    # slope of road LST on air across frames, with hour-of-day fixed effects
    D = ok[["road_p50", "air"]] - ok.groupby("hour_local")[["road_p50", "air"]].transform("mean")
    slope = float((D.road_p50 * D.air).sum() / (D.air ** 2).sum())
    # simple frame bootstrap
    rng = np.random.default_rng(1)
    bs = []
    for _ in range(2000):
        s = D.sample(len(D), replace=True, random_state=int(rng.integers(1e9)))
        bs.append((s.road_p50 * s.air).sum() / (s.air ** 2).sum())
    res = {"frames_total": int(len(d)), "frames_duplicate": int(d.dup.sum()), "frames_used": int(len(ok)),
           "by_local_hour": by_h.reset_index().to_dict(orient="records"),
           "road_minus_air_daytime_mean_degC": round(float(ok.excess.mean()), 2),
           "slope_road_lst_on_air_within_hour": round(slope, 2),
           "slope_95ci": [round(float(np.percentile(bs, 2.5)), 2), round(float(np.percentile(bs, 97.5)), 2)],
           "note": "Road LST is a 10 m modelled surface temperature (median over road-segment midpoints), "
                   "not a measured pavement temperature at rutting depth."}
    (OUT / "lst_vs_air.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res, indent=2, default=float))


if __name__ == "__main__":
    main()
