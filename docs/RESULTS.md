# Results — heat-cascade model v0

Generated from cascade run `cascade-20261110T212705Z-72f1c05324` (build `20261110T205908Z-b0b31216`, code `git:6e01edb-dirty`, seed 20261027, 2,000 Monte Carlo runs per scenario plus 500 runs at mid parameters). Period 2023-06-01 – 2023-08-31, 2,208 hours. Methods: [HANDBOOK.md](HANDBOOK.md).

> These are preliminary results from a model with placeholder links and parameters (HANDBOOK §3.4). They show how the coupled system responds under stated assumptions; they are not estimates of actual outages.

## 1. Network

| Element | Count |
| --- | --- |
| Substations (OSM, AOI + 4 km) | 159 |
| Service zones (placeholder) | 112 |
| Supply edges | 234 |
| Load-transfer peer pairs | 148 |
| Hospitals | 12 |
| Nursing homes | 24 |
| Dialysis facilities | 20 |
| Water works | 9 |
| Traffic signals | 1,425 |
| Road segments with a signal | 1,765 |
| Population in service zones | 702,461 (age 65+: 89,379) |

## 2. Scenarios (season totals, Jun–Aug)

Mean over runs, with the 95th percentile in brackets. Scenarios add a uniform offset to the observed 2023 air temperature.

| Scenario | Peak air temp. | Runs with any failure | Thermal failures | Overload trips | Trips per thermal failure | Person-hours without power | Compound heat–outage person-hours | Dialysis facility-hours down |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 observed | 36.7 °C | 17.7% | 3.6 [10] | 18.4 [34] | 0.60 | 776,836 [1,253,057] | 210,031 [644,938] | 33.0 |
| +2 °C | 38.7 °C | 42.1% | 29.5 [187] | 124.9 [587] | 1.71 | 6,016,354 [30,019,375] | 2,249,047 [14,190,940] | 224.4 |
| +4 °C | 40.7 °C | 69.4% | 156.6 [882] | 616.1 [3,360] | 8.00 | 29,991,519 [154,859,910] | 13,965,117 [72,755,293] | 1,117.5 |

With every parameter at its mid value (observed 2023), the mean is 0.00 thermal failures and 0 person-hours without power. Most of the risk in the full Monte Carlo therefore comes from the tails of the parameter ranges, not from the Bernoulli draws.

## 3. Sensitivity (observed 2023 scenario)

Spearman ρ between each sampled parameter and the season totals of a run. Sorted by |ρ| with person-hours without power.

| Parameter | Name | Basis | ρ person-hours | ρ compound person-hours | ρ thermal failures | ρ overload trips |
| --- | --- | --- | --- | --- | --- | --- |
| `C-P1.Kd` | K_design | assumption | 0.45 | 0.45 | 0.46 | 0.41 |
| `C-P3.sigma` | sigma | assumption | 0.33 | 0.33 | 0.34 | 0.28 |
| `C-P3` | theta_50 | assumption | -0.25 | -0.25 | -0.25 | -0.23 |
| `C-P2.dTOR` | dTheta_TO_R | standard | 0.12 | 0.12 | 0.12 | 0.12 |
| `C-P2.dHR` | dTheta_H_R | standard | 0.11 | 0.11 | 0.12 | 0.10 |
| `C-POP2` | T_heat | assumption | 0.06 | 0.05 | 0.06 | 0.04 |
| `C-P1.Td` | T_design | assumption | -0.05 | -0.05 | -0.05 | -0.05 |
| `C-P6` | repair_hours | internal | 0.04 | 0.04 | 0.03 | 0.02 |
| `C-T2` | p_no_battery | literature | -0.04 | -0.04 | -0.04 | -0.05 |
| `C-P2.tau` | tau_TO | standard | -0.03 | -0.03 | -0.04 | -0.04 |
| `C-P1` | beta | internal | -0.03 | -0.03 | -0.02 | -0.03 |
| `C-P9.avail` | a | literature | 0.03 | 0.03 | 0.04 | 0.02 |
| `C-H2` | p_backup_fail | literature | -0.02 | -0.03 | -0.02 | -0.02 |
| `C-P9` | T_lim | assumption | 0.02 | 0.02 | 0.03 | -0.02 |
| `C-P9.imp` | P_imp | literature | -0.02 | -0.02 | -0.01 | 0.01 |
| `C-W2` | p_backup_fail | literature | 0.02 | 0.01 | 0.02 | 0.03 |
| `C-W3` | storage_hours | internal | 0.01 | 0.01 | 0.01 | 0.02 |
| `C-P2.R` | R | standard | -0.01 | -0.01 | -0.01 | -0.01 |
| `C-P9.flow` | f_low | assumption | -0.01 | -0.01 | -0.01 | -0.02 |
| `C-P4` | alpha | internal | 0.01 | 0.00 | 0.01 | -0.01 |
| `C-H1` | p_backup_fail | literature | -0.01 | -0.01 | 0.00 | 0.01 |
| `C-P9.span` | span | assumption | 0.00 | 0.01 | -0.00 | 0.01 |
| `C-P9.Qmin` | Q_min | assumption | -0.00 | -0.00 | -0.01 | 0.00 |

## 4. Validation

