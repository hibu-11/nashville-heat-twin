"""Merge results_crash_model.json and results_delay.json into results.json with data tiers and headline
numbers (aggregates only).

    ~/Downloads/nashville-heat-twin/.venv/bin/python validation/heat_crashes/build_results.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
crash = json.loads((HERE / "results_crash_model.json").read_text())
delay = json.loads((HERE / "results_delay.json").read_text())
man = json.loads((HERE / "data" / "crashes_manifest.json").read_text())
ws = crash["warm_season"]
am = delay["added_min_per_ED_trip"]
td = delay["upper_bound_top_down"]

res = {
    "question": "Heat -> traffic crashes -> added travel time to the nearest hospital per ED trip, Davidson County",
    "inputs": [
        {"name": "MNPD police-reported crashes 2019-01..2026-11 (Metro Nashville Open Data)", "tier": "T1",
         "records": man["records"], "retrieved_utc": man["retrieved_utc"], "url": man["url"]},
        {"name": "BNA GHCN-Daily TMAX/TMIN/PRCP/SNOW (NCEI)", "tier": "T1", "url": "https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=USW00013897&startDate=2018-12-01&endDate=2026-11-30&dataTypes=TMAX,TMIN,TAVG,PRCP,SNOW,SNWD,AWND&format=csv&units=standard"},
        {"name": "BNA ASOS hourly (raw/asos_bna_hourly.csv + IEM 2026 download): ice/snow/fog hours, dew point", "tier": "T1", "url_2026": "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=BNA&data=tmpf&data=dwpf&data=relh&data=sknt&data=wxcodes&data=p01i&data=alti&data=skyc1&tz=Etc%2FUTC&format=onlycomma&latlon=no&missing=M&trace=T&report_type=3&year1=2026&month1=1&day1=1&year2=2026&month2=12&day2=1"},
        {"name": "FHWA TMAS hourly volumes, 6 Davidson stations, Jun-Aug 2023 (raw/traffic)", "tier": "T1"},
        {"name": "Crash-temperature model (quasi-Poisson, HAC) on local data", "tier": "T2"},
        {"name": "Twin network, HPMS AADT, BPR, population cells, 12 hospitals (pipeline.access.prepare)", "tier": "T2 (BPR lower-bounds congestion)"},
        {"name": "Incident durations FHWA-HOP-13-042 Table 39 (SHRP2-L08); HCM2010 Ex. 36-25 spread", "tier": "T3 (freeway values transferred to all roads)"},
        {"name": "Capacity remaining HCM2010 Ex. 10-17 (via FHWA-HOP-13-042 Table 40)", "tier": "T3 (freeway values transferred)"},
        {"name": "Share of crashes blocking >=1 lane 0.25-0.60; 2-lane share 0.05-0.20; urban duration scale 0.5-1.2", "tier": "T4"},
        {"name": "ED arrival hourly profile = TMAS weekday traffic profile or uniform (50/50)", "tier": "T4"},
        {"name": "Travel Time Index 1.22 Nashville-Davidson (TTI Urban Mobility Report 2019, Table 1, 2017 data)", "tier": "T2", "url": "https://static.tti.tamu.edu/tti.tamu.edu/documents/umr/archive/mobility-report-2019.pdf"},
        {"name": "Incidents = 25% of congestion (FHWA 2005 Traffic Congestion and Reliability, Fig. ES.2)", "tier": "T3 (national)"},
        {"name": "Warming slope: local hinge >90 F (T2, CI includes 0) or literature 0.9-1.6 %/C (T3)", "tier": "T2/T3"},
    ],
    "crash_effect": {
        "tier": "T2",
        "warm_season_reference": ws["reference"],
        "moderate_heat_90_94F": ws["rr_moderate_90_94F"] | {"days": ws["days_moderate_90_94F"]},
        "extreme_heat_ge95F": ws["rr_extreme_ge95F"] | {"days": ws["days_extreme_ge95F"]},
        "top5pct_ge98F": ws["rr_top5pct_ge_p95"],
        "top1pct_ge100F": ws["rr_top1pct_ge_p99"],
        "heatwave_2d_ge98F": ws["rr_heatwave_2d_ge_p95"],
        "per_C_above_90F": ws["hinge_90F"]["rr_per_C_above"],
        "full_year_ge95F_vs_70_79F": crash["full_year_bins"]["rr_quasi_poisson_hac"]["ge95"],
        "extra_crashes_per_extreme_day": delay["extra_crashes_per_day"]["extreme_now"],
        "baseline_crashes_per_day": crash["counterfactual_mean_crashes_on_extreme_days_without_heat"],
        "by_type_extreme": {k: v["rr_extreme"] for k, v in crash["outcomes"].items()},
        "by_time_extreme": {k: v["rr_extreme"] for k, v in crash["time_of_day"].items() if k != "hours"},
        "lags_extreme": crash["lags"],
        "sensitivity_extreme": {k: v["rr_extreme"] for k, v in crash["sensitivity"].items()},
        "exposure_volume_change_tmas_2023": crash["exposure_tmas_2023"],
    },
    "added_minutes_per_ED_trip_nearest_hospital": {
        "tier": "T3 (weakest inputs T4: lane-blocking share, ED arrival profile)",
        "bottom_up_network_model": {
            "moderate_90_94F_now": am["moderate_90_94F_now"],
            "extreme_ge95F_now": am["extreme_ge95F_now"],
            "extreme_plus2C": {"local_slope": am["extreme_plus2C_local_slope"], "literature_slope": am["extreme_plus2C_literature_slope"]},
            "extreme_plus4C": {"local_slope": am["extreme_plus4C_local_slope"], "literature_slope": am["extreme_plus4C_literature_slope"]},
        },
        "upper_bound_full_closure": delay["upper_bound_full_closure"],
        "upper_bound_top_down": td,
        "all_crashes_on_an_extreme_day_bottom_up": delay["all_crashes_on_an_extreme_day"],
        "probability_trip_meets_heat_extra_incident_extreme_day": delay["p_trip_meets_extra_incident_extreme_day"],
        "conditional_delay_given_route_through_active_incident_min": delay["conditional_delay_given_route_through_active_incident_min"],
        "baseline_pop_mean_min_to_nearest_hospital": delay["baseline_pop_mean_min_to_nearest_hospital"],
    },
    "extreme_days_per_year_ge95F_shifted_2019_2026": delay["extreme_days_per_year_ge95F"],
    "ed_demand_from_extra_injury_crashes": {
        "injury_crash_rr_extreme": crash["outcomes"]["injury"]["rr_extreme"],
        "injury_crashes_per_day": crash["outcomes"]["injury"]["mean_per_day"],
        "note": "No detectable increase in injury crashes; extra ED visits from heat crashes ~0 (95% CI about -0.9 to +1.0 injury crashes/day)."},
    "recommendation": "Do not add as a simulated link; record as a deferred/negligible pathway (bounded < 0.06 min per ED trip at +4 C).",
}
(HERE / "results.json").write_text(json.dumps(res, indent=1))
print("wrote results.json")
