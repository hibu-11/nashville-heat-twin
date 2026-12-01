"""Crash -> incident delay -> added travel time to the nearest hospital (population-weighted), Davidson County.

Steps
1. Twin network, population cells and hospitals from pipeline.access.prepare (reused unchanged).
2. A random sample of May-Sep crashes (Metro MNPD records) is snapped to the nearest network edge (<= 30 m;
   farther points are treated as off-road / parking-lot crashes with no network effect).
3. For each sampled crash (edge e, local hour h) one Dijkstra with e removed gives, for every population cell,
   the detour slack s_c = T_c(without e) - T_c (both at hour h, BPR weights as in the twin). With an added delay
   delta on e, the cell's new nearest-hospital time is T_c + min(delta, s_c) (exact for a single edge).
4. Incident delay delta on the blocked direction: HCM2010 Exhibit 10-17 capacity remaining by lanes per direction
   and lanes blocked; deterministic queue when demand > reduced capacity (vehicles arriving during the incident
   plus the recovery period), otherwise the BPR increment. Durations by severity from FHWA-HOP-13-042 Table 39
   (SHRP2-L08 defaults), lognormal spread from HCM2010 Exhibit 36-25 quartiles. Trips go in the blocked direction
   with probability 0.5.
5. Expected added minutes per ED trip on a day with N crashes:
       E = N * mean_i[ a(h_i) * W_i * sum_c share_c * 0.5 * min(delta_i, s_ic) ]
   with a(h) the hourly share of ED trips (TMAS weekday profile as proxy; uniform as sensitivity) and W_i the
   affected window (hours). Heat effect = E evaluated for the extra crashes N0 * (RR - 1).
Monte Carlo (2,000 draws) over the crash RR, durations, lane-blocking mix, the HCM factors, ED-arrival profile
and the warming slope. Writes results_delay.json (aggregates only).

    ~/Downloads/nashville-heat-twin/.venv/bin/python validation/heat_crashes/delay_model.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from pipeline import access  # noqa: E402
from pipeline.twin import traffic  # noqa: E402

RNG = np.random.default_rng(20261201)
N_CRASH = 3000
N_DRAW = 2000
SNAP_M = 30.0
TZ = "America/Chicago"
# HCM2010 Exhibit 10-17 (via FHWA-HOP-13-042 App. C Table 40): capacity remaining, by lanes per direction
# columns: shoulder accident, 1 lane blocked, 2 lanes blocked
HCM = {1: (0.81, 0.0, 0.0), 2: (0.81, 0.35, 0.0), 3: (0.83, 0.49, 0.17), 4: (0.85, 0.58, 0.25),
       5: (0.87, 0.65, 0.40)}
# FHWA-HOP-13-042 Table 39 average incident durations (min): PDO, injury, fatal
DUR = {"pdo": 44.5, "injury": 47.6, "fatal": 190.2}
SIGMA_LN = 0.65          # ln(48/20)/1.35 from HCM2010 Ex. 36-25 1-lane quartiles (20, 34, 48 min)
REC_CAP_H = 1.0          # cap on queue-recovery time when demand ~ capacity


def load_ctx():
    cfg = yaml.safe_load((ROOT / "datasets.yaml").read_text(encoding="utf-8"))
    std = ROOT / cfg["project"].get("standard_dir", "data/standard")
    return access.prepare(cfg, std, verbose=False)


def sample_crashes(ctx):
    c = pd.read_parquet(HERE / "data" / "crashes_raw.parquet")
    t = c["Date_and_Time"].dt.tz_convert(TZ)
    c = c.assign(hour=t.dt.hour, month=t.dt.month, midnight=(t.dt.hour == 0) & (t.dt.minute == 0))
    c = c[c["month"].between(5, 9) & ~c["midnight"] & c["Lat"].between(35.9, 36.5) & c["Long"].between(-87.2, -86.4)]
    inj = c["Number_of_Injuries"].fillna(0) > 0
    fat = c["Number_of_Fatalities"].fillna(0) > 0
    c["sev"] = np.where(fat, "fatal", np.where(inj, "injury", "pdo"))
    pts = shapely.points(c["Long"].to_numpy(), c["Lat"].to_numpy())
    import geopandas as gpd
    g = gpd.GeoSeries(pts, crs=4326).to_crs(ctx["crs"])
    edges = ctx["edges"]
    tree = shapely.STRtree(edges.geometry.values)
    gi, ei = tree.query_nearest(g.values, max_distance=SNAP_M, return_distance=False, all_matches=False)
    c = c.reset_index(drop=True)
    c["edge"] = -1
    c.loc[gi, "edge"] = ei
    main = ctx["net"]["main"]
    comp = ctx["net"]["component"]
    ok = c["edge"] >= 0
    on_main = np.zeros(len(c), bool)
    on_main[ok.to_numpy()] = comp[edges["u"].to_numpy()[c.loc[ok, "edge"].to_numpy()]] == main
    stats = {"may_sep_crashes_with_time_and_coords": int(len(c)), "snapped_share_le30m": round(float(on_main.mean()), 4)}
    snapped = c[on_main]
    cls = edges["cap_class"].to_numpy()[snapped["edge"].to_numpy()]
    stats["snapped_by_class"] = pd.Series(cls).value_counts(normalize=True).round(4).to_dict()
    s = snapped.sample(N_CRASH, random_state=7).reset_index(drop=True)
    return s, stats


def slack_tables(ctx, s):
    """Per sampled crash: population shares and slacks (minutes) of cells whose nearest-hospital time rises
    when the crash edge is removed; plus baseline times per hour."""
    edges, net = ctx["edges"], ctx["net"]
    d = ctx["dest"]["hospital"]
    dest = [n for n in d["nodes"] if n >= 0]
    share = ctx["pop"] / ctx["pop"].sum()
    W, base = {}, {}
    for h in range(24):
        W[h] = traffic.travel_time(edges, ctx["eta"][h], ctx["cap_lane"], ctx["A"], ctx["B"], None)
        base[h] = traffic.nearest_time(net, W[h], dest)[ctx["cell_nodes"]]
    fin = np.isfinite(base[17])
    out = []
    t0 = time.time()
    for k, r in s.iterrows():
        w = W[r["hour"]].copy()
        w[r["edge"]] = 1e7
        t = traffic.nearest_time(net, w, dest)[ctx["cell_nodes"]]
        sl = t - base[r["hour"]]
        m = fin & (sl > 1e-6)
        sl = np.minimum(sl[m], 600.0)            # removing the edge cannot cut a cell off for > 10 h
        o = np.argsort(sl)
        out.append((sl[o], share[m][o]))
        if k % 500 == 0:
            print(f"  slack {k}/{len(s)} ({time.time() - t0:.0f}s)", flush=True)
    pop_mean = {str(h): float(np.average(base[h][fin], weights=ctx["pop"][fin])) for h in (3, 8, 12, 17)}
    tff = traffic.nearest_time(net, edges["t0_min"].to_numpy(float), dest)[ctx["cell_nodes"]]
    pop_mean["free_flow"] = float(np.average(tff[fin], weights=ctx["pop"][fin]))
    return out, pop_mean


def g_of_delta(tab, delta):
    """sum_c share_c * min(delta, s_c), vectorised over delta (array)."""
    sl, w = tab
    if not len(sl):
        return np.zeros_like(delta)
    cw = np.r_[0, np.cumsum(w)]
    cws = np.r_[0, np.cumsum(w * sl)]
    j = np.searchsorted(sl, delta, side="right")
    return cws[j] + delta * (cw[-1] - cw[j])


GRID = np.r_[0.0, np.logspace(-4, np.log10(600.0), 400)]


def g_interp(G, delta):
    d = np.clip(delta, 0, GRID[-1])
    j = np.clip(np.searchsorted(GRID, d) - 1, 0, len(GRID) - 2)
    t = (d - GRID[j]) / (GRID[j + 1] - GRID[j])
    r = np.arange(len(d))
    return G[r, j] * (1 - t) + G[r, j + 1] * t


def link_delay(q, c, f, D_h, t0, a, b):
    """Average added minutes per vehicle passing the blocked direction during the affected window, and the
    window length (h). q demand veh/h, c capacity veh/h, f capacity remaining, D_h blocking duration (h)."""
    cr = f * c
    over = q > cr
    # deterministic queue
    with np.errstate(divide="ignore", invalid="ignore"):
        trec = np.where(q < c, D_h * (q - cr) / np.maximum(c - q, 1e-9), REC_CAP_H)
        trec = np.minimum(np.maximum(trec, 0), REC_CAP_H)
        vehh = 0.5 * D_h * (q - cr) * (D_h + trec)
        Wq = D_h + trec
        dq = 60 * vehh / np.maximum(q * Wq, 1e-9)
        # BPR increment when the reduced capacity still carries the demand
        db = t0 * a * ((q / np.maximum(cr, 1e-9)) ** b - (q / c) ** b)
    delta = np.where(over, dq, db)
    Wd = np.where(over, Wq, D_h)
    return np.maximum(delta, 0), Wd


def main():
    t0 = time.time()
    ctx = load_ctx()
    s, sstats = sample_crashes(ctx)
    print("sample", sstats, f"{time.time() - t0:.0f}s")
    tabs, pop_mean = slack_tables(ctx, s)
    edges = ctx["edges"]
    e = s["edge"].to_numpy()
    h = s["hour"].to_numpy()
    lanes = edges["lanes"].to_numpy(float)[e]
    ldir = np.clip(np.round(lanes / 2), 1, 5).astype(int)
    caplane = edges["cap_class"].map(ctx["cap_lane"]).to_numpy(float)[e]
    c_dir = ldir * caplane
    q_dir = edges["aadt"].to_numpy(float)[e] * ctx["eta"][h] / 2
    t0e = edges["t0_min"].to_numpy(float)[e]
    sev = s["sev"].to_numpy()
    med = np.array([DUR[x] for x in sev]) / np.exp(SIGMA_LN ** 2 / 2)    # lognormal with Table-39 mean
    hcm = np.array([HCM[k] for k in ldir])
    exposure_any = np.array([float(tb[1].sum()) for tb in tabs])          # pop share whose route uses the edge
    eta = ctx["eta"]
    uni = np.full(24, 1 / 24)

    crash = json.loads((HERE / "results_crash_model.json").read_text())
    ws = crash["warm_season"]
    N0 = crash["counterfactual_mean_crashes_on_extreme_days_without_heat"]
    rr_e = ws["rr_extreme_ge95F"]
    rr_m = ws["rr_moderate_90_94F"]
    lse = lambda r: (np.log(r["rr"]), (np.log(r["hi"]) - np.log(r["lo"])) / 3.92)  # noqa: E731
    le, se_e = lse(rr_e)
    lm, se_m = lse(rr_m)
    b_hinge, se_hinge = ws["hinge_90F"]["log_per_F_above"] * 1.8, ws["hinge_90F"]["se_per_F_above"] * 1.8  # per C

    G = np.array([g_of_delta(tb, GRID) for tb in tabs])          # crash x delta grid
    per_crash = np.zeros((N_DRAW, len(s)))
    meta = {"dur_scale": [], "p_block": [], "profile": []}
    for k in range(N_DRAW):
        dur_scale = RNG.uniform(0.5, 1.2)          # urban-street crashes clear faster than SHRP2 freeway incidents
        p_block = RNG.uniform(0.25, 0.60)          # share of crashes blocking >= 1 travel lane (T4 range)
        p_two = RNG.uniform(0.05, 0.20)            # of those, share blocking 2 lanes
        hcm_mult = RNG.uniform(0.8, 1.2)           # +-20 % on HCM remaining capacity (surface-street transfer)
        prof = eta if RNG.random() < 0.5 else uni
        D = med * dur_scale * np.exp(RNG.normal(0, SIGMA_LN, len(s))) / 60.0
        u = RNG.random(len(s))
        col = np.where(u < p_block * (1 - p_two), 1, np.where(u < p_block, 2, 0))
        f = np.clip(hcm[np.arange(len(s)), col] * hcm_mult, 0, 1)
        delta, Wd = link_delay(q_dir, c_dir, f, D, t0e, ctx["A"], ctx["B"])
        g = g_interp(G, delta)
        per_crash[k] = prof[h] * Wd * 0.5 * g
        meta["dur_scale"].append(dur_scale)
        meta["p_block"].append(p_block)
        meta["profile"].append(prof is eta)
        if k % 200 == 0:
            print(f"  draw {k}/{N_DRAW}", flush=True)
    E1 = per_crash.mean(1)                          # added min per ED trip per crash per day (expected)
    # sampling uncertainty of the crash sample (bootstrap of crashes within draws)
    boot = np.array([per_crash[k, RNG.integers(0, len(s), len(s))].mean() for k in range(N_DRAW)])

    rr_e_d = np.exp(RNG.normal(le, se_e, N_DRAW))
    rr_m_d = np.exp(RNG.normal(lm, se_m, N_DRAW))
    slope_local = RNG.normal(b_hinge, se_hinge, N_DRAW)            # per C above 90 F (local, T2)
    slope_lit = RNG.uniform(0.009, 0.016, N_DRAW)                   # 0.87-1.58 %/C (Zhan 2020; Hou 2022) (T3)
    E_all = boot                                                    # per crash
    q = lambda x: {"mean": float(np.mean(x)), "median": float(np.median(x)),  # noqa: E731
                   "lo95": float(np.percentile(x, 2.5)), "hi95": float(np.percentile(x, 97.5))}
    res = {"sample": sstats, "n_crash_sample": N_CRASH, "n_draws": N_DRAW,
           "baseline_pop_mean_min_to_nearest_hospital": pop_mean,
           "per_crash": {
               "added_min_per_ED_trip_per_daily_crash": q(E_all),
               "pop_share_routed_over_crash_edge_mean": float(exposure_any.mean()),
               "pop_share_routed_over_crash_edge_p99": float(np.percentile(exposure_any, 99)),
               "share_of_crashes_on_any_hospital_route": float((exposure_any > 0).mean())},
           "all_crashes_on_an_extreme_day": q(E_all * N0 * rr_e_d),
           "N0_counterfactual_crashes_per_extreme_day": N0}
    extra = {
        "moderate_90_94F_now": E_all * N0 * (rr_m_d - 1),
        "extreme_ge95F_now": E_all * N0 * (rr_e_d - 1),
        "extreme_plus2C_local_slope": E_all * N0 * (rr_e_d * np.exp(2 * slope_local) - 1),
        "extreme_plus4C_local_slope": E_all * N0 * (rr_e_d * np.exp(4 * slope_local) - 1),
        "extreme_plus2C_literature_slope": E_all * N0 * (rr_e_d * np.exp(2 * slope_lit) - 1),
        "extreme_plus4C_literature_slope": E_all * N0 * (rr_e_d * np.exp(4 * slope_lit) - 1),
    }
    res["extra_crashes_per_day"] = {"moderate": q(N0 * (rr_m_d - 1)), "extreme_now": q(N0 * (rr_e_d - 1)),
                                    "extreme_plus2C_local": q(N0 * (rr_e_d * np.exp(2 * slope_local) - 1)),
                                    "extreme_plus4C_local": q(N0 * (rr_e_d * np.exp(4 * slope_local) - 1)),
                                    "extreme_plus2C_lit": q(N0 * (rr_e_d * np.exp(2 * slope_lit) - 1)),
                                    "extreme_plus4C_lit": q(N0 * (rr_e_d * np.exp(4 * slope_lit) - 1))}
    res["added_min_per_ED_trip"] = {k: q(v) for k, v in extra.items()}
    # conditional view: a trip that does meet a heat-attributable incident
    res["conditional_note"] = ("Expected values average over the small chance that a trip meets an incident; "
                               "see conditional_delay for the delay given that it does.")
    # conditional delay given the trip crosses the incident link while it is active (one draw at central params)
    dur_scale, p_block = 0.85, 0.42
    D = med * dur_scale / 60.0
    col = np.where(RNG.random(len(s)) < p_block, 1, 0)
    f = hcm[np.arange(len(s)), col]
    delta, Wd = link_delay(q_dir, c_dir, f, D, t0e, ctx["A"], ctx["B"])
    gcond = np.array([g_of_delta(tabs[i], np.array([delta[i]]))[0] / max(exposure_any[i], 1e-12)
                      for i in range(len(s))])
    hit = exposure_any > 0
    res["conditional_delay_given_route_through_active_incident_min"] = {
        "all_crashes_median": float(np.median(gcond[hit])), "p90": float(np.percentile(gcond[hit], 90)),
        "lane_blocking_median": float(np.median(gcond[hit & (col == 1)])),
        "lane_blocking_p90": float(np.percentile(gcond[hit & (col == 1)], 90))}
    # probability that an ED trip on an extreme day meets a heat-attributable active incident on its route
    p_hit = (eta[h] * Wd * 0.5 * exposure_any).mean()
    res["p_trip_meets_incident_per_daily_crash"] = float(p_hit)
    res["p_trip_meets_extra_incident_extreme_day"] = float(p_hit * N0 * (np.exp(le) - 1))
    # warming: share of warm-season days >= 95 F under uniform shifts (2019-2026 BNA)
    g = pd.read_csv(HERE / "data" / "ghcnd_bna_daily.csv", parse_dates=["DATE"])
    g = g[(g["DATE"] >= "2019-01-01") & g["DATE"].dt.month.between(5, 9)]
    yrs = g["DATE"].dt.year.nunique()
    res["extreme_days_per_year_ge95F"] = {f"+{d}C": round(float((g["TMAX"] + 1.8 * d >= 95).sum() / yrs), 1)
                                          for d in (0, 2, 4)}
    res["sensitivity"] = {
        "ed_profile_tmas_vs_uniform_ratio": float(per_crash[np.array(meta["profile"])].mean() /
                                                  per_crash[~np.array(meta["profile"])].mean()),
        "corr_E_with_duration_scale": float(np.corrcoef(E1, meta["dur_scale"])[0, 1]),
        "corr_E_with_p_block": float(np.corrcoef(E1, meta["p_block"])[0, 1])}
    # evening-weighted excess (time-of-day RRs from the crash model, point estimates)
    tod = crash["time_of_day"]
    win = {"night": range(1, 6), "am_peak": range(6, 10), "midday": range(10, 15), "pm_peak": range(15, 19),
           "evening": range(19, 24)}
    wt = np.ones(len(s))
    for kk, hrs in win.items():
        wt[np.isin(h, list(hrs))] = tod[kk]["rr_extreme"]["rr"] - 1
    res["sensitivity"]["extreme_now_time_of_day_weighted_mean"] = float((per_crash.mean(0) * wt).mean() * N0)
    # ---- upper bounds
    # (a) bottom-up worst case: every crash fully closes its edge in both directions for the Table-39 mean
    #     duration x 1.2; trips arriving during the closure wait D/2 on average or detour, whichever is shorter.
    Dmax = np.array([DUR[x] for x in sev]) * 1.2 / 60.0
    g_full = g_interp(G, 60 * Dmax / 2)
    ub_per_crash = float((eta[h] * Dmax * g_full).mean())
    rr_hi_now = rr_e["hi"]
    res["upper_bound_full_closure"] = {
        "added_min_per_ED_trip_per_daily_crash": ub_per_crash,
        "extreme_now_at_rr_upper95": ub_per_crash * N0 * (rr_hi_now - 1),
        "extreme_plus4C_at_rr_upper95_and_lit_slope_1.6pct": ub_per_crash * N0 * (rr_hi_now * np.exp(4 * 0.016) - 1)}
    # (b) top-down: TTI Urban Mobility Report 2019 Table 1, Nashville-Davidson Travel Time Index 1.22 (2017);
    #     FHWA (2005) incidents = 25 % of congestion; crashes <= all incidents; delay applied to the whole trip
    #     at peak-period intensity all day (overstates).
    tff = pop_mean["free_flow"]
    inc_delay = 0.22 * tff * 0.25
    res["upper_bound_top_down"] = {
        "free_flow_pop_mean_min": tff, "travel_time_index": 1.22, "incident_share_of_congestion": 0.25,
        "all_incident_delay_per_trip_min": inc_delay,
        "extreme_now": {"point": inc_delay * (np.exp(le) - 1), "hi95": inc_delay * (rr_hi_now - 1)},
        "extreme_plus2C_lit": inc_delay * (rr_hi_now * np.exp(2 * 0.016) - 1),
        "extreme_plus4C_lit": inc_delay * (rr_hi_now * np.exp(4 * 0.016) - 1)}
    (HERE / "results_delay.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