| Check | Result |
| --- | --- |
| V1 Model vs EAGLE-I, all hours (Spearman ρ, 95% day-block CI) | 0.02 [-0.07, 0.14] (n = 2,208 h, 92 days) |
| V2 Model vs EAGLE-I, non-storm hours | 0.01 [-0.09, 0.11] (n = 1,994 h, 92 days) |
| V3 Air temperature vs EAGLE-I, non-storm hours (data only) | 0.19 [0.10, 0.28] (n = 1,994 h, 92 days) |
| V3 Daily max air temperature vs daily max outages (data only) | 0.22 [0.02, 0.42] (n = 92 days) |
| Model daily max vs observed daily max | 0.17 [-0.04, 0.39] (n = 92 days) |
| V4 Pavement requests (2023-07-01 – 2023-07-21, 153 of 15,580 segments): AUC of P(T7 > x50) (Eq. 15) | 0.754 |
| V4 Same, T7 itself / single-day peak LST | 0.754 / 0.753 |
| V5 Same, segment length only (baseline) | 0.830 |
| V5 Same, T7 within segment-length quintiles | 0.677 |
| V4 All road requests (pavement + other road), LST period, 765 segments | 0.713 (length only 0.797; within length quintiles 0.645) |
| V4 Pavement requests, Jun–Aug (560 segments) | 0.722 (length only 0.797; within length quintiles 0.657) |

Observed customers out (Davidson County, EAGLE-I) on non-storm hours, by air temperature:

| Air temperature | Hours | Median | 90th percentile | Share of hours > 1,000 customers |
| --- | --- | --- | --- | --- |
| (20, 24] °C | 559 | 11 | 564 | 8.8% |
| (24, 28] °C | 630 | 13 | 710 | 6.5% |
| (28, 30] °C | 262 | 17 | 339 | 4.6% |
| (30, 32] °C | 166 | 16 | 552 | 7.8% |
| (32, 34] °C | 119 | 17 | 619 | 4.2% |
| (34, 36] °C | 40 | 46 | 238 | 7.5% |
| (36, 40] °C | 14 | 44 | 242 | 0.0% |

## 5. Substations with the highest expected outage hours (observed 2023)

| Substation | Type | Max kV | Expected hours down | Peak mean hot-spot (°C) |
| --- | --- | --- | --- | --- |
| Edgehill Substation | distribution | 69.0 | 4.87 | 103.1 |
| w207869586 | distribution | 69.0 | 4.80 | 102.9 |
| Green Hills Substation | distribution | 69.0 | 4.80 | 104.7 |
| w1088464206 | minor_distribution | 23.9 | 4.79 | 104.7 |
| Peabody Substation | distribution | 69.0 | 4.78 | 105.6 |
| Battlefield Substation | distribution | 69.0 | 4.77 | 104.3 |
| 11th Avenue Substation | — | 69.0 | 4.77 | 105.8 |
| Sharondale Substation | distribution | 69.0 | 4.75 | 103.4 |
| w208608293 | distribution | 69.0 | 4.73 | 99.8 |
| w207878703 | distribution | 69.0 | 4.72 | 97.9 |

## 6. Pavement module

15,580 segments with hourly LST. Maximum 7-day running mean of daily-max LST (T7): 5th / 50th / 95th percentile 58.8 / 62.5 / 66.5 °C. Mean P(T7 > x50) = 0.361; 2,289 segments with P > 0.5.

## 7. Urban air-temperature field (M-6)

Regressions on the 2022 heat-mapping traverses (aggregated to 100 m cells, 1 km spatial-block cross-validation). Predictors: impervious share and forest share within 90 m and 510 m, water share within 990 m, distance to water, elevation and topographic position.

| Period | Anchor (local hour) | Cells | CV RMSE | Null RMSE | CV R² | Anomaly at BNA |
| --- | --- | --- | --- | --- | --- | --- |
| morning | 6.5 | 3,253 | 0.627 °C | 0.954 °C | 0.569 | +1.23 °C |
| afternoon | 15.5 | 2,460 | 0.588 °C | 0.668 °C | 0.225 | +0.16 °C |
| evening | 19.5 | 2,286 | 0.443 °C | 0.694 °C | 0.592 | +0.15 °C |

The traverse files carry no date. Closest BNA match: 2022-08-14 (RMSE 0.99 °C over the three periods); next 2022-06-29, 2022-07-14. To be confirmed with the campaign organisers.

Substation temperature offsets relative to BNA: -2.81 to 0.86 °C (mean -0.68); zones -2.59 to 0.62 °C.

| Observed 2023, same random draws | Urban field (M-6) | BNA everywhere (A-D4) |
| --- | --- | --- |
| Thermal failures, mean | 3.6 | 4.9 |
| Overload trips, mean | 18.4 | 19.9 |
| Person-hours without power, mean | 776,835.7 | 1,003,772.2 |
| Compound person-hours, mean | 210,030.6 | 337,733.1 |

## 8. River temperature → thermal derating → system supply (M-18)

Stream temperature (Mohseni et al. 1998) fitted on 161 TDEC main-stem samples against the 7-day mean BNA air temperature: RMSE 2.38 °C, R² 0.86, upper asymptote 30.2 °C. Excluded: Clay County (CUMBE381.1CY) is cold tailwater below Wolf Creek Dam.

