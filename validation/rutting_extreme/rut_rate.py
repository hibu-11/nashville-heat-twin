"""
Temperature-weighted asphalt rutting rate from BNA hourly air temperature (2014-2025), to answer:
  (1) what share of a year's rut accumulation happens on the hottest day / hottest week of 2023, 2024, 2025, and how
      much more than on an ordinary summer day (short-term mechanism: softening + rapid rut accumulation);
  (2) by how much the annual (and so long-run equilibrium) asphalt rut accumulation rises at +2 / +4 degC.

    .venv/bin/python validation/rutting_extreme/rut_rate.py

Model (T3, transferred form):
  pavement temperature  T_pav(h) = T_air(h) + A * sin(solar elevation)/sin(noon elevation at summer solstice) * cloud(h)
      A = clear-sky early-afternoon pavement excess over air; central 16 degC from the local road-LST / air comparison
      (lst_vs_air.json), range 12-24 degC.
  rut rate  r(h) ∝ w(h) * T_F^1.5606 * 10^(beta * (T_F - 100))
      T_F^1.5606 = temperature term of the AASHTO MEPDG asphalt permanent-deformation model (global calibration);
      10^(beta*T_F) = increase of resilient strain as the asphalt modulus falls with temperature (beta 0.015-0.030 per
      degF, typical dynamic-modulus master-curve slope at 90-140 degF; assumption);
      w(h) = traffic share by local hour from FHWA TMAS stations in Davidson (June-Aug 2023).
Writes rut_rate.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
LAT = np.radians(36.12)
TZ = "America/Chicago"
CLOUD = {"CLR": 1.0, "SKC": 1.0, "FEW": 0.9, "SCT": 0.75, "BKN": 0.5, "OVC": 0.25, "VV": 0.2}


def load_air() -> pd.DataFrame:
    a = pd.read_csv(ROOT / "raw/asos_bna_hourly.csv", usecols=["valid", "tmpf", "skyc1"], na_values="M")
    a["t"] = pd.to_datetime(a["valid"], utc=True).dt.floor("h")
    a["c"] = (pd.to_numeric(a["tmpf"], errors="coerce") - 32) / 1.8
    a["cloud"] = a["skyc1"].map(CLOUD)
    a = a.groupby("t").agg(c=("c", "mean"), cloud=("cloud", "mean"))
    idx = pd.date_range(a.index.min(), a.index.max(), freq="h")
    a = a.reindex(idx)
    a["c"] = a["c"].interpolate(limit=6)
    a["cloud"] = a["cloud"].ffill(limit=6).fillna(0.7)
    a = a.dropna()
    return a


def solar_factor(t_utc: pd.DatetimeIndex) -> np.ndarray:
    doy = t_utc.dayofyear.to_numpy()
    hour_utc = t_utc.hour.to_numpy() + 0.5
    decl = np.radians(23.44) * np.sin(2 * np.pi * (284 + doy) / 365)
    solar_time = hour_utc - 86.78 / 15.0                    # Nashville longitude -86.78
    ha = np.radians(15 * (solar_time - 12))
    s = np.sin(LAT) * np.sin(decl) + np.cos(LAT) * np.cos(decl) * np.cos(ha)
    s_ref = np.sin(LAT) * np.sin(np.radians(23.44)) + np.cos(LAT) * np.cos(np.radians(23.44))
    return np.clip(s, 0, None) / s_ref


def traffic_weights() -> np.ndarray:
    t = pd.read_parquet(ROOT / "raw/traffic/state_tmas_hourly.parquet")
    t = t[t.metric == "hourly_volume"]
    hl = pd.to_datetime(t.time_utc, utc=True).dt.tz_convert(TZ).dt.hour
    w = t.groupby(hl).value.sum().reindex(range(24)).fillna(0).to_numpy(float)
    return w / w.mean()


def rate(Tpav_c: np.ndarray, beta: float) -> np.ndarray:
    tf = Tpav_c * 1.8 + 32
    tf = np.clip(tf, 1, None)
    return tf ** 1.5606 * 10 ** (beta * (tf - 100))


def main():
    a = load_air()
    sol = solar_factor(a.index)
    w = traffic_weights()
    hl = a.index.tz_convert(TZ)
    wh = w[hl.hour]
    day = pd.Index(hl.date)
    a["year"] = hl.year
    tmax = a.groupby(day)["c"].max()
    res = {"air_hours": int(len(a)), "years": [int(a.year.min()), int(a.year.max())],
           "traffic_weight_by_hour": [round(float(x), 2) for x in w]}

    # hottest days and hottest 7-day windows in 2023-2025
    tm = pd.Series(tmax.values, index=pd.to_datetime(tmax.index))
    hot = {}
    for y in (2023, 2024, 2025):
        s = tm[tm.index.year == y]
        top = s.sort_values(ascending=False).head(3)
        r7 = s.rolling(7).mean()
        hot[str(y)] = {"hottest_days": {str(k.date()): round(float(v), 1) for k, v in top.items()},
                       "hottest_7day_end": str(r7.idxmax().date()), "hottest_7day_mean_tmax": round(float(r7.max()), 1)}
    res["observed_extremes"] = hot
    res["days_tmax_ge_32_2C_per_year_2014_2025"] = round(float((tm >= 32.2).groupby(tm.index.year).sum()
                                                         .loc[2014:2025].mean()), 1)
    res["days_tmax_ge_35C_per_year_2014_2025"] = round(float((tm >= 35).groupby(tm.index.year).sum().loc[2014:2025].mean()), 1)
    for dT in (2, 4):
        res[f"days_tmax_ge_32_2C_per_year_plus{dT}"] = round(float((tm + dT >= 32.2).groupby(tm.index.year).sum()
                                                                .loc[2014:2025].mean()), 1)

    grid = []
    for A in (12.0, 16.0, 24.0):
        for beta in (0.015, 0.023, 0.030):
            Tp = a["c"].to_numpy() + A * sol * a["cloud"].to_numpy()
            out = {"A_degC": A, "beta_per_F": beta}
            for dT in (0, 2, 4):
                r = rate(Tp + dT, beta) * wh
                rs = pd.Series(r, index=a.index)
                dly = rs.groupby(day).sum()
                dly.index = pd.to_datetime(dly.index)
                yr = dly.groupby(dly.index.year).sum()
                full = [y for y in range(2014, 2026) if (dly.index.year == y).sum() >= 360]
                if dT == 0:
                    base_yr = yr.loc[full]
                    base_dly = dly
                    # share of a year's accumulation by the hottest day / 7 days, and excess over a median Jul-Aug day
                    per = {}
                    for y in (2023, 2024, 2025):
                        dd = dly[dly.index.year == y]
                        ja = dd[dd.index.month.isin([7, 8])]
                        hd = tm[tm.index.year == y].idxmax()
                        w7 = tm[tm.index.year == y].rolling(7).mean().idxmax()
                        d7 = dd.loc[w7 - pd.Timedelta(days=6): w7]
                        per[str(y)] = {
                            "hottest_day_share_of_year": float(dd.loc[hd] / yr.loc[y]),
                            "hottest_day_excess_share": float((dd.loc[hd] - ja.median()) / yr.loc[y]),
                            "hottest_day_rate_vs_median_julaug": float(dd.loc[hd] / ja.median()),
                            "hottest_7d_excess_share": float((d7.sum() - 7 * ja.median()) / yr.loc[y]),
                            "julaug_share_of_year": float(ja.sum() / yr.loc[y])}
                    out["observed"] = per
                else:
                    out[f"annual_rate_increase_plus{dT}"] = float((yr.loc[full] / base_yr).mean() - 1)
                    # the hottest observed day re-lived at +dT: excess vs the observed median Jul-Aug day
                    out[f"hottest_day_plus{dT}_excess_share"] = float(np.mean([
                        (dly.loc[tm[tm.index.year == y].idxmax()] - base_dly[(base_dly.index.year == y)
                                                                             & base_dly.index.month.isin([7, 8])].median())
                        / base_yr.loc[y] if y in base_yr.index else np.nan for y in (2023, 2024)]))
            grid.append(out)
    res["grid"] = grid
    c = next(g for g in grid if g["A_degC"] == 16.0 and g["beta_per_F"] == 0.023)
    lo_hi = lambda k: [min(g[k] for g in grid), max(g[k] for g in grid)]  # noqa: E731
    res["summary"] = {
        "central": {"A_degC": 16, "beta_per_F": 0.023},
        "annual_ac_rut_rate_increase_plus2": [c["annual_rate_increase_plus2"], lo_hi("annual_rate_increase_plus2")],
        "annual_ac_rut_rate_increase_plus4": [c["annual_rate_increase_plus4"], lo_hi("annual_rate_increase_plus4")],
        "per_degC_central": c["annual_rate_increase_plus4"] / 4,
        "hottest_day_excess_share_2023_2025": {y: [c["observed"][y]["hottest_day_excess_share"],
                                                   [min(g["observed"][y]["hottest_day_excess_share"] for g in grid),
                                                    max(g["observed"][y]["hottest_day_excess_share"] for g in grid)]]
                                               for y in ("2023", "2024", "2025")},
        "hottest_7d_excess_share_2023_2025": {y: [c["observed"][y]["hottest_7d_excess_share"],
                                                  [min(g["observed"][y]["hottest_7d_excess_share"] for g in grid),
                                                   max(g["observed"][y]["hottest_7d_excess_share"] for g in grid)]]
                                              for y in ("2023", "2024", "2025")},
        "hottest_day_plus4_excess_share": [c["hottest_day_plus4_excess_share"], lo_hi("hottest_day_plus4_excess_share")],
    }
    (OUT / "rut_rate.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps(res["observed_extremes"], indent=1), json.dumps(res["summary"], indent=1))
    print({k: v for k, v in res.items() if k.startswith("days")})


if __name__ == "__main__":
    main()
