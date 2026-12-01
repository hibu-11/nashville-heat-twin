"""
Network response of travel time to the nearest hospital (population-weighted, 17:00 local, the twin's convention) and of
major-corridor trip times to pavement-related speed and capacity changes. Reuses the twin's network
(pipeline.access.prepare -> pipeline.twin.traffic); nothing in the repository is modified.

    .venv/bin/python validation/rutting_extreme/network_delay.py

Outputs network_units.json:
  * unit responses U (min per trip, population-weighted) when every asphalt edge slows by 1 mph per inch of rut
    (dv = 1), for (a) measured HPMS ruts only (the twin's choice) and (b) measured + imputed ruts on all asphalt roads;
    linearity checked at dv = 10;
  * the same units for 13 major corridors (min per end-to-end trip);
  * concrete (JPCP) blow-ups: one-direction lane closure at one JPCP freeway location, deterministic queue on the
    TMAS hourly profile, capped by each trip's detour cost; added minutes per ED trip (population-weighted) and per
    corridor trip, on the day of the event.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import yaml
from scipy.sparse.csgraph import dijkstra

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from pipeline import access  # noqa: E402
from pipeline.twin import traffic  # noqa: E402

OUT = Path(__file__).resolve().parent
HOUR = 17
# major corridors = HPMS mainline route ids (TDOT route numbering); trip = network shortest path between the route's
# two end points inside the county (17:00 congestion)
CORRIDORS = {
    "I-40": "19I004001P00000", "I-24": "19I002401P00000", "I-65": "19I006501P00000", "I-440": "19I044001P00000",
    "SR-155 Briley Pkwy": "19S015501P00000", "SR-1 (US-70)": "19S000101P00000", "SR-24 (US-70S)": "19S002401P00000",
    "SR-11 (US-41)": "19S001101P00000", "SR-6 (US-31)": "19S000601P00000", "SR-254": "19S025401P00000",
    "SR-45": "19S004501P00000", "SR-255 Harding Pl": "19S025501P00000", "SR-106 (US-431)": "19S010601P00000",
}
DIR_FACTOR = 0.55            # peak-direction share of two-way volume (assumption)
EVENT_START_H = 15           # blow-ups cluster 14:00-19:30 (Wisconsin 2013-2020)


def queue_delay(demand_vph: np.ndarray, cap_vph: float, cap_red_vph: float, start_h: float, dur_h: float,
                dt_h: float = 1 / 12):
    """Deterministic point queue over one day (hourly demand, step dt). Returns delay (min) for a vehicle arriving at
    each step and the arrivals per step."""
    n = int(24 / dt_h)
    t = np.arange(n) * dt_h
    lam = demand_vph[(t.astype(int)) % 24]
    c = np.where((t >= start_h) & (t < start_h + dur_h), cap_red_vph, cap_vph)
    Q = 0.0
    d = np.zeros(n)
    for i in range(n):
        Q = max(0.0, Q + (lam[i] - c[i]) * dt_h)
        d[i] = Q / c[i] * 60.0
    return d, lam * dt_h


def main():
    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    ctx = access.prepare(cfg, std, verbose=False)
    net, e = ctx["net"], ctx["edges"].copy()
    hosp = [int(n) for n in ctx["dest"]["hospital"]["nodes"] if n >= 0]
    pop, cn = ctx["pop"].astype(float), ctx["cell_nodes"]
    eta = ctx["eta"]
    nn = len(net["nodes"])

    def weights(edges, phi=None):
        return traffic.travel_time(edges, eta[HOUR], ctx["cap_lane"], ctx["A"], ctx["B"], phi)

    def hosp_time(w):
        return traffic.nearest_time(net, w, hosp)[cn]

    w0 = weights(e)
    T0 = hosp_time(w0)
    ok = np.isfinite(T0)
    share = pop[ok] / pop[ok].sum()
    base = float((share * T0[ok]).sum())

    # ---- HPMS attributes per edge (same nearest-section rule as the twin: 25 m, < 30 deg)
    assets = gpd.read_parquet(std / "assets.parquet")
    h = assets[assets.source_id == "hpms_2024"].to_crs(e.crs).explode(index_parts=False).reset_index(drop=True)
    ha = pd.json_normalize(h["attributes"].map(json.loads))
    tree = shapely.STRtree(h.geometry.values)
    mid = e.geometry.interpolate(0.5, normalized=True).values
    ei, hi = tree.query_nearest(mid, max_distance=25.0, return_distance=False, all_matches=False)
    keep = (traffic._angle(e.geometry.values[ei], h.geometry.values[hi]) < 30) | e["mtfcc"].isin(traffic.GRADE_SEPARATED).to_numpy()[ei]
    ei, hi = ei[keep], hi[keep]
    surf = np.full(len(e), np.nan)
    surf[ei] = pd.to_numeric(ha["surface_type"], errors="coerce").to_numpy()[hi]
    concrete = surf == 3

    # ---- rut variants
    rut_meas = e["rut_in"].to_numpy(float).copy()
    rut_meas[concrete] = 0.0
    hres = json.loads((OUT / "hpms_results.json").read_text())
    med = {k: v["p10_p50_p90_in"][1] for k, v in hres["rut_by_f_system"].items()}
    fill = np.where(e["cap_class"].eq("fwy"), med["1"], med["3"]).astype(float)   # unmeasured: class median (assumption)
    rut_imp = np.where((rut_meas > 0) | concrete, rut_meas, fill)
    L = e["length_m"].to_numpy()
    stats = {"edges": int(len(e)), "km": round(float(L.sum() / 1000), 0),
             "measured_rut_length_share": round(float(L[rut_meas > 0].sum() / L.sum()), 3),
             "concrete_length_share": round(float(L[concrete].sum() / L.sum()), 4),
             "concrete_km_network": round(float(L[concrete].sum() / 1000), 1),
             "imputed_rut_in_fwy_other": [med["1"], med["3"]],
             "length_weighted_rut_in_measured_edges": round(float(np.average(rut_meas[rut_meas > 0], weights=L[rut_meas > 0])), 3),
             "baseline_pop_weighted_min_to_nearest_hospital_17h": round(base, 3),
             "population_cells": int(ok.sum())}

    def slowed(rut, dv):
        v = e["speed_mph"].to_numpy(float)
        return e.assign(t0_min=e["length_m"] / (np.maximum(v - dv * rut, 1.0) * traffic.MPH) / 60.0)

    # ---- corridor end points from HPMS route geometry
    hh = gpd.read_parquet(ROOT / "raw/traffic/hpms_2024_davidson.parquet").to_crs(e.crs)
    ends = {}
    for k, rid in CORRIDORS.items():
        g = hh[hh.route_id == rid]
        xy = np.vstack([shapely.get_coordinates(x) for x in g.geometry.values])
        c = xy - xy.mean(0)
        ax = np.linalg.svd(c, full_matrices=False)[2][0]
        p = c @ ax
        nodes = traffic.snap(net, np.vstack([xy[np.argmin(p)], xy[np.argmax(p)]]), max_m=1500)
        if (nodes >= 0).all():
            ends[k] = (int(nodes[0]), int(nodes[1]), float(g.sectionlength.sum()))

    def corridor_times(w):
        g = traffic._adj(e, w, nn)
        out = {}
        for k, (a, b, _) in ends.items():
            out[k] = float(dijkstra(g, directed=False, indices=[a])[0][b])
        return out

    corr0 = corridor_times(w0)
    stats["corridors_baseline_17h"] = {k: {"min": round(v, 2), "route_miles_hpms": round(ends[k][2], 1)} for k, v in corr0.items()}

    units = {}
    for name, rut in (("measured_only", rut_meas), ("measured_plus_imputed", rut_imp)):
        for dv in (1.0, 10.0):
            w1 = weights(slowed(rut, dv))
            T1 = hosp_time(w1)
            c1 = corridor_times(w1)
            units[f"{name}_dv{int(dv)}"] = {
                "U_hosp_min_per_mph_per_in": round(float((share * (T1[ok] - T0[ok])).sum()) / dv, 6),
                "corridor_min_per_mph_per_in": {k: round((c1[k] - corr0[k]) / dv, 5) for k in corr0}}

    # ---- concrete blow-ups
    fwy = e["cap_class"].eq("fwy").to_numpy()
    jp = np.where(concrete & fwy & (L > 30))[0]
    xy = np.array([shapely.get_coordinates(g)[0] for g in e.geometry.values[jp]])
    key = (xy // 1500).astype(int)
    locs = pd.DataFrame({"edge": jp, "kx": key[:, 0], "ky": key[:, 1], "aadt": e["aadt"].to_numpy()[jp]})
    pick = locs.sort_values("aadt", ascending=False).groupby(["kx", "ky"]).head(1)
    cap_lane = ctx["cap_lane"]["fwy"]
    eta24 = np.asarray(eta, float)
    rows = []
    for _, r in pick.iterrows():
        k = int(r.edge)
        lanes_dir = max(1.0, e["lanes"].iat[k] / 2)
        demand = float(r.aadt) * eta24 * DIR_FACTOR
        # detour cost: make the site impassable, change of every cell's time (upper bound on rational delay)
        wb = w0.copy()
        wb[k] = 1e4
        Tb = hosp_time(wb)
        det = np.where(ok, Tb - T0, 0.0)[ok]
        uses = det > 1e-6
        det = np.minimum(det, 1e3)
        cb = corridor_times(wb)
        for f_inc, dur in ((0.9, 2.0), (0.8, 4.0), (0.7, 8.0)):
            cap = lanes_dir * cap_lane
            cap_red = max(lanes_dir - 1, 0.5) * cap_lane * f_inc
            d, arr = queue_delay(demand, cap, cap_red, EVENT_START_H, dur)
            wts = arr / arr.sum()                        # trips through the site, distributed like traffic
            # per user cell: day-average of min(queue delay, detour cost); half of users travel the closed direction
            dd = np.array([(wts * np.minimum(d, x)).sum() for x in det[uses]]) if uses.any() else np.zeros(0)
            pw = float(0.5 * (share[uses] * dd).sum())
            peak = float(d.max())
            corr = {}
            for kk in corr0:
                if cb[kk] - corr0[kk] > 1e-6:          # corridor trip uses the site
                    corr[kk] = float(0.5 * (wts * np.minimum(d, cb[kk] - corr0[kk])).sum())
            rows.append({"edge": k, "aadt": float(r.aadt), "lanes_total": float(e["lanes"].iat[k]),
                         "case": f"cap x{f_inc}, {dur:.0f} h", "peak_queue_delay_min": peak,
                         "pop_share_using_site": float(share[uses].sum()), "pop_weighted_day_min": pw,
                         "worst_cell_day_min": float(dd.max()) if len(dd) else 0.0,
                         "corridor_day_min": corr})
    b = pd.DataFrame(rows)
    bsum = {}
    for case, g in b.groupby("case", sort=False):
        cm = [v for dct in g.corridor_day_min for v in dct.values()]
        bsum[case] = {"locations": int(len(g)),
                      "pop_weighted_day_min_mean": round(float(g.pop_weighted_day_min.mean()), 5),
                      "pop_weighted_day_min_max": round(float(g.pop_weighted_day_min.max()), 5),
                      "peak_queue_delay_min_median": round(float(g.peak_queue_delay_min.median()), 1),
                      "peak_queue_delay_min_max": round(float(g.peak_queue_delay_min.max()), 1),
                      "worst_cell_day_min_max": round(float(g.worst_cell_day_min.max()), 2),
                      "pop_share_using_site_mean": round(float(g.pop_share_using_site.mean()), 4),
                      "corridor_trip_day_min_median": round(float(np.median(cm)), 3) if cm else None,
                      "corridor_trip_day_min_max": round(float(np.max(cm)), 3) if cm else None}
    res = {"hour_local": HOUR, "stats": stats, "units": units, "blowup": bsum,
           "blowup_locations": int(len(pick)),
           "note": "Undirected BPR network. Blow-up: one lane closed in one direction at a JPCP freeway location from "
                   "15:00, deterministic point queue on the TMAS hourly profile (no spill-back into other links), "
                   "each trip's delay capped by its detour cost; day-average over trips through the site."}
    (OUT / "network_units.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: res[k] for k in ("stats", "units", "blowup")}, indent=1, default=float))


if __name__ == "__main__":
    main()