| Plant | Cooling | Summer capacity |
| --- | --- | --- |
| Cumberland (TN) (Stewart Co.) | ON (once-through) | 2,470 MW |
| Gallatin (TN) (Sumner Co.) | ON (once-through) | 1,556 MW |

TVA operable summer capacity 38,472 MW (EIA-860 2022).

| Summer | Max modelled river temp. | Min discharge | TVA peak demand |
| --- | --- | --- | --- |
| 2014 | 26.11 °C | 6,610 cfs | — MW |
| 2015 | 26.54 °C | 6,040 cfs | 29,041 MW |
| 2016 | 26.81 °C | 5,930 cfs | 29,751 MW |
| 2017 | 27.07 °C | 7,510 cfs | 29,845 MW |
| 2018 | 26.78 °C | 6,720 cfs | 28,764 MW |
| 2019 | 26.6 °C | 8,550 cfs | 29,568 MW |
| 2020 | 27.03 °C | 6,320 cfs | 28,926 MW |
| 2021 | 26.77 °C | 6,250 cfs | 30,340 MW |
| 2022 | 27.07 °C | 5,840 cfs | 31,617 MW |
| 2023 | 27.1 °C | 4,420 cfs | 31,846 MW |
| 2024 | 27.1 °C | 5,710 cfs | 30,926 MW |
| 2025 | 27.32 °C | 6,090 cfs | 32,126 MW |

| Scenario | Runs with any system shed | Mean shed hours | Mean peak derate | Mean derate hours |
| --- | --- | --- | --- | --- |
| +0 °C | 0.0% | 0.0 | 192 MW | 4.42 |
| +2 °C | 0.0% | 0.0 | 192 MW | 4.42 |
| +4 °C | 4.2% | 0.23 | 192 MW | 4.42 |

Shed in the warming scenarios comes from TVA demand rising with the C-P1 load slope against a placeholder supply margin (C-P9.avail, C-P9.imp), not from river derating. Section 10 rejects parameter sets that shed load in an observed summer.

## 9. Network access (M-28 / M-29)

Road network from TIGER segments in the AOI: 69,707 edges, 59,400 nodes, 99.0% of nodes in the main component. HPMS 2024 AADT matched to 20.6% of edges (15.6% of length); the rest use class defaults. Hourly profile from TMAS weekdays. 695,003 residents in 14,602 cells of 250 m; 31.4% of edges are signal-controlled.

Population-weighted travel time to the nearest available facility (minutes; 90th percentile in brackets).

| Condition | Local hour | Expected degraded segments | Hospital | Dialysis | Fire / EMS | Share > 8 min to EMS |
| --- | --- | --- | --- | --- | --- | --- |
| night | 3 | — | 7.72 [14.21] (12 open) | 6.73 [11.70] (17 open) | 5.21 [9.27] (34 open) | 16.4% |
| am_peak | 8 | — | 7.77 [14.34] (12 open) | 6.76 [11.77] (17 open) | 5.24 [9.34] (34 open) | 16.8% |
| pm_peak | 17 | — | 7.81 [14.44] (12 open) | 6.78 [11.83] (17 open) | 5.26 [9.39] (34 open) | 17.1% |
| all_signals_dark_pm | 17 | — | 8.81 [16.87] (12 open) | 7.37 [13.47] (17 open) | 5.80 [10.79] (34 open) | 22.9% |
| stress_+0 | 18 | 37.5 | 7.77 [14.33] (12 open) | 6.76 [11.77] (17 open) | 5.23 [9.33] (34 open) | 16.8% |
| stress_+2 | 18 | 196.8 | 7.78 [14.36] (12 open) | 6.76 [11.78] (17 open) | 5.24 [9.34] (34 open) | 16.8% |
| stress_+4 | 18 | 562.8 | 7.82 [14.45] (12 open) | 6.78 [11.84] (17 open) | 5.26 [9.38] (34 open) | 17.1% |

Stress conditions use expected capacity, 1 − (1 − φ_dark)·P(signal dark), and drop facilities with P(down) ≥ 0.5. `all_signals_dark_pm` is an upper bound: every signal-controlled link at φ_dark in the evening peak.

## 10. Multi-year calibration against EAGLE-I (M-43)

Run `calibration-20261030T213618Z-45a0e28623`: summers 2015–2025, 2,000 prior runs (same parameter draws every year). Years left out for EAGLE-I coverage (background < 100 customers): 2018. 0 runs rejected because they shed TVA load in an observed summer (A-C3).

**Summary statistic (ABC).** S = mean daily max customers out, hot (Tmax >= 35 C) minus cool (< 32 C) non-storm days. Observed S = **693 ± 429** customers (93 hot and 329 cool days). The prior runs give S = 0 / 0 / 27,407 (5th / 50th / 95th percentile); 78.6% of runs lie within 2 SE of the observation. Weights w ∝ exp(−(S_r − S_obs)² / 2 SE²) give an effective sample size of **1441.8** and a posterior mean S of 77.

Diagnostic: the full daily negative-binomial likelihood collapses onto a few runs (ESS 1.4, largest weight 0.8558), so it is not used for the posterior.

