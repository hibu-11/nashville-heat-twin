"""
Independent re-analysis of HPMS 2024 Davidson pavement data for the rutting-under-extreme-heat study.

    .venv/bin/python validation/rutting_extreme/hpms_analysis.py

A. Rut depth vs summer road LST (re-estimate of C-T8) with stricter identification:
   asphalt only, spatial block bootstrap, and within-route (route fixed effects) comparisons.
B. Rut depth -> IRI (re-estimate of C-T11): raw slope, slope controlling for cracking and class,
   compared with the AASHTO MEPDG IRI equation coefficient (40 in/mi per inch).
C. Exposure to concrete blow-ups: jointed plain concrete (JPCP, surface_type 3) mileage by route.
D. Rut depth distribution by functional class (used to impute ruts on unmeasured roads).
Writes hpms_results.json (aggregates only; HPMS sections are not republished).
"""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CRS = 32616
RNG = np.random.default_rng(20261130)


def ols(X: np.ndarray, y: np.ndarray):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    return b, e


def hc1(X, e):
    n, k = X.shape
    inv = np.linalg.pinv(X.T @ X)
    meat = (X * e[:, None]).T @ (X * e[:, None]) * n / (n - k)
    return np.sqrt(np.diag(inv @ meat @ inv))


def block_boot(X, y, blocks, j, B=1000):
    """Spatial block bootstrap of coefficient j (resample blocks with replacement)."""
    ub = np.unique(blocks)
    idx = {b: np.where(blocks == b)[0] for b in ub}
    est = []
    for _ in range(B):
        pick = RNG.choice(ub, len(ub), replace=True)
        ii = np.concatenate([idx[b] for b in pick])
        b, _ = ols(X[ii], y[ii])
        est.append(b[j])
    est = np.array(est)
    return float(est.std()), [float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))]


def demean(df: pd.DataFrame, cols, g):
    return df[cols] - df.groupby(g)[cols].transform("mean")


