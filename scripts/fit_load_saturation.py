"""
【中文】制冷负荷在高温段的饱和（C-P1.Ts、C-P1.g，2026-12-01 校准）。
TVA 逐小时需求（EIA-930，调整后）只取夏季工作日下午 13–18 时，每年除以 75–80 °F 时的均值；
对全县平均气温（网格气温场 pipeline.temperature，2026-12-01 起取代 BNA）做分段线性回归：Ln = a + b1·(min(T, Ts) − 85) + b2·(T − Ts)⁺（只用 85 °F 以上，曲线在更低温度是 S 形），Ts 网格搜索，g = b2 / b1。
按日自助法（重抽天）给 Ts 与 g 的 5/50/95 分位。TVA 是系统级负荷（含工业），所以只用它的「形状」（饱和点与饱和后
斜率之比），斜率 β 仍用 C-P1。
    .venv/bin/python scripts/fit_load_saturation.py

Saturation of cooling load at the hottest temperatures, from TVA hourly demand on summer weekday afternoons.
Piecewise-linear fit on county-mean gridded temperature, with a grid search over the breakpoint Ts; g = slope above Ts / slope below. Day-block bootstrap.
Only the shape is transferred to substations; the slope beta stays C-P1. Writes twin/evidence/load_saturation.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.temperature import county_hourly_warm  # noqa: E402
from pipeline.twin.cascade import c_to_f  # noqa: E402

GRID = np.arange(90.0, 99.01, 0.25)
T_LO = 85.0   # 【中文】只拟合 85 °F 以上的形状 / fit the shape above 85 °F (S-shaped curve below)


def frame() -> pd.DataFrame:
    e = pd.read_csv(ROOT / "raw/eia/eia930_tva.csv")
    t = pd.to_datetime(e["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True) - pd.Timedelta(hours=1)
    L = pd.Series(pd.to_numeric(e["Demand (MW) (Adjusted)"], errors="coerce").to_numpy(), index=t)
    import yaml
    ta = county_hourly_warm(L.index, yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8")))
    df = pd.DataFrame({"L": L, "T": c_to_f(ta.to_numpy())}, index=L.index).dropna()
    lt = df.index.tz_convert("America/Chicago")
    df = df[(lt.month.isin([6, 7, 8])) & (lt.hour >= 13) & (lt.hour <= 18) & (lt.day_of_week < 5) & (df["L"] > 1000)]
    df["year"] = df.index.year
    ref = df[(df["T"] >= 75) & (df["T"] < 80)].groupby("year")["L"].mean()
    df["Ln"] = df["L"] / df["year"].map(ref)
    df["day"] = df.index.tz_convert("America/Chicago").date
    return df[df["T"] >= T_LO].dropna()


def fit(T: np.ndarray, y: np.ndarray) -> tuple[float, float, float, float]:
    """【中文】返回 (Ts, b1, b2, g) / breakpoint, slopes and their ratio"""
    best = None
    for ts in GRID:
        X = np.column_stack([np.ones_like(T), np.minimum(T, ts) - T_LO, np.clip(T - ts, 0, None)])
        coef, res, *_ = np.linalg.lstsq(X, y, rcond=None)
        sse = float(((X @ coef - y) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, ts, coef[1], coef[2])
    _, ts, b1, b2 = best
    return ts, b1, b2, b2 / b1


def main():
    df = frame()
    ts, b1, b2, g = fit(df["T"].to_numpy(), df["Ln"].to_numpy())
    days = np.array(sorted(df["day"].unique()))
    by = {d: g_ for d, g_ in df.groupby("day")}
    r = np.random.default_rng(0)
    boot = []
    for _ in range(500):
        s = pd.concat([by[d] for d in r.choice(days, len(days))])
        boot.append(fit(s["T"].to_numpy(), s["Ln"].to_numpy()))
    boot = np.array(boot)
    p = lambda a: [round(float(x), 3) for x in np.percentile(a, [5, 50, 95])]  # noqa: E731
    out = {"source": "EIA-930 TVA hourly demand (adjusted) and county-mean gridded air temperature (pipeline.temperature, NOAA URMA 2.5 km)",
           "sample": "June–August weekday afternoons 13–18 h local, T ≥ 85 °F; demand divided by each year's mean at 75–80 °F",
           "years": [int(df["year"].min()), int(df["year"].max())], "hours": int(len(df)), "days": int(len(days)),
           "hours_at_or_above_95f": int((df["T"] >= 95).sum()),
           "model": "Ln = a + b1·(min(T, Ts) − 85) + b2·(T − Ts)⁺ on T ≥ 85 °F; g = b2 / b1",
           "Ts_f": round(float(ts), 2), "b1_per_f": round(float(b1), 4), "b2_per_f": round(float(b2), 4), "g": round(float(g), 3),
           "bootstrap_days": 500, "Ts_f_5_50_95": p(boot[:, 0]), "g_5_50_95": p(boot[:, 3]),
           "b1_5_50_95": p(boot[:, 1]), "b2_5_50_95": p(boot[:, 2]),
           "caveat": "System-level load including industry; only the shape (breakpoint and slope ratio) is transferred to substations."}
    path = ROOT / "twin/evidence/load_saturation.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