| Summer | Non-storm days | Hot non-storm days (Tmax ≥ 35 °C) | Background (customers) | NB shape k | Max observed | Model mean on hot days |
| --- | --- | --- | --- | --- | --- | --- |
| 2015 | 71 | 2 | 876 | 0.561 | 30,336 | 2,044 |
| 2016 | 56 | 9 | 814 | 0.5 | 6,835 | 2,184 |
| 2017 | 69 | 5 | 820 | 0.371 | 10,955 | 2,639 |
| 2018 | 60 | 6 | 4 | 50.0 | 12 | 2,878 |
| 2019 | 59 | 6 | 1,246 | 0.861 | 5,307 | 1,599 |
| 2020 | 56 | 2 | 855 | 0.653 | 4,276 | 3,885 |
| 2021 | 74 | 8 | 1,575 | 0.788 | 8,260 | 2,205 |
| 2022 | 69 | 15 | 901 | 0.394 | 6,120 | 7,360 |
| 2023 | 63 | 6 | 1,562 | 0.395 | 20,111 | 6,728 |
| 2024 | 80 | 24 | 1,421 | 0.589 | 7,342 | 8,453 |
| 2025 | 70 | 16 | 1,391 | 0.559 | 11,130 | 4,638 |

| Parameter | Basis | Prior 5 / 50 / 95 | Posterior 5 / 50 / 95 | Shift (prior SD) |
| --- | --- | --- | --- | --- |
| `C-P1.Kd` K_design | assumption | 0.7475 / 0.8481 / 0.9527 | 0.7422 / 0.8348 / 0.931 | -0.22 |
| `C-P3` theta_50 | assumption | 133.393 / 139.96 / 146.956 | 133.642 / 140.429 / 147.149 | +0.10 |
| `C-P3.sigma` sigma | assumption | 5.996 / 8.1939 / 10.7431 | 5.9314 / 8.04 / 10.6 | -0.10 |
| `C-P2.dTOR` dTheta_TO_R | standard | 51.6688 / 55.0304 / 58.4033 | 51.5637 / 54.9348 / 58.2193 | -0.07 |
| `C-P2.dHR` dTheta_H_R | standard | 21.625 / 25.0092 / 28.3105 | 21.5567 / 24.9047 / 28.2048 | -0.04 |
| `C-POP2` T_heat | assumption | 30.7631 / 32.2415 / 34.0585 | 30.7718 / 32.1847 / 34.0814 | -0.04 |
| `C-H2` p_backup_fail | assumption | 0.1632 / 0.2991 / 0.4394 | 0.1668 / 0.3013 / 0.4401 | +0.04 |
| `C-P1.Td` T_design | assumption | 93.636 / 94.984 / 96.359 | 93.6382 / 95.0099 / 96.4009 | +0.03 |
| `C-P6` repair_hours | assumption | 6.0854 / 11.6624 / 19.6721 | 6.0846 / 11.4701 / 19.7263 | -0.03 |
| `C-P9` T_lim | assumption | 29.716 / 31.0528 / 32.378 | 29.6839 / 31.0364 / 32.358 | -0.03 |
| `C-W2` p_backup_fail | assumption | 0.0872 / 0.1647 / 0.2573 | 0.0851 / 0.1624 / 0.2578 | -0.02 |
| `C-P2.tau` tau_TO | standard | 2.3073 / 3.0058 / 3.6966 | 2.3131 / 3.0091 / 3.6995 | +0.02 |
| `C-H1` p_backup_fail | assumption | 0.033 / 0.0677 / 0.1264 | 0.0322 / 0.0674 / 0.1261 | -0.02 |
| `C-P4` alpha | internal | 0.2727 / 0.5982 / 1.1817 | 0.278 / 0.6001 / 1.1767 | +0.01 |
| `C-P9.flow` f_low | assumption | 0.1573 / 0.2742 / 0.4321 | 0.1575 / 0.2735 / 0.4332 | +0.01 |
| `C-W3` storage_hours | assumption | 8.2917 / 13.7264 / 20.7413 | 8.301 / 13.7462 / 20.825 | +0.01 |
| `C-P9.span` span | assumption | 3.6698 / 5.2656 / 7.0886 | 3.6881 / 5.2578 / 7.1064 | +0.01 |
| `C-P9.avail` a | assumption | 0.8373 / 0.8764 / 0.9115 | 0.8373 / 0.876 / 0.9116 | -0.01 |
| `C-T2` p_no_battery | assumption | 0.5815 / 0.7497 / 0.9176 | 0.5866 / 0.7493 / 0.9187 | +0.01 |
| `C-P9.imp` P_imp | assumption | 515.911 / 1515.91 / 2564.06 | 498.826 / 1495.01 / 2564.76 | -0.01 |
| `C-P1` beta | internal | 0.0193 / 0.0257 / 0.0345 | 0.0192 / 0.0257 / 0.0345 | -0.01 |
| `C-P9.Qmin` Q_min | assumption | 3319.01 / 4006.34 / 4689.78 | 3319.05 / 4001.97 / 4686.25 | -0.00 |
| `C-P2.R` R | standard | 3.5247 / 4.4992 / 5.5095 | 3.5268 / 4.4973 / 5.5002 | -0.00 |

**Data only (no model).** Daily max air temperature vs daily max customers out on non-storm days, all summers pooled: -0.00 [-0.08, 0.06] (n = 667 days). Median daily max on hot days (≥ 35 °C, n = 93) 307 vs cool days (< 32 °C, n = 329) 395 customers; difference -88 [-258, 239].

