"""Heat and police-reported traffic crashes in Davidson County (Metro Nashville, 2019-01 .. 2026-11).

Daily crash counts vs BNA daily maximum temperature (GHCN-Daily USW00013897), quasi-Poisson time-series
regression with Newey-West (lag 7) standard errors; controls: day of week, year x month fixed effects (season,
trend, COVID-19 level shift), federal holidays (+ Dec 24, Dec 31, day after Thanksgiving), precipitation bins,
snowfall, freezing precipitation / snow hours and fog hours from BNA ASOS. Also: warm-season (May-Sep)
threshold models, heat-wave definitions, lags, crash types, time-of-day windows, and TMAS traffic volume
(exposure) on hot days in Jun-Aug 2023. Writes results_crash_model.json (aggregates only).

    ~/Downloads/nashville-heat-twin/.venv/bin/python validation/heat_crashes/analyze_crashes.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from glm import negbin, quasi_poisson  # noqa: E402

TZ = "America/Chicago"
START, END = "2019-01-01", "2026-11-22"
BINS = [-60, 40, 50, 60, 70, 80, 85, 90, 95, 200]
LABELS = ["lt40", "40_50", "50_60", "60_70", "70_80", "80_85", "85_90", "90_95", "ge95"]
REF = "70_80"
F2C = 5 / 9


# ----------------------------------------------------------------------------------------------- data
def crashes():
    d = pd.read_parquet(HERE / "data" / "crashes_raw.parquet")
    t = d["Date_and_Time"].dt.tz_convert(TZ)
    d = d.assign(t=t, date=t.dt.tz_localize(None).dt.normalize(), hour=t.dt.hour,
                 midnight=(t.dt.hour == 0) & (t.dt.minute == 0))
    inj = d["Number_of_Injuries"].fillna(0) > 0
    fat = d["Number_of_Fatalities"].fillna(0) > 0
    ctype = d["Collision_Type_Description"].fillna("")
    d["injury"] = inj | fat
    d["fatal"] = fat
    d["pdo"] = ~(inj | fat)
    d["single"] = ctype.str.startswith("NOT COLLISION")
    d["rear_end"] = ctype.isin(["Front to Rear", "REAR END"])
    d["angle"] = ctype.eq("ANGLE")
    d["hit_run"] = d["Hit_and_Run"].eq("Y")
    hv = d["hour"].where(~d["midnight"])
    d["am_peak"] = hv.between(6, 9)
    d["midday"] = hv.between(10, 14)
    d["pm_peak"] = hv.between(15, 18)
    d["evening"] = hv.between(19, 23)
    d["night"] = hv.between(1, 5)
    return d


def weather():
    g = pd.read_csv(HERE / "data" / "ghcnd_bna_daily.csv", parse_dates=["DATE"]).rename(columns=str.lower)
    g = g.rename(columns={"date": "date"})[["date", "tmax", "tmin", "prcp", "snow"]]
    a = pd.concat([pd.read_csv(ROOT / "raw" / "asos_bna_hourly.csv"),
                   pd.read_csv(HERE / "data" / "asos_bna_hourly_2026.csv")], ignore_index=True)
    a["valid"] = pd.to_datetime(a["valid"], utc=True).dt.tz_convert(TZ)
    a["date"] = a["valid"].dt.tz_localize(None).dt.normalize()
    wx = a["wxcodes"].fillna("M").astype(str)
    a["ice"] = wx.str.contains(r"FZ|SN|PL|IC|GS", regex=True)
    a["fog"] = wx.str.contains(r"FG", regex=True)
    a["tmpf"] = pd.to_numeric(a["tmpf"], errors="coerce")
    a["dwpf"] = pd.to_numeric(a["dwpf"], errors="coerce")
    aw = a.groupby("date").agg(ice_h=("ice", "sum"), fog_h=("fog", "sum"), dwpf=("dwpf", "mean"),
                               t_asos_max=("tmpf", "max"))
    return g.merge(aw, left_on="date", right_index=True, how="left")


def holidays(dates):
    h = set(USFederalHolidayCalendar().holidays(dates.min(), dates.max()))
    out = dates.isin(h)
    md = dates.dt.strftime("%m-%d")
    out |= md.isin(["12-24", "12-31"])
    thanks = [d + pd.Timedelta(days=1) for d in h if d.month == 11 and d.day >= 22]
    out |= dates.isin(thanks)
    return out.astype(float)


def daily_frame(c, w):
    days = pd.DataFrame({"date": pd.date_range(START, END, freq="D")})
    cols = ["injury", "fatal", "pdo", "single", "rear_end", "angle", "hit_run", "am_peak", "midday", "pm_peak",
            "evening", "night"]
    agg = c.groupby("date").agg(all=("Accident_Number", "size"), **{k: (k, "sum") for k in cols})
    df = days.merge(agg, left_on="date", right_index=True, how="left").fillna(0)
    df = df.merge(w, on="date", how="left")
    df["prcp"] = df["prcp"].fillna(0)
    df["tbin"] = pd.cut(df["tmax"], BINS, right=False, labels=LABELS).astype(str)
    df["dow"] = df["date"].dt.dayofweek
    df["ym"] = df["date"].dt.strftime("%Y-%m")
    df["hol"] = holidays(df["date"])
    df["p1"] = ((df["prcp"] > 0) & (df["prcp"] <= 0.1)).astype(float)
    df["p2"] = ((df["prcp"] > 0.1) & (df["prcp"] <= 0.5)).astype(float)
    df["p3"] = (df["prcp"] > 0.5).astype(float)
    df["snow_d"] = (df["snow"].fillna(0) > 0).astype(float)
    df["ice_d"] = (df["ice_h"].fillna(0) > 0).astype(float)
    df["fog_d"] = (df["fog_h"].fillna(0) >= 3).astype(float)
    df["tmax_l1"] = df["tmax"].shift(1)
    df["prcp_l1"] = (df["prcp"].shift(1).fillna(0) > 0.1).astype(float)
    return df


# --------------------------------------------------------------------------------------------- design
def design(df, extra: dict[str, np.ndarray], ym=True):
    X = {"const": np.ones(len(df))}
    for k in range(1, 7):
        X[f"dow{k}"] = (df["dow"] == k).astype(float).to_numpy()
    if ym:
        for m in sorted(df["ym"].unique())[1:]:
            X[f"ym{m}"] = (df["ym"] == m).astype(float).to_numpy()
    for k in ("hol", "p1", "p2", "p3", "snow_d", "ice_d", "fog_d", "prcp_l1"):
        X[k] = df[k].to_numpy(float)
    X |= {k: np.asarray(v, float) for k, v in extra.items()}
    names = [k for k, v in X.items() if np.ptp(v) > 0 or k == "const"]
    return np.column_stack([X[k] for k in names]), names


def bins_extra(df, prefix="t", col="tbin"):
    return {f"{prefix}_{l}": (df[col] == l).astype(float).to_numpy() for l in LABELS if l != REF}


def fmt(r, nd=3):
    return {k: (round(v, nd) if isinstance(v, float) else v) for k, v in r.items()}


def pct(r):
    return f"{100 * (r['rr'] - 1):+.1f}% [{100 * (r['lo'] - 1):+.1f}, {100 * (r['hi'] - 1):+.1f}]"


# ---------------------------------------------------------------------------------------------- main
def main():
    c = crashes()
    w = weather()
    df = daily_frame(c, w)
    out = {"data": {}, "full_year_bins": {}, "warm_season": {}, "outcomes": {}, "time_of_day": {}, "lags": {},
           "sensitivity": {}, "exposure_tmas_2023": {}, "notes": []}
    out["data"] = {"crash_records": int(len(c)), "days": int(len(df)), "period": [START, END],
                   "mean_daily_crashes": round(float(df["all"].mean()), 2),
                   "mean_daily_crashes_may_sep": round(float(df.loc[df.date.dt.month.between(5, 9), "all"].mean()), 2),
                   "share_time_exactly_midnight": round(float(c["midnight"].mean()), 4),
                   "share_injury_or_fatal": round(float(c["injury"].mean()), 4),
                   "fatal_crashes": int(c["fatal"].sum()),
                   "days_by_tmax_bin": df["tbin"].value_counts().reindex(LABELS).astype(int).to_dict()}

    # 1. full-year, Tmax bins (reference 70-80 F)
    X, names = design(df, bins_extra(df))
    f = quasi_poisson(X, df["all"].to_numpy(), names)
    nb = negbin(X, df["all"].to_numpy(), names)
    out["full_year_bins"] = {"reference": "Tmax 70-79 F (21.1-26.6 C)", "dispersion": round(f.info["dispersion"], 2),
                             "nb_alpha": round(nb.info["alpha"], 4),
                             "rr_quasi_poisson_hac": {l: fmt(f.rr(f"t_{l}")) for l in LABELS if l != REF},
                             "rr_negbin": {l: fmt(nb.rr(f"t_{l}")) for l in LABELS if l != REF}}
    print("Full-year bins (QP-HAC):")
    for l in LABELS:
        if l != REF:
            print(f"  {l:>6}: {pct(f.rr('t_' + l))}   NB {pct(nb.rr('t_' + l))}")

    # 2. warm season May-Sep: categories, threshold slope, heat waves, top percentiles
    ws = df[df["date"].dt.month.between(5, 9)].reset_index(drop=True)
    q = ws["tmax"].quantile([0.95, 0.99]).to_dict()
    hot95 = ws["tmax"] >= q[0.95]
    hw = (hot95 & (hot95.shift(1, fill_value=False) | hot95.shift(-1, fill_value=False)))
    ws_ref = ws["tmax"] < 90
    defs = {
        "moderate_90_94F": ((ws["tmax"] >= 90) & (ws["tmax"] < 95)),
        "extreme_ge95F": (ws["tmax"] >= 95),
    }
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()})
    f2 = quasi_poisson(X, ws["all"].to_numpy(), names)
    out["warm_season"] = {"days": int(len(ws)), "tmax_p95_F": q[0.95], "tmax_p99_F": q[0.99],
                          "days_moderate_90_94F": int(defs["moderate_90_94F"].sum()),
                          "days_extreme_ge95F": int(defs["extreme_ge95F"].sum()),
                          "reference": "May-Sep days with Tmax < 90 F",
                          "rr_moderate_90_94F": fmt(f2.rr("moderate_90_94F")),
                          "rr_extreme_ge95F": fmt(f2.rr("extreme_ge95F"))}
    print("Warm season: moderate", pct(f2.rr("moderate_90_94F")), "extreme", pct(f2.rr("extreme_ge95F")))
    for key, ind in {"top5pct_ge_p95": hot95, "top1pct_ge_p99": ws["tmax"] >= q[0.99],
                     "heatwave_2d_ge_p95": hw}.items():
        X, names = design(ws, {"ind": ind.astype(float)})
        r = quasi_poisson(X, ws["all"].to_numpy(), names).rr("ind")
        out["warm_season"][f"rr_{key}"] = fmt(r) | {"days": int(ind.sum())}
        print(f"  {key} (n={int(ind.sum())}): {pct(r)}")
    # linear-above-threshold (hinge) models, per degree C
    for knot in (85, 90):
        h = np.maximum(ws["tmax"] - knot, 0)
        lo = np.minimum(ws["tmax"], knot)
        X, names = design(ws, {"t_below": lo, "t_above": h})
        fh = quasi_poisson(X, ws["all"].to_numpy(), names)
        out["warm_season"][f"hinge_{knot}F"] = {"rr_per_C_above": fmt(fh.rr("t_above", scale=1 / F2C)),
                                                "rr_per_C_below": fmt(fh.rr("t_below", scale=1 / F2C)),
                                                "log_per_F_above": float(fh.b[names.index("t_above")]),
                                                "se_per_F_above": float(fh.se[names.index("t_above")])}
        print(f"  hinge {knot}F: per C above {pct(fh.rr('t_above', 1 / F2C))}, below {pct(fh.rr('t_below', 1 / F2C))}")
    # linear in Tmax over the warm season (for extrapolation to warming)
    X, names = design(ws, {"tmax": ws["tmax"]})
    fl = quasi_poisson(X, ws["all"].to_numpy(), names)
    out["warm_season"]["linear_per_C"] = fmt(fl.rr("tmax", scale=1 / F2C)) | {
        "log_per_F": float(fl.b[names.index("tmax")]), "se_per_F": float(fl.se[names.index("tmax")])}
    print("  linear per C (warm season):", pct(fl.rr("tmax", 1 / F2C)))

    # 3. crash types and time-of-day windows (warm season, moderate / extreme vs < 90 F)
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()})
    for y in ("injury", "pdo", "single", "rear_end", "angle", "hit_run", "fatal"):
        fy = quasi_poisson(X, ws[y].to_numpy(), names)
        out["outcomes"][y] = {"mean_per_day": round(float(ws[y].mean()), 2),
                              "rr_moderate": fmt(fy.rr("moderate_90_94F")), "rr_extreme": fmt(fy.rr("extreme_ge95F"))}
        print(f"  {y:>8}: mod {pct(fy.rr('moderate_90_94F'))}  ext {pct(fy.rr('extreme_ge95F'))}")
    for y in ("night", "am_peak", "midday", "pm_peak", "evening"):
        fy = quasi_poisson(X, ws[y].to_numpy(), names)
        out["time_of_day"][y] = {"mean_per_day": round(float(ws[y].mean()), 2),
                                 "rr_moderate": fmt(fy.rr("moderate_90_94F")), "rr_extreme": fmt(fy.rr("extreme_ge95F"))}
        print(f"  {y:>8}: mod {pct(fy.rr('moderate_90_94F'))}  ext {pct(fy.rr('extreme_ge95F'))}")
    out["time_of_day"]["hours"] = {"night": "01-05", "am_peak": "06-09", "midday": "10-14", "pm_peak": "15-18",
                                   "evening": "19-23", "note": "records time-stamped exactly 00:00 excluded"}

    # 4. lags: extreme today / yesterday / two days ago (warm season)
    ext = (ws["tmax"] >= 95).astype(float)
    X, names = design(ws.iloc[2:].reset_index(drop=True),
                      {"ext_l0": ext.iloc[2:].to_numpy(), "ext_l1": ext.shift(1).iloc[2:].to_numpy(),
                       "ext_l2": ext.shift(2).iloc[2:].to_numpy()})
    fl = quasi_poisson(X, ws["all"].iloc[2:].to_numpy(), names)
    out["lags"] = {k: fmt(fl.rr(k)) for k in ("ext_l0", "ext_l1", "ext_l2")} | {
        "cumulative_l0_2": fmt(fl.lincomb({"ext_l0": 1, "ext_l1": 1, "ext_l2": 1}))}
    print("  lags:", {k: pct(fl.rr(k)) for k in ("ext_l0", "ext_l1", "ext_l2")})
    # hot nights (Tmin >= 75 F) given Tmax categories
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()} | {"hot_night": (ws["tmin"] >= 75).astype(float)})
    out["lags"]["hot_night_tmin_ge75F"] = fmt(quasi_poisson(X, ws["all"].to_numpy(), names).rr("hot_night")) | {
        "days": int((ws["tmin"] >= 75).sum())}

    # 5. sensitivity: drop 2020; humid heat (mean dew point); NB; without year-month FE (month + year only)
    w2 = ws[ws["date"].dt.year != 2020].reset_index(drop=True)
    d2 = {k: v[ws["date"].dt.year != 2020].reset_index(drop=True) for k, v in defs.items()}
    X, names = design(w2, {k: v.astype(float) for k, v in d2.items()})
    fs = quasi_poisson(X, w2["all"].to_numpy(), names)
    out["sensitivity"]["drop_2020"] = {"rr_moderate": fmt(fs.rr("moderate_90_94F")), "rr_extreme": fmt(fs.rr("extreme_ge95F"))}
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()})
    fn = negbin(X, ws["all"].to_numpy(), names)
    out["sensitivity"]["negbin"] = {"rr_moderate": fmt(fn.rr("moderate_90_94F")), "rr_extreme": fmt(fn.rr("extreme_ge95F")),
                                    "alpha": round(fn.info["alpha"], 4)}
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()} | {"dwpf": ws["dwpf"].fillna(ws["dwpf"].mean())})
    fd = quasi_poisson(X, ws["all"].to_numpy(), names)
    out["sensitivity"]["adjust_dewpoint"] = {"rr_moderate": fmt(fd.rr("moderate_90_94F")), "rr_extreme": fmt(fd.rr("extreme_ge95F"))}
    # weekdays only (commute exposure more stable)
    wk = ws["dow"] < 5
    w3 = ws[wk].reset_index(drop=True)
    X, names = design(w3, {k: v[wk].reset_index(drop=True).astype(float) for k, v in defs.items()})
    fw = quasi_poisson(X, w3["all"].to_numpy(), names)
    out["sensitivity"]["weekdays_only"] = {"rr_moderate": fmt(fw.rr("moderate_90_94F")), "rr_extreme": fmt(fw.rr("extreme_ge95F"))}
    print("  sensitivity:", {k: pct(v["rr_extreme"]) for k, v in out["sensitivity"].items()})

    # 6. exposure: TMAS hourly volumes Jun-Aug 2023 (6 Davidson stations)
    out["exposure_tmas_2023"] = exposure(df)

    # hour-of-day profile of crashes on warm-season days (for the delay model) and day-type means
    wsc = c[c["date"].dt.month.between(5, 9) & ~c["midnight"]]
    prof = wsc["hour"].value_counts(normalize=True).reindex(range(24), fill_value=0)
    out["crash_hour_profile_may_sep"] = [round(float(x), 4) for x in prof]
    out["baseline_mean_daily_crashes_may_sep_lt90F"] = round(float(ws.loc[ws_ref, "all"].mean()), 2)
    # predicted baseline for an extreme-heat day with heat removed (model-based counterfactual mean)
    X, names = design(ws, {k: v.astype(float) for k, v in defs.items()})
    f2 = quasi_poisson(X, ws["all"].to_numpy(), names)
    e = defs["extreme_ge95F"].to_numpy()
    mu0 = f2.mu[e] / np.exp(f2.b[names.index("extreme_ge95F")])
    out["counterfactual_mean_crashes_on_extreme_days_without_heat"] = round(float(mu0.mean()), 2)
    out["observed_mean_crashes_on_extreme_days"] = round(float(ws.loc[e, "all"].mean()), 2)
    out["severity_mix_may_sep"] = {"pdo": round(float(wsc["pdo"].mean()), 4),
                                   "injury_nonfatal": round(float((wsc["injury"] & ~wsc["fatal"]).mean()), 4),
                                   "fatal": round(float(wsc["fatal"].mean()), 5)}
    out["tmax_extreme_days_mean_F"] = round(float(ws.loc[e, "tmax"].mean()), 2)
    out["tmax_extreme_days_distribution_F"] = ws.loc[e, "tmax"].value_counts().sort_index().astype(int).to_dict()
    out["notes"].append("Quasi-Poisson with Newey-West lag-7 sandwich SEs; NB2 fits given as checks.")
    (HERE / "results_crash_model.json").write_text(json.dumps(out, indent=1, default=float))
    print("wrote results_crash_model.json")


def exposure(df):
    t = pd.read_parquet(ROOT / "raw" / "traffic" / "state_tmas_hourly.parquet")
    t["date"] = t["time_local"].dt.tz_localize(None).dt.normalize()
    t["hour"] = t["time_local"].dt.hour
    k = ["system_id", "direction", "lane", "date"]
    d = t.groupby(k).agg(vol=("value", "sum"), n=("hour", "nunique")).reset_index()
    d = d[(d["n"] == 24) & (d["vol"] > 0)]
    d = d.merge(df[["date", "tmax", "dow", "hol", "p1", "p2", "p3"]], on="date", how="left")
    d["unit"] = d["system_id"] + "_" + d["direction"].astype(str) + "_" + d["lane"].astype(str)
    # drop unit-days far below the unit median (counter outages)
    d = d[d["vol"] > 0.3 * d.groupby("unit")["vol"].transform("median")]
    y = np.log(d["vol"].to_numpy())
    X = {"const": np.ones(len(d))}
    for u in sorted(d["unit"].unique())[1:]:
        X[u] = (d["unit"] == u).astype(float).to_numpy()
    for kk in range(1, 7):
        X[f"dow{kk}"] = (d["dow"] == kk).astype(float).to_numpy()
    for kk in ("hol", "p1", "p2", "p3"):
        X[kk] = d[kk].to_numpy(float)
    X["moderate"] = ((d["tmax"] >= 90) & (d["tmax"] < 95)).astype(float).to_numpy()
    X["extreme"] = (d["tmax"] >= 95).astype(float).to_numpy()
    names = [n for n in X if np.ptp(X[n]) > 0 or n == "const"]
    M = np.column_stack([X[n] for n in names])
    b = np.linalg.lstsq(M, y, rcond=None)[0]
    r = y - M @ b
    # cluster-robust by date (all stations share the day's weather)
    bread = np.linalg.pinv(M.T @ M)
    S = np.zeros((M.shape[1], M.shape[1]))
    for _, idx in d.reset_index(drop=True).groupby("date").indices.items():
        s = M[idx].T @ r[idx]
        S += np.outer(s, s)
    V = bread @ S @ bread
    res = {"units": int(d["unit"].nunique()), "stations": int(d["system_id"].nunique()), "unit_days": int(len(d)),
           "days": int(d["date"].nunique()),
           "days_extreme_ge95F": int(d.loc[d["tmax"] >= 95, "date"].nunique()),
           "days_moderate_90_94F": int(d.loc[(d["tmax"] >= 90) & (d["tmax"] < 95), "date"].nunique())}
    for n in ("moderate", "extreme"):
        i = names.index(n)
        e, s = b[i], np.sqrt(V[i, i])
        res[f"volume_change_{n}"] = {"rr": float(np.exp(e)), "lo": float(np.exp(e - 1.96 * s)), "hi": float(np.exp(e + 1.96 * s))}
    print("  TMAS volume:", {n: round(res[f'volume_change_{n}']['rr'], 4) for n in ("moderate", "extreme")}, res)
    return res


if __name__ == "__main__":
    main()
