"""
Combine the component analyses into added minutes per trip to the nearest hospital (population-weighted, 17:00) and per
major-corridor trip, for observed extreme days (2023-2025) and +2 / +4 degC, with Monte Carlo uncertainty.

    .venv/bin/python validation/rutting_extreme/combine.py      (after the four component scripts)

Chain for rutting (same structure as the twin's K11):
    added min = U * c * b * x
    U  min per trip per (1 mph per inch of rut) on all rutted edges          network_units.json   (T2)
    c  mph of free-flow speed per in/mi of IRI                                literature            (T3)
    b  in/mi of IRI per inch of rut                                          HPMS fit / MEPDG      (T2/T3)
    x  fractional increase of every edge's rut depth                          by mechanism
       long run (+dT):  x = k * dT, k from (E) the local cross-section or (P) the process model
       one hot day/week: x = s * phi * 0.479 / age   (s = excess share of a year's asphalt rutting on that day/week,
                         0.479/age = annual increment relative to current depth under rut ~ N^0.479)
Blow-ups: expected added min per trip on an extreme day = P(blow-up that day) * conditional day-average delay.
Writes results.json.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
N = 200_000
rng = np.random.default_rng(20261130)


def q(a, nd=5):
    a = np.asarray(a, float)
    return {"p5": round(float(np.percentile(a, 5)), nd), "p50": round(float(np.percentile(a, 50)), nd),
            "p95": round(float(np.percentile(a, 95)), nd), "mean": round(float(a.mean()), nd)}


def loguni(lo, hi, n):
    return np.exp(rng.uniform(np.log(lo), np.log(hi), n))


def main():
    hp = json.loads((OUT / "hpms_results.json").read_text())
    rr = json.loads((OUT / "rut_rate.json").read_text())
    nu = json.loads((OUT / "network_units.json").read_text())
    lv = json.loads((OUT / "lst_vs_air.json").read_text())
    h311 = json.loads((OUT / "hub311_pavement.json").read_text())

    # ---- common chain terms
    U_meas = nu["units"]["measured_only_dv1"]["U_hosp_min_per_mph_per_in"]
    U_imp = nu["units"]["measured_plus_imputed_dv1"]["U_hosp_min_per_mph_per_in"]
    U = rng.uniform(U_meas, U_imp, N)                    # local-street ruts unknown: between none and class median
    c = rng.uniform(0.0048, 0.0063, N)                   # Wang et al. 2014 (0.3-0.4 mph per 63 in/mi)
    b = loguni(40.0, hp["rut_to_iri"]["raw_slope_inmi_per_in"], N)   # MEPDG 40 .. local cross-section ~390
    corr_imp = nu["units"]["measured_plus_imputed_dv1"]["corridor_min_per_mph_per_in"]
    corr_meas = nu["units"]["measured_only_dv1"]["corridor_min_per_mph_per_in"]
    corr_base = nu["stats"]["corridors_baseline_17h"]

    # ---- k (fraction of rut depth per degC, long run)
    pe = hp["rut_vs_lst"]["pooled"]
    k_E = np.clip(rng.normal(pe["lst_per_degC"], pe["block2km_se"], N), 0, None)
    grid = rr["grid"]
    rate4 = np.array([g["annual_rate_increase_plus4"] for g in grid])
    rate2 = np.array([g["annual_rate_increase_plus2"] for g in grid])
    gi = rng.integers(0, len(grid), N)
    phi = rng.uniform(0.5, 0.9, N)                       # share of total rut in the asphalt layers (assumption)
    maint = rng.uniform(0.3, 1.0, N)                     # 1 = fixed resurfacing cycle; <1 = trigger-based renewal
    x_P = {2: rate2[gi] * phi * maint, 4: rate4[gi] * phi * maint}
    x_E = {2: k_E * 2, 4: k_E * 4}

    res = {"title": "Pavement heat damage and travel time to hospitals, Davidson County",
           "units": "added minutes per trip (population-weighted, nearest hospital, 17:00 congestion) or per corridor trip",
           "monte_carlo_draws": N}

    def chain(x):
        return U * c * b * x

    lr = {}
    for dT in (2, 4):
        lr[f"+{dT}C"] = {
            "rut_depth_increase_fraction": {"empirical_E": q(x_E[dT], 3), "process_P": q(x_P[dT], 3)},
            "hospital_min_empirical_E": q(chain(x_E[dT])), "hospital_min_process_P": q(chain(x_P[dT])),
            "hospital_min_P_stress_bock_iv_speed": q(U * 0.175 * b * x_P[dT], 3),
            "corridor_min_process_P": {k: q(rng.uniform(corr_meas[k], corr_imp[k], N) * c * b * x_P[dT], 4)
                                       for k in corr_imp},
        }
    res["long_run_warming"] = lr

    # ---- observed extreme days (short-term rut accumulation; the increment persists until resurfacing)
    age = loguni(4, 15, N)
    inc = 0.479 / age                                   # annual increment relative to current rut depth
    obs = {}
    for y in ("2023", "2024", "2025"):
        sd = np.array([g["observed"][y]["hottest_day_excess_share"] for g in grid])[gi]
        sw = np.array([g["observed"][y]["hottest_7d_excess_share"] for g in grid])[gi]
        xd, xw = sd * phi * inc, sw * phi * inc
        obs[y] = {"hottest_day_tmax_C": max(rr["observed_extremes"][y]["hottest_days"].values()),
                  "hottest_day_rut_increase_in_at_0_10in": q(xd * 0.10, 6),
                  "hottest_day_hospital_min": q(chain(xd), 7),
                  "hottest_7day_rut_increase_in_at_0_10in": q(xw * 0.10, 6),
                  "hottest_7day_hospital_min": q(chain(xw), 7),
                  "hottest_7day_worst_corridor_min": q(max(corr_imp.values()) * c * b * xw, 7)}
    sd4 = np.array([g["hottest_day_plus4_excess_share"] for g in grid])[gi]
    obs["hottest_day_relived_at_+4C_extra_increment_hospital_min"] = q(chain(sd4 * phi * inc), 7)
    res["observed_extreme_days_short_term_rutting"] = obs

    # ---- blow-ups (rare incident; tiers T3/T4)
    bl = nu["blowup"]
    cases = list(bl.values())
    cond_pw = np.array([cs["pop_weighted_day_min_mean"] for cs in cases])
    cond = cond_pw[rng.integers(0, len(cases), N)]
    lam = rng.uniform(0.0, 1.0, N)                      # blow-ups per year in Davidson (T4 bound; none found 2012-2025)
    # Wisconsin 2013-2020: 95% of blow-ups in May-July, 82% between 14:00 and 19:30, 83% with estimated surface
    # temperature >= 90 F (i.e. most warm afternoons). Spread the yearly rate over ~92 warm-season days, with the
    # hottest days 1-2.5 times as likely as an average warm-season day.
    p_day = np.clip(lam * rng.uniform(1.0, 2.5, N) / 92.0, 0, 1)
    p_day2 = np.clip(p_day * rng.uniform(1.0, 1.5, N), 0, 1)   # warming raises the rate (T4 scaling)
    p_day4 = np.clip(p_day * rng.uniform(1.0, 2.0, N), 0, 1)
    res["concrete_blowups"] = {
        "exposure": {"jpcp_centerline_miles_hpms": hp["jpcp"]["centerline_miles"],
                     "jpcp_share_of_surface_miles": hp["jpcp"]["share_of_measured_surface_miles"],
                     "main_routes_miles": hp["jpcp"]["by_route_id_miles"]},
        "conditional_on_one_event": bl,
        "probability_per_hottest_day": {"observed": q(p_day, 4), "+2C": q(p_day2, 4), "+4C": q(p_day4, 4)},
        "expected_hospital_min_per_hottest_day": {"observed": q(p_day * cond, 7), "+2C": q(p_day2 * cond, 7),
                                                  "+4C": q(p_day4 * cond, 7)},
        "note": "No Davidson/Tennessee blow-up was found in news searches 2012-2025; the yearly rate is a T4 bound "
                "(0-1 per year). Per-event figures: one lane closed in one direction from 15:00."}

    # ---- other evidence
    res["evidence"] = {
        "rut_vs_lst_cross_section": hp["rut_vs_lst"],
        "rut_to_iri": hp["rut_to_iri"],
        "road_lst_vs_air": {k: lv[k] for k in ("road_minus_air_daytime_mean_degC", "slope_road_lst_on_air_within_hour",
                                               "slope_95ci", "frames_used")},
        "rutting_rate_model": rr["summary"],
        "hub311_2023": h311,
        "network": nu["stats"],
    }
    # ---- the twin's own number reproduced
    tw = {"k_rut": 0.0176, "b_iri": 395, "c_speed": 0.0056, "rut_unit": 0.01037}
    res["twin_K11_reproduced"] = {f"+{d}C": round(tw["rut_unit"] * d * tw["k_rut"] * tw["b_iri"] * tw["c_speed"], 5)
                                  for d in (0, 2, 4)}
    res["data_tiers"] = {
        "HPMS rut/IRI/surface/AADT": "T1", "BNA ASOS hourly air temperature": "T1", "hourly road LST July 2023": "T1 (modelled product)",
        "hubNashville 311 (aggregated)": "T1", "network unit responses U": "T2 (reproducible analysis of local data with the twin network)",
        "rut vs LST cross-section, rut->IRI fit": "T2 (reproducible local analysis; not causal)",
        "MEPDG temperature exponent, rut->IRI 40 in/mi": "T3 (transferred, AASHTO MEPDG Manual of Practice)",
        "asphalt modulus-temperature slope beta": "T4 (typical master-curve range, assumption)",
        "pavement excess over air A": "T2/T3 (local road LST minus air)",
        "speed-roughness c": "T3 (Wang et al. 2014, California freeways)",
        "pavement age, asphalt share of rut, maintenance damping": "T4",
        "blow-up rate": "T4", "blow-up timing (95% May-July, 82% 14:00-19:30)": "T3 (Wisconsin DOT study 0092-20-02)"}
    (OUT / "results.json").write_text(json.dumps(res, indent=2))
    show = {k: res[k] for k in ("long_run_warming", "observed_extreme_days_short_term_rutting", "twin_K11_reproduced")}
    show["blow"] = {k: res["concrete_blowups"][k] for k in ("probability_per_hottest_day", "expected_hospital_min_per_hottest_day")}
    print(json.dumps(show, indent=1))


if __name__ == "__main__":
    main()
