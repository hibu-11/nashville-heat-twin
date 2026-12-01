"""
Do pavement-related hubNashville 311 requests rise on hot days? (June-August 2023; aggregates only, no records.)

    .venv/bin/python validation/rutting_extreme/hub311_pavement.py

Daily counts of (a) pothole requests, (b) all pavement requests (potholes, paving requests, sinkholes),
(c) roadwork complaints, regressed on same-day and lagged BNA daily Tmax and rainfall with day-of-week effects
(Poisson regression by IRLS; day-block bootstrap CI). Writes hub311_pavement.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
TZ = "America/Chicago"


def poisson(X, y, it=50):
    b = np.zeros(X.shape[1])
    b[-1] = np.log(max(y.mean(), 1e-3))
    for _ in range(it):
        mu = np.exp(X @ b)
        z = X @ b + (y - mu) / mu
        W = mu
        b = np.linalg.solve(X.T @ (X * W[:, None]) + 1e-8 * np.eye(X.shape[1]), X.T @ (W * z))
    return b


def main():
    e = pd.read_parquet(ROOT / "raw/events_hub311.parquet", columns=["system", "category", "time_local"])
    e["date"] = pd.to_datetime(e["time_local"]).dt.tz_convert(TZ).dt.date
    groups = {
        "potholes": e.category.str.contains("Pothole", case=False, na=False),
        "pavement_all": e.system.eq("pavement"),
        "roadwork_complaint": e.category.str.contains("Roadwork Complaint", na=False),
    }
    a = pd.read_csv(ROOT / "raw/asos_bna_hourly.csv", usecols=["valid", "tmpf", "p01i"], na_values="M")
    a["t"] = pd.to_datetime(a["valid"], utc=True).dt.tz_convert(TZ)
    a["c"] = (pd.to_numeric(a.tmpf, errors="coerce") - 32) / 1.8
    a["p"] = pd.to_numeric(a.p01i.replace("T", 0.001), errors="coerce").fillna(0)
    a["date"] = a.t.dt.date
    dly = a.groupby("date").agg(tmax=("c", "max"), rain_in=("p", "sum"))
    days = pd.date_range("2023-06-01", "2023-08-31").date
    dly = dly.reindex(days)
    res = {"period": "2023-06-01 to 2023-08-31", "days": len(days)}
    rng = np.random.default_rng(7)
    for k, m in groups.items():
        y = e[m].groupby("date").size().reindex(days).fillna(0).to_numpy(float)
        d = pd.DataFrame({"y": y, "tmax": dly.tmax.to_numpy(), "rain": dly.rain_in.to_numpy()}, index=pd.to_datetime(days))
        d["tmax3"] = d.tmax.rolling(3, min_periods=1).mean()          # mean Tmax of the day and the 2 before
        d["rain3"] = d.rain.rolling(3, min_periods=1).sum()
        d["hot"] = (d.tmax >= d.tmax.quantile(0.9)).astype(float)
        dow = pd.get_dummies(d.index.day_of_week, prefix="d", drop_first=True).astype(float).to_numpy()
        X = np.c_[d.tmax3 - d.tmax3.mean(), np.log1p(d.rain3 * 25.4), dow, np.ones(len(d))]
        b = poisson(X, d.y.to_numpy())
        bs = []
        weeks = (np.arange(len(d)) // 7)
        for _ in range(1000):
            pick = rng.choice(np.unique(weeks), len(np.unique(weeks)), replace=True)
            ii = np.concatenate([np.where(weeks == w)[0] for w in pick])
            bs.append(poisson(X[ii], d.y.to_numpy()[ii])[0])
        res[k] = {"total": int(y.sum()), "per_day_mean": round(float(y.mean()), 2),
                  "rate_ratio_per_degC_tmax3": round(float(np.exp(b[0])), 3),
                  "rr_95ci_week_block_bootstrap": [round(float(np.exp(np.percentile(bs, 2.5))), 3),
                                                   round(float(np.exp(np.percentile(bs, 97.5))), 3)],
                  "mean_on_hottest_10pct_days": round(float(d.loc[d.hot == 1, "y"].mean()), 2),
                  "mean_on_other_days": round(float(d.loc[d.hot == 0, "y"].mean()), 2)}
    res["tmax_p90_degC"] = round(float(dly.tmax.quantile(0.9)), 1)
    (OUT / "hub311_pavement.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