| Daily max temperature | Days | Median | 90th percentile | Share of days > 1,000 customers |
| --- | --- | --- | --- | --- |
| (20, 28] °C | 59 | 417 | 3,580 | 30.5% |
| (28, 30] °C | 132 | 381 | 2,932 | 33.3% |
| (30, 32] °C | 137 | 364 | 3,642 | 32.8% |
| (32, 34] °C | 203 | 323 | 3,559 | 29.1% |
| (34, 36] °C | 102 | 383 | 3,629 | 29.4% |
| (36, 40] °C | 33 | 307 | 4,637 | 39.4% |

By-year Spearman ρ: 2015 -0.04, 2016 0.00, 2017 0.14, 2019 -0.27, 2020 0.04, 2021 -0.07, 2022 0.09, 2023 0.22, 2024 -0.10, 2025 -0.12.

## 11. Core skeleton model

Run `core-20261202T032634Z-2de189cbd0`: 2,000 Monte Carlo runs per scenario, links K1, K2, K3, K5, K6, K7, K8, K9, K10, K11; deferred D1, D2, D3, D5, D6, D7, D8, D9, D10, D12, D13; power model `load` (K2–K3), supply dependency off (D13). Selection and equations: [CORE_MODEL.md](CORE_MODEL.md). Population in zones 702,461 (65+ 89,379, below poverty 98,031).

Values are means per run unless marked median (p95; mean). Time to care is computed per ED visit on each run's peak day (pipeline.care): travel to the nearest open hospital plus waiting at per-hospital queues.

| Output | +0 °C | +2 °C | +4 °C |
| --- | --- | --- | --- |
| Runs with any outage | 14.2% | 24.5% | 35.7% |
| Thermal failures (core) | 1.72 | 7.03 | 22.66 |
| Thermal failures + overload trips (full) | 22.00 | 154.41 | 772.63 |
| Person-hours without power (core) | 19,410 | 81,379 | 258,127 |
| Person-hours without power (full) | 776,836 | 6,016,354 | 29,991,519 |
| Person-hours without AC due to outages | 18,272 | 76,612 | 242,824 |
| Indoor heat person-hours from outages, all | 892 | 6,384 | 25,468 |
| … aged 65+ | 105 | 770 | 3,179 |
| … below poverty | 128 | 936 | 3,649 |
| Background indoor heat person-hours (homes without AC) | 33,721,390 | 58,919,728 | 79,157,694 |
| Highest indoor temperature in an AC home during an outage (°C) | 33.7 | 36.9 | 38.7 |
| Hospital hours closed (core): all | 0.05 | 0.13 | 0.41 |
| … from power (backup failed) | 0.05 | 0.13 | 0.41 |
| … from water (on-site supply exhausted) | 0.00 | 0.00 | 0.00 |
| Water-out hours (system) | 0.00 | 0.00 | 0.00 |
| Runs with a TVA shortfall (deferred D12; only with --shortfall) | — | — | — |
| K8 runs with degraded segments or hospital closures | 14.5% | 24.6% | 36.1% |
| K8 hospital Δ population mean, min (p99) | 0.009 (0.16) | 0.022 (0.53) | 0.035 (0.76) |
| K8 hospital largest cell increase p95, min | 1.3 | 2.4 | 3.4 |
| K10 excess heat-illness ED visits (summer) | 135.9 | 237.2 | 318.6 |
| K10 visits by ventilator and other device users (summer) | 1.0 | 4.0 | 12.6 |
| K10 peak-day extra visits: heat illness / device users | 4.0 / 0.4 | 4.1 / 1.0 | 4.1 / 2.1 |
| Per ED visit: added travel (rerouting + congestion), min | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) |
| Per ED visit: added congestion only, min | 0.000 (0.020; mean 0.010) | 0.000 (0.060; mean 0.010) | 0.000 (0.090; mean 0.020) |
| Per ED visit: added delay from rutting (K11), min | 0.0000 (0.0000; mean 0.0000) | 0.0000 (0.0000; mean 0.0000) | 0.0000 (0.0000; mean 0.0000) |
| Per ED visit: added waiting, min | 1.3 (4.0; mean 1.7) | 1.4 (5.0; mean 2.1) | 1.5 (7.8; mean 2.9) |
| **Time to care per ED visit (travel + waiting), min** | **1.3 (4.0; mean 1.7)** | **1.4 (5.1; mean 2.1)** | **1.5 (8.1; mean 2.9)** |
| Share of visits at hospitals at the queue cap (ρ = 0.95) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) |

Validation: ρ(model, EAGLE-I) all hours 0.11 [0.01, 0.20] (n = 2,208 h, 92 days); non-storm 0.06 [-0.03, 0.14] (n = 1,994 h, 92 days).

| Parameter | Basis | ρ with person-hours without power | ρ with indoor heat person-hours from outages |
| --- | --- | --- | --- |
| `C-P1.Kd` K_design | assumption | 0.414 | 0.182 |
| `C-P3.sigma` sigma | assumption | 0.371 | 0.143 |
| `C-P3` theta_50 | assumption | -0.246 | -0.114 |
| `C-P2.dHR` dTheta_H_R | standard | 0.122 | 0.049 |
| `C-P2.dTOR` dTheta_TO_R | standard | 0.074 | 0.02 |
| `C-P6.sigma` sigma_R | internal | 0.036 | 0.009 |
| `C-B1` tau_b | literature | -0.035 | -0.116 |
| `C-B3` T_set | literature | -0.034 | 0.023 |