def main():
    h = gpd.read_parquet(ROOT / "raw/traffic/hpms_2024_davidson.parquet").to_crs(CRS)
    res = {"source": "FHWA HPMS 2024 Davidson sections (T1) joined to summer road LST (raw/nashville_roads_lst_full, T1)"}

    # ---------------------------------------------------------------- D. distribution
    r = h[h.rutting.notna()]
    res["rut_by_f_system"] = {
        str(int(f)): {"n": int(len(g)), "miles": round(float(g.sectionlength.sum()), 1),
                      "p10_p50_p90_in": [round(float(x), 3) for x in np.percentile(g.rutting, [10, 50, 90])],
                      "length_weighted_mean_in": round(float(np.average(g.rutting, weights=g.sectionlength)), 3)}
        for f, g in r.groupby("f_system")}
    res["miles_by_f_system"] = {str(int(f)): round(float(g.sectionlength.sum()), 1) for f, g in h.groupby("f_system")}
    res["rut_measured_f_systems"] = sorted(int(x) for x in r.f_system.unique())
    res["surface_type_counts"] = {str(int(k)): int(v) for k, v in h.surface_type.value_counts().items()}

    # ---------------------------------------------------------------- A. rut vs LST
    roads = gpd.read_file(ROOT / "raw/nashville_roads_lst_full.shp").to_crs(CRS)[["lst_mean", "geometry"]]
    a = r[r.surface_type == 2].copy()
    a["mid"] = a.geometry.interpolate(0.5, normalized=True)
    pts = a.set_geometry("mid")
    j = gpd.sjoin_nearest(pts, roads, max_distance=30)
    j = j[~j.index.duplicated()]
    j = j[j.lst_mean.notna() & j.aadt.notna()].copy()
    j["y"] = np.log(j.rutting + 0.01)
    j["log_truck"] = np.log1p(j.aadt_single_unit.fillna(0) + j.aadt_combination.fillna(0))
    j["log_aadt"] = np.log1p(j.aadt)
    j["bx"] = (j["mid"].x // 2000).astype(int).astype(str) + "_" + (j["mid"].y // 2000).astype(int).astype(str)
    fs = pd.get_dummies(j.f_system.astype(int), prefix="f", drop_first=True).astype(float)
    X = np.c_[j.lst_mean, j.log_truck, j.log_aadt, fs.values, np.ones(len(j))]
    y = j.y.to_numpy()
    b, e = ols(X, y)
    se = hc1(X, e)
    bse, bci = block_boot(X, y, j.bx.to_numpy(), 0)
    pooled = {"n": int(len(j)), "lst_per_degC": round(float(b[0]), 4), "hc1_se": round(float(se[0]), 4),
              "block2km_se": round(bse, 4), "block2km_95ci": [round(x, 4) for x in bci],
              "n_blocks": int(j.bx.nunique())}
    # within-route: demean by route_id (route fixed effects), routes with >= 5 sections
    k = j.groupby("route_id").y.transform("size") >= 5
    jj = j[k].copy()
    D = demean(jj, ["y", "lst_mean", "log_truck", "log_aadt"], "route_id")
    Xw = D[["lst_mean", "log_truck", "log_aadt"]].to_numpy()
    bw, ew = ols(Xw, D.y.to_numpy())
    sew = hc1(Xw, ew)
    bwse, bwci = block_boot(Xw, D.y.to_numpy(), jj.bx.to_numpy(), 0)
    within = {"n": int(len(jj)), "routes": int(jj.route_id.nunique()), "lst_per_degC": round(float(bw[0]), 4),
              "hc1_se": round(float(sew[0]), 4), "block2km_se": round(bwse, 4),
              "block2km_95ci": [round(x, 4) for x in bwci],
              "lst_sd_within_route_degC": round(float(D.lst_mean.std()), 2)}
    # within 2 km block (neighbourhood fixed effects): compares nearby roads, removes broad urban-core gradients
    k2 = j.groupby("bx").y.transform("size") >= 5
    jb = j[k2].copy()
    jb[fs.columns] = fs[k2]
    Db = demean(jb, ["y", "lst_mean", "log_truck", "log_aadt"] + list(fs.columns), "bx")
    Xb = Db[["lst_mean", "log_truck", "log_aadt"] + list(fs.columns)].to_numpy()
    bb, eb = ols(Xb, Db.y.to_numpy())
    bbse, bbci = block_boot(Xb, Db.y.to_numpy(), jb.bx.to_numpy(), 0)
    block_fe = {"n": int(len(jb)), "blocks": int(jb.bx.nunique()), "lst_per_degC": round(float(bb[0]), 4),
                "block2km_se": round(bbse, 4), "block2km_95ci": [round(x, 4) for x in bbci]}
    res["rut_vs_lst"] = {
        "model": "log(rut + 0.01 in) ~ LST + log truck AADT + log AADT (+ f_system); asphalt (surface_type 2) only",
        "pooled": pooled, "within_route": within, "within_2km_block": block_fe,
        "note": "Coefficients are fraction change in rut depth per degC of summer daytime road LST, cross-sectional "
                "(spatial contrast, not warming over time)."}

    # ---------------------------------------------------------------- B. rut -> IRI
    q = h[h.rutting.notna() & h.iri.notna() & (h.iri < 600) & (h.surface_type == 2)].copy()
    q["cr"] = q.cracking_percent.fillna(q.cracking_percent.median())
    fsq = pd.get_dummies(q.f_system.astype(int), prefix="f", drop_first=True).astype(float).values
    X1 = np.c_[q.rutting, np.ones(len(q))]
    b1, e1 = ols(X1, q.iri.to_numpy())
    X2 = np.c_[q.rutting, q.cr, fsq, np.ones(len(q))]
    b2, e2 = ols(X2, q.iri.to_numpy())
    se2 = hc1(X2, e2)
    # within-route slope
    k = q.groupby("route_id").iri.transform("size") >= 5
    Dq = demean(q[k], ["iri", "rutting", "cr"], "route_id")
    b3, e3 = ols(Dq[["rutting", "cr"]].to_numpy(), Dq.iri.to_numpy())
    se3 = hc1(Dq[["rutting", "cr"]].to_numpy(), e3)
    res["rut_to_iri"] = {"n": int(len(q)),
                         "raw_slope_inmi_per_in": round(float(b1[0]), 1),
                         "with_cracking_and_class": {"slope": round(float(b2[0]), 1), "hc1_se": round(float(se2[0]), 1),
                                                     "cracking_coef_per_pct": round(float(b2[1]), 2)},
                         "within_route_with_cracking": {"n": int(k.sum()), "slope": round(float(b3[0]), 1),
                                                        "hc1_se": round(float(se3[0]), 1)},
                         "mepdg_coefficient": 40.0,
                         "note": "Cross-sectional slopes mix the causal effect of a rut on ride quality with pavement age and "
                                 "overall distress; the MEPDG IRI equation (AASHTO 2008 Manual of Practice) attributes 40 in/mi "
                                 "per inch of rut when cracking is modelled separately."}

    # ---------------------------------------------------------------- C. JPCP exposure
    c = h[h.surface_type == 3]
    byr = c.groupby("routename" if c.routename.notna().any() else "route_id").sectionlength.sum().sort_values(ascending=False)
    byid = c.groupby("route_id").sectionlength.sum().sort_values(ascending=False)
    lane_mi = float((c.sectionlength * c.through_lanes.fillna(2)).sum())
    res["jpcp"] = {"centerline_miles": round(float(c.sectionlength.sum()), 1), "lane_miles": round(lane_mi, 1),
                   "share_of_measured_surface_miles": round(float(c.sectionlength.sum() / h[h.surface_type.notna()].sectionlength.sum()), 3),
                   "by_route_id_miles": {k: round(float(v), 2) for k, v in byid.head(8).items()},
                   "aadt_median": float(c.aadt.median()),
                   "f_system_counts": {str(int(k)): int(v) for k, v in c.f_system.value_counts().items()},
                   "faulting_p50_in": float(c.faulting.median()) if c.faulting.notna().any() else None,
                   "iri_p50": float(c.iri.median())}
    (OUT / "hpms_results.json").write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