### 11.1 Knockout contributions

`python -m pipeline.contrib` (500 runs, 2026-12-02): share of time to care (mean per ED visit) lost when only that relation is switched off (negative = buffer). Series links share values; figures do not add up. Method: CORE_MODEL §4.2.

| Relation | Switched off | time to care +2 °C | time to care +4 °C | travel part (last) | waiting part (last) |
| --- | --- | ---: | ---: | ---: | ---: |
| R01 | county-mean temperature everywhere (no spatial temperature field) | 3% | 4% | 100% | 4% |
| R14 | dark signals keep full capacity (R14–R16 are in series, so one knockout covers all three) | 0% | 1% | 0% | 0% |
| R17 | closed hospitals keep their patients and capacity (no rerouting, no capacity loss) | -0% | 1% | 100% | 1% |
| R22 | extra care demand does not lengthen waiting | 99% | 99% | 0% | 100% |
| R27 | rutting does not deepen with warming (no rutting delay) | 0% | 0% | 0% | 0% |
| R02 | cooling load does not respond to temperature (load = base load) | 21% | 35% | 100% | 35% |
| R03a | hot spot sees each station's period-mean ambient instead of the hourly value | 21% | 30% | 100% | 30% |
| R03b | hot spot sees each run's period-mean cooling load instead of the hourly load | 21% | 35% | 100% | 35% |
| R04 | no thermal failures (p = 0) | 21% | 35% | 100% | 35% |
| R07 | a failed station returns after one hour | 19% | 32% | 100% | 32% |
| R09 | water plants never lose power | 0% | 0% | 0% | 0% |
| R10 | no storage buffer: water is lost as soon as every plant stops | 0% | 0% | 0% | 0% |
| R11 | hospitals never lose function from a zone outage | -0% | 1% | 100% | 1% |
| R12 | hospitals ignore water loss | 0% | 0% | 0% | 0% |
| R13 | signals never go dark | 0% | 1% | 0% | 0% |
| R18 | homes with AC keep their set point during outages | 0% | -0% | 0% | -0% |
| R19 | indoor equilibrium is not driven by outdoor temperature (held at the AC set point) | 79% | 66% | 0% | 66% |
| R21 | heat exposure does not raise heat-illness visits (k = 0) | 79% | 66% | 0% | 66% |
| R24 | ventilator and other device users make no visits during outages | 21% | 31% | 25% | 31% |

### 11.2 Line B assumption variants

`python -m pipeline.contrib --variants` (300 runs): only the named T4 parameters are fixed; same random numbers.

| Variant (+4 °C) | Time to care median, min | p95 | mean | Runs over 30 min | Device-user visits |
| --- | ---: | ---: | ---: | ---: | ---: |
| base | 1.47 | 6.1 | 2.41 | 0.7% | 9.8 |
| q = 0 (no device-user visits) | 1.32 | 3.4 | 1.55 | 0.0% | 0.0 |
| q = 0.01 | 1.38 | 3.6 | 1.63 | 0.0% | 1.4 |
| q = 0.15 | 1.62 | 16.5 | 4.17 | 2.0% | 21.7 |
| ED slack (rho0 0.60, D0 1400, W0 20) | 0.25 | 1.0 | 0.36 | 0.0% | 9.8 |
| ED stretched (rho0 0.85, D0 700, W0 45) | 11.52 | 60.3 | 19.25 | 10.7% | 9.8 |
| queue cap 0.90 | 1.47 | 6.1 | 2.33 | 0.3% | 9.8 |
| queue cap 0.98 | 1.47 | 6.1 | 2.57 | 0.7% | 9.8 |

### 11.3 Observed heat waves

Hottest five days of the summer by county-mean daily maximum (gridded air temperature), with one day before and after; +0 °C uses observed temperatures.

| Heat wave | Scenario | Runs with outage | Person-hours without power | Excess heat-illness visits | Device-user visits | Time to care median (p95), min |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2022-07-19 – 2022-07-25 | +0 °C | 12.1% | 10,081 | 23.0 | 0.6 | 1.4 (3.8) |
| 2022-07-19 – 2022-07-25 | +2 °C | 20.0% | 33,258 | 25.5 | 1.6 | 1.5 (4.7) |
| 2023-08-21 – 2023-08-27 | +0 °C | 12.0% | 10,131 | 22.5 | 0.5 | 1.4 (3.9) |
| 2023-08-21 – 2023-08-27 | +2 °C | 19.3% | 32,439 | 26.0 | 1.6 | 1.5 (4.8) |
| 2024-08-25 – 2024-08-31 | +0 °C | 14.6% | 16,821 | 19.7 | 0.8 | 1.4 (4.0) |
| 2024-08-25 – 2024-08-31 | +2 °C | 23.6% | 45,901 | 23.9 | 2.1 | 1.5 (5.1) |
| 2025-08-14 – 2025-08-20 | +0 °C | 10.1% | 7,349 | 21.1 | 0.4 | 1.3 (3.5) |
| 2025-08-14 – 2025-08-20 | +2 °C | 18.8% | 24,195 | 25.1 | 1.3 | 1.4 (4.5) |

### 11.4 What drives the extreme runs

`python -m pipeline.extremes`. Each run's added time per ED visit is split by Shapley decomposition over four causes on the peak day (heat-illness visits, device-user visits, hospital capacity lost to power and to water); congestion and rutting are additive. Runs are grouped by their time to care.

**+2 °C — minutes per ED visit by cause**

| Runs (by time to care) | Runs | Total | heat-illness visits | device-user visits | hospital closed (power) | hospital closed (water) | dark-signal congestion | rutting (K11) | Visits at capped hospitals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| below p50 | 1000 | 0.9 | 0.86 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0% |
| p50–75 | 500 | 1.8 | 1.68 | 0.08 | 0.00 | 0.00 | 0.00 | 0.00 | 0% |
| p75–90 | 300 | 2.9 | 2.53 | 0.33 | 0.01 | 0.00 | 0.02 | 0.00 | 0% |
| p90–95 | 100 | 4.3 | 3.12 | 1.14 | 0.04 | 0.00 | 0.03 | 0.00 | 0% |
| p95–99 | 80 | 7.4 | 3.05 | 4.23 | 0.05 | 0.00 | 0.08 | 0.00 | 0% |
| p99 and above | 20 | 29.9 | 2.67 | 22.13 | 5.01 | 0.00 | 0.11 | 0.00 | 2% |

**+2 °C — upstream chain (medians)**

| Variable | Middle 50% of runs | Worst 5% | Worst 1% |
| --- | ---: | ---: | ---: |
| thermal failures | 0 | 30 | 198.5 |
| person-hours without power | 0 | 4.27e+05 | 1.996e+06 |
| hospital hours closed (summer) | 0 | 0 | 1 |
| peak-day heat-illness visits | 4.005 | 4.537 | 3.825 |
| peak-day device-user visits | 0 | 8.129 | 22.95 |
| peak-day open share of hospitals | 1 | 1 | 1 |
| hospitals at the queue cap | 0 | 0 | 0 |
| share of visits at hospitals at the cap | 0 | 0 | 0 |
| K_design | 0.844 | 0.9232 | 0.9594 |
| theta_50 (°C) | 140 | 136.8 | 135.1 |
| sigma (K) | 8.287 | 9.729 | 10.07 |
| repair (h) | 1.592 | 1.588 | 1.564 |
| q (visit probability) | 0.0654 | 0.0797 | 0.0863 |
| battery (h) | 3.034 | 2.805 | 2.342 |
| rho0 | 0.7392 | 0.7782 | 0.7614 |
| D0 | 1,018 | 1,007 | 965.9 |
| W0 (min) | 31.37 | 33.89 | 29.89 |

**+2 °C — path analysis** (outcome log(1 + time to care per ED visit, min); R² of the outcome equation 0.916; 2,000 runs). Standardised total effects with 95% bootstrap intervals and the main routes.

| Parameter | Total effect [95% CI] | Share of explained spread | Main route |
| --- | ---: | ---: | --- |
| rho0 | +0.56 [+0.53, +0.59] | 63% | rho0 → Y (+0.56) |
| K_design | +0.20 [+0.18, +0.21] | 8% | K_design → failures → outage → device_peak → Y (+0.23) |
| W0 | +0.20 [+0.18, +0.21] | 8% | W0 → Y (+0.20) |
| D0 | -0.19 [-0.20, -0.17] | 7% | D0 → Y (-0.19) |
| k_heat | +0.16 [+0.14, +0.18] | 5% | k_heat → heat_peak → Y (+0.16) |
| sigma | +0.16 [+0.14, +0.17] | 5% | sigma → failures → outage → device_peak → Y (+0.18) |
| theta50 | -0.12 [-0.13, -0.10] | 3% | theta50 → failures → outage → device_peak → Y (-0.13) |
| battery | -0.09 [-0.10, -0.07] | 1% | battery → device_peak → Y (-0.09) |
| q | +0.05 [+0.03, +0.07] | 0% | q → device_peak → Y (+0.05) |
| hosp_backup | +0.01 [+0.00, +0.01] | 0% | hosp_backup → hosp_closed → Y (+0.01) |
| cool_slope | -0.01 [-0.02, +0.01] | 0% | cool_slope → failures → outage → device_peak → Y (-0.01) |
| repair | +0.00 [-0.01, +0.01] | 0% | — (+0.00) |

**+4 °C — minutes per ED visit by cause**

| Runs (by time to care) | Runs | Total | heat-illness visits | device-user visits | hospital closed (power) | hospital closed (water) | dark-signal congestion | rutting (K11) | Visits at capped hospitals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| below p50 | 1000 | 0.9 | 0.90 | 0.03 | 0.00 | 0.00 | 0.00 | 0.00 | 0% |
| p50–75 | 500 | 1.9 | 1.73 | 0.20 | 0.00 | 0.00 | 0.01 | 0.00 | 0% |
| p75–90 | 300 | 3.4 | 2.69 | 0.69 | 0.00 | 0.00 | 0.02 | 0.00 | 0% |
| p90–95 | 100 | 6.0 | 2.91 | 2.94 | 0.05 | 0.00 | 0.07 | 0.00 | 0% |
| p95–99 | 80 | 13.4 | 2.31 | 10.30 | 0.70 | 0.00 | 0.11 | 0.00 | 0% |
| p99 and above | 20 | 58.0 | 3.20 | 48.16 | 6.52 | 0.00 | 0.10 | 0.00 | 4% |

**+4 °C — upstream chain (medians)**

| Variable | Middle 50% of runs | Worst 5% | Worst 1% |
| --- | ---: | ---: | ---: |
| thermal failures | 0 | 147.5 | 277.5 |
| person-hours without power | 0 | 1.899e+06 | 3.377e+06 |
| hospital hours closed (summer) | 0 | 0 | 1.5 |
| peak-day heat-illness visits | 4.071 | 4.193 | 3.454 |
| peak-day device-user visits | 0 | 16.01 | 32.75 |
| peak-day open share of hospitals | 1 | 1 | 1 |
| hospitals at the queue cap | 0 | 0 | 1 |
| share of visits at hospitals at the cap | 0 | 0 | 0.0264 |
| K_design | 0.8432 | 0.9327 | 0.9543 |
| theta_50 (°C) | 140.1 | 136.7 | 136.8 |
| sigma (K) | 8.237 | 9.729 | 9.547 |
| repair (h) | 1.593 | 1.589 | 1.584 |
| q (visit probability) | 0.065 | 0.0833 | 0.104 |
| battery (h) | 2.988 | 2.576 | 1.905 |
| rho0 | 0.7408 | 0.763 | 0.7785 |
| D0 | 1,017 | 1,005 | 1,016 |
| W0 (min) | 31.31 | 33.14 | 30.89 |

**+4 °C — path analysis** (outcome log(1 + time to care per ED visit, min); R² of the outcome equation 0.904; 2,000 runs). Standardised total effects with 95% bootstrap intervals and the main routes.

| Parameter | Total effect [95% CI] | Share of explained spread | Main route |
| --- | ---: | ---: | --- |
| rho0 | +0.48 [+0.46, +0.52] | 53% | rho0 → Y (+0.48) |
| K_design | +0.26 [+0.24, +0.28] | 15% | K_design → failures → outage → device_peak → Y (+0.30) |
| sigma | +0.20 [+0.18, +0.22] | 9% | sigma → failures → outage → device_peak → Y (+0.23) |
| W0 | +0.16 [+0.14, +0.18] | 6% | W0 → Y (+0.16) |
| D0 | -0.16 [-0.17, -0.14] | 6% | D0 → Y (-0.16) |
| theta50 | -0.15 [-0.16, -0.13] | 5% | theta50 → failures → outage → device_peak → Y (-0.17) |
| k_heat | +0.12 [+0.11, +0.14] | 4% | k_heat → heat_peak → Y (+0.12) |
| battery | -0.10 [-0.12, -0.08] | 2% | battery → device_peak → Y (-0.10) |
| q | +0.06 [+0.04, +0.07] | 1% | q → device_peak → Y (+0.06) |
| hosp_backup | +0.01 [+0.00, +0.01] | 0% | hosp_backup → hosp_closed → Y (+0.01) |
| repair | -0.00 [-0.01, +0.01] | 0% | — (+0.00) |
| cool_slope | -0.00 [-0.01, +0.01] | 0% | — (+0.00) |

### 11.0 Calibration tiers (main result, lower and upper bound)

Extreme results are reported as a range. The **main result** uses the restoration time and load saturation fitted to local records (VALIDATION.md); the **lower bound** adds the history-matching fragility filter; the **upper bound** draws restoration from storm-period outages, when crews are stretched. The uncalibrated model is shown for reference only: validation rejected it. Added minutes per ED visit on each run's peak day. Worst 5% / worst 1% = mean over runs at or above the 95th / 99th percentile.

**+0 °C**

| Tier | Median | p95 | Mean | Worst 5% | Worst 1% | Summers with an outage | Person-hours without power | Device-user visits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Main result** | 1.28 | 4.0 | 1.71 | 6.9 | **15.3** | 14% | 19,410 | 1.0 |
| Lower bound | 1.25 | 3.7 | 1.56 | 5.0 | 7.5 | 11% | 5,841 | 0.3 |
| Upper bound | 1.32 | 4.4 | 1.88 | 9.4 | 23.9 | 14% | 42,435 | 1.6 |
| Uncalibrated (rejected) | 1.34 | 5.0 | 2.31 | 17.1 | 49.0 | 18% | 50,803 | 3.0 |

**+4 °C**

| Tier | Median | p95 | Mean | Worst 5% | Worst 1% | Summers with an outage | Person-hours without power | Device-user visits |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Main result** | 1.50 | 8.1 | 2.88 | 22.3 | **58.0** | 36% | 258,127 | 12.6 |
| Lower bound | 1.42 | 5.5 | 2.11 | 10.6 | 21.0 | 30% | 89,661 | 4.0 |
| Upper bound | 1.58 | 12.2 | 3.73 | 34.6 | 89.3 | 36% | 558,522 | 20.5 |
| Uncalibrated (rejected) | 2.84 | 178.1 | 28.22 | 331.1 | 496.9 | 69% | 3,087,206 | 165.3 |

Tier definitions: Main result: Fitted restoration time and load saturation; no fragility filter; Lower bound: Main + history-matching fragility filter (rejects draws whose hindcast outage contrast exceeds the observed CI); Upper bound: Main + restoration drawn from storm-period outages (crews stretched); Uncalibrated (rejected): Original parameters: 3× too long restoration, unbounded cooling load.

