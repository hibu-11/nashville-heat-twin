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

Run `core-20261201T182328Z-b1fb2a8780`: 2,000 Monte Carlo runs per scenario, links K1, K2, K3, K5, K6, K7, K8, K9, K10, K11; deferred D1, D2, D3, D5, D6, D7, D8, D9, D10, D12, D13; power model `load` (K2–K3), supply dependency off (D13). Selection and equations: [CORE_MODEL.md](CORE_MODEL.md). Population in zones 702,461 (65+ 89,379, below poverty 98,031).

Values are means per run unless marked median (p95; mean). Time to care is computed per ED visit on each run's peak day (pipeline.care): travel to the nearest open hospital plus waiting at per-hospital queues.

| Output | +0 °C | +2 °C | +4 °C |
| --- | --- | --- | --- |
| Runs with any outage | 7.7% | 15.9% | 27.8% |
| Thermal failures (core) | 0.29 | 1.40 | 5.32 |
| Thermal failures + overload trips (full) | 22.00 | 154.41 | 772.63 |
| Person-hours without power (core) | 2,836 | 15,828 | 59,986 |
| Person-hours without power (full) | 776,836 | 6,016,354 | 29,991,519 |
| Person-hours without AC due to outages | 2,667 | 14,878 | 56,425 |
| Indoor heat person-hours from outages, all | 255 | 1,699 | 7,140 |
| … aged 65+ | 32 | 213 | 866 |
| … below poverty | 38 | 259 | 1,056 |
| Background indoor heat person-hours (homes without AC) | 29,089,943 | 54,572,801 | 76,507,701 |
| Highest indoor temperature in an AC home during an outage (°C) | 31.3 | 36.2 | 42.7 |
| Hospital hours closed (core): all | 0.00 | 0.03 | 0.07 |
| … from power (backup failed) | 0.00 | 0.03 | 0.07 |
| … from water (on-site supply exhausted) | 0.00 | 0.00 | 0.00 |
| Water-out hours (system) | 0.00 | 0.00 | 0.00 |
| Runs with a TVA shortfall (deferred D12; only with --shortfall) | — | — | — |
| K8 runs with degraded segments or hospital closures | 7.8% | 16.2% | 28.1% |
| K8 hospital Δ population mean, min (p99) | 0.002 (0.04) | 0.007 (0.18) | 0.013 (0.32) |
| K8 hospital largest cell increase p95, min | 0.4 | 1.4 | 2.1 |
| K10 excess heat-illness ED visits (summer) | 126.3 | 236.7 | 331.5 |
| K10 visits by ventilator and other device users (summer) | 0.1 | 0.7 | 2.8 |
| K10 peak-day extra visits: heat illness / device users | 4.2 / 0.1 | 4.4 / 0.4 | 4.4 / 1.0 |
| Per ED visit: added travel (rerouting + congestion), min | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) |
| Per ED visit: added congestion only, min | 0.000 (0.000; mean 0.000) | 0.000 (0.020; mean 0.010) | 0.000 (0.050; mean 0.010) |
| Per ED visit: added delay from rutting (K11), min | 0.0000 (0.0000; mean 0.0000) | 0.0000 (0.0000; mean 0.0000) | 0.0000 (0.0000; mean 0.0000) |
| Per ED visit: added waiting, min | 1.3 (3.9; mean 1.6) | 1.4 (4.3; mean 1.9) | 1.5 (5.3; mean 2.1) |
| **Time to care per ED visit (travel + waiting), min** | **1.3 (3.9; mean 1.6)** | **1.4 (4.3; mean 1.9)** | **1.5 (5.3; mean 2.2)** |
| Share of visits at hospitals at the queue cap (ρ = 0.95) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) | 0.000 (0.000; mean 0.000) |

Validation: ρ(model, EAGLE-I) all hours 0.03 [-0.05, 0.11] (n = 2,208 h, 92 days); non-storm 0.02 [-0.05, 0.08] (n = 1,994 h, 92 days).

| Parameter | Basis | ρ with person-hours without power | ρ with indoor heat person-hours from outages |
| --- | --- | --- | --- |
| `C-P3.sigma` sigma | assumption | 0.341 | 0.1 |
| `C-P1.Kd` K_design | assumption | 0.257 | 0.086 |
| `C-P3` theta_50 | assumption | -0.159 | -0.06 |
| `C-P1.g` g | internal | -0.132 | -0.076 |
| `C-P2.dHR` dTheta_H_R | standard | 0.07 | 0.013 |
| `C-P2.dTOR` dTheta_TO_R | standard | 0.064 | 0.039 |
| `C-B1` tau_b | literature | -0.048 | -0.089 |
| `C-T5` phi_dark | literature | -0.041 | -0.027 |

### 11.1 Knockout contributions

`python -m pipeline.contrib` (500 runs, 2026-12-01): share of time to care (mean per ED visit) lost when only that relation is switched off (negative = buffer). Series links share values; figures do not add up. Method: CORE_MODEL §4.2.

| Relation | Switched off | time to care +2 °C | time to care +4 °C | travel part (last) | waiting part (last) |
| --- | --- | ---: | ---: | ---: | ---: |
| R01 | local temperature = background (airport) series everywhere (no urban field) | -9% | -4% | — | -4% |
| R14 | dark signals keep full capacity (R14–R16 are in series, so one knockout covers all three) | 0% | 0% | — | 0% |
| R17 | closed hospitals keep their patients and capacity (no rerouting, no capacity loss) | 0% | 0% | — | 0% |
| R22 | extra care demand does not lengthen waiting | 100% | 100% | — | 100% |
| R27 | rutting does not deepen with warming (no rutting delay) | 0% | 0% | — | 0% |
| R02 | cooling load does not respond to temperature (load = base load) | 8% | 22% | — | 22% |
| R03a | hot spot sees each station's period-mean ambient instead of the hourly value | 8% | 22% | — | 21% |
| R03b | hot spot sees each run's period-mean cooling load instead of the hourly load | 8% | 22% | — | 22% |
| R04 | no thermal failures (p = 0) | 8% | 22% | — | 22% |
| R07 | a failed station returns after one hour | 7% | 19% | — | 19% |
| R09 | water plants never lose power | 0% | 0% | — | 0% |
| R10 | no storage buffer: water is lost as soon as every plant stops | 0% | 0% | — | 0% |
| R11 | hospitals never lose function from a zone outage | 0% | 0% | — | 0% |
| R12 | hospitals ignore water loss | 0% | 0% | — | 0% |
| R13 | signals never go dark | 0% | 0% | — | 0% |
| R18 | homes with AC keep their set point during outages | 0% | 0% | — | 0% |
| R19 | indoor equilibrium is not driven by outdoor temperature (held at the AC set point) | 92% | 78% | — | 79% |
| R21 | heat exposure does not raise heat-illness visits (k = 0) | 92% | 78% | — | 79% |
| R24 | ventilator and other device users make no visits during outages | 8% | 22% | — | 22% |

### 11.2 Line B assumption variants

`python -m pipeline.contrib --variants` (300 runs): only the named T4 parameters are fixed; same random numbers.

| Variant (+4 °C) | Time to care median, min | p95 | mean | Runs over 30 min | Device-user visits |
| --- | ---: | ---: | ---: | ---: | ---: |
| base | 1.57 | 5.6 | 2.23 | 0.3% | 4.5 |
| q = 0 (no device-user visits) | 1.4 | 3.6 | 1.65 | 0.0% | 0.0 |
| q = 0.01 | 1.47 | 3.7 | 1.72 | 0.0% | 0.6 |
| q = 0.15 | 1.59 | 10.9 | 3.16 | 1.0% | 9.2 |
| ED slack (rho0 0.60, D0 1400, W0 20) | 0.25 | 0.7 | 0.32 | 0.0% | 4.5 |
| ED stretched (rho0 0.85, D0 700, W0 45) | 11.63 | 39.7 | 16.33 | 6.7% | 4.5 |
| queue cap 0.90 | 1.57 | 5.6 | 2.18 | 0.3% | 4.5 |
| queue cap 0.98 | 1.57 | 5.6 | 2.27 | 0.7% | 4.5 |

### 11.3 Observed heat waves

Hottest five days of the summer at BNA, with one day before and after; +0 °C uses observed temperatures.

| Heat wave | Scenario | Runs with outage | Person-hours without power | Excess heat-illness visits | Device-user visits | Time to care median (p95), min |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2022-06-20 – 2022-06-26 | +0 °C | 5.8% | 2,116 | 20.1 | 0.1 | 1.4 (3.8) |
| 2022-06-20 – 2022-06-26 | +2 °C | 14.0% | 7,936 | 23.8 | 0.4 | 1.4 (4.2) |
| 2023-08-21 – 2023-08-27 | +0 °C | 6.7% | 1,883 | 23.4 | 0.1 | 1.4 (3.8) |
| 2023-08-21 – 2023-08-27 | +2 °C | 14.4% | 7,543 | 27.7 | 0.3 | 1.4 (4.1) |
| 2024-08-25 – 2024-08-31 | +0 °C | 10.3% | 4,048 | 20.6 | 0.2 | 1.4 (3.8) |
| 2024-08-25 – 2024-08-31 | +2 °C | 18.6% | 11,660 | 25.4 | 0.5 | 1.5 (4.3) |
| 2025-08-14 – 2025-08-20 | +0 °C | 5.2% | 1,375 | 22.5 | 0.1 | 1.3 (3.7) |
| 2025-08-14 – 2025-08-20 | +2 °C | 13.1% | 6,992 | 26.6 | 0.3 | 1.4 (4.1) |

### 11.4 What drives the extreme runs

`python -m pipeline.extremes`. Each run's added time per ED visit is split by Shapley decomposition over four causes on the peak day (heat-illness visits, device-user visits, hospital capacity lost to power and to water); congestion and rutting are additive. Runs are grouped by their time to care.

**+2 °C — minutes per ED visit by cause**

| Runs (by time to care) | Runs | Total | heat-illness visits | device-user visits | hospital closed (power) | hospital closed (water) | dark-signal congestion | rutting (K11) | Visits at capped hospitals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| below p50 | 1000 | 0.9 | 0.90 | 0.01 | 0.00 | 0.00 | 0.00 | 0.00 | 0% |
| p50–75 | 500 | 1.8 | 1.70 | 0.06 | 0.00 | 0.00 | 0.01 | 0.00 | 0% |
| p75–90 | 300 | 2.7 | 2.55 | 0.13 | 0.00 | 0.00 | 0.01 | 0.00 | 0% |
| p90–95 | 100 | 3.8 | 3.49 | 0.26 | 0.01 | 0.00 | 0.01 | 0.00 | 0% |
| p95–99 | 80 | 5.6 | 4.46 | 1.08 | 0.00 | 0.00 | 0.02 | 0.00 | 0% |
| p99 and above | 20 | 16.3 | 2.80 | 11.23 | 2.13 | 0.00 | 0.13 | 0.00 | 1% |

**+2 °C — upstream chain (medians)**

| Variable | Middle 50% of runs | Worst 5% | Worst 1% |
| --- | ---: | ---: | ---: |
| thermal failures | 0 | 0 | 13.5 |
| person-hours without power | 0 | 0 | 2.941e+05 |
| hospital hours closed (summer) | 0 | 0 | 0 |
| peak-day heat-illness visits | 4.231 | 5.194 | 3.943 |
| peak-day device-user visits | 0 | 0 | 11.9 |
| peak-day open share of hospitals | 1 | 1 | 1 |
| hospitals at the queue cap | 0 | 0 | 0 |
| share of visits at hospitals at the cap | 0 | 0 | 0 |
| K_design | 0.8344 | 0.8591 | 0.8816 |
| theta_50 (°C) | 140.5 | 139.5 | 137.9 |
| sigma (K) | 8.291 | 8.902 | 9.934 |
| repair (h) | 1.59 | 1.583 | 1.606 |
| q (visit probability) | 0.0658 | 0.0729 | 0.0824 |
| battery (h) | 2.971 | 2.694 | 2.037 |
| rho0 | 0.7357 | 0.7969 | 0.7639 |
| D0 | 1,017 | 933.9 | 1,019 |
| W0 (min) | 31.21 | 33.35 | 32.75 |

**+2 °C — path analysis** (outcome log(1 + time to care per ED visit, min); R² of the outcome equation 0.916; 2,000 runs). Standardised total effects with 95% bootstrap intervals and the main routes.

| Parameter | Total effect [95% CI] | Share of explained spread | Main route |
| --- | ---: | ---: | --- |
| rho0 | +0.65 [+0.62, +0.69] | 71% | rho0 → Y (+0.65) |
| W0 | +0.22 [+0.21, +0.24] | 8% | W0 → Y (+0.22) |
| D0 | -0.21 [-0.23, -0.19] | 8% | D0 → Y (-0.21) |
| k_heat | +0.21 [+0.19, +0.23] | 7% | k_heat → heat_peak → Y (+0.21) |
| sigma | +0.12 [+0.10, +0.14] | 2% | sigma → failures → outage → device_peak → Y (+0.15) |
| K_design | +0.10 [+0.08, +0.12] | 2% | K_design → failures → outage → device_peak → Y (+0.13) |
| theta50 | -0.07 [-0.08, -0.05] | 1% | theta50 → failures → outage → device_peak → Y (-0.08) |
| battery | -0.05 [-0.07, -0.04] | 0% | battery → device_peak → Y (-0.05) |
| q | +0.04 [+0.02, +0.06] | 0% | q → device_peak → Y (+0.04) |
| repair | -0.00 [-0.01, +0.00] | 0% | — (+0.00) |
| hosp_backup | +0.00 [-0.00, +0.01] | 0% | — (+0.00) |
| cool_slope | -0.00 [-0.01, +0.01] | 0% | — (+0.00) |

**+4 °C — minutes per ED visit by cause**

| Runs (by time to care) | Runs | Total | heat-illness visits | device-user visits | hospital closed (power) | hospital closed (water) | dark-signal congestion | rutting (K11) | Visits at capped hospitals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| below p50 | 1000 | 1.0 | 0.93 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0% |
| p50–75 | 500 | 1.9 | 1.79 | 0.12 | 0.00 | 0.00 | 0.01 | 0.00 | 0% |
| p75–90 | 300 | 3.1 | 2.67 | 0.39 | 0.00 | 0.00 | 0.01 | 0.00 | 0% |
| p90–95 | 100 | 4.5 | 3.39 | 1.09 | 0.01 | 0.00 | 0.04 | 0.00 | 0% |
| p95–99 | 80 | 7.6 | 3.40 | 4.17 | 0.00 | 0.00 | 0.04 | 0.00 | 0% |
| p99 and above | 20 | 21.6 | 2.81 | 18.41 | 0.36 | 0.00 | 0.06 | 0.00 | 1% |

**+4 °C — upstream chain (medians)**

| Variable | Middle 50% of runs | Worst 5% | Worst 1% |
| --- | ---: | ---: | ---: |
| thermal failures | 0 | 11.5 | 50 |
| person-hours without power | 0 | 1.814e+05 | 4.707e+05 |
| hospital hours closed (summer) | 0 | 0 | 0 |
| peak-day heat-illness visits | 4.3 | 4.891 | 4.955 |
| peak-day device-user visits | 0 | 7.97 | 14.91 |
| peak-day open share of hospitals | 1 | 1 | 1 |
| hospitals at the queue cap | 0 | 0 | 0 |
| share of visits at hospitals at the cap | 0 | 0 | 0 |
| K_design | 0.832 | 0.8687 | 0.8958 |
| theta_50 (°C) | 140.5 | 138.2 | 137.5 |
| sigma (K) | 8.181 | 9.694 | 10.02 |
| repair (h) | 1.588 | 1.587 | 1.615 |
| q (visit probability) | 0.0651 | 0.0794 | 0.0941 |
| battery (h) | 3.053 | 2.448 | 2.003 |
| rho0 | 0.7378 | 0.7753 | 0.7646 |
| D0 | 1,013 | 999.8 | 1,022 |
| W0 (min) | 31.35 | 32.65 | 33.31 |

**+4 °C — path analysis** (outcome log(1 + time to care per ED visit, min); R² of the outcome equation 0.925; 2,000 runs). Standardised total effects with 95% bootstrap intervals and the main routes.

| Parameter | Total effect [95% CI] | Share of explained spread | Main route |
| --- | ---: | ---: | --- |
| rho0 | +0.59 [+0.57, +0.63] | 65% | rho0 → Y (+0.59) |
| W0 | +0.20 [+0.18, +0.21] | 7% | W0 → Y (+0.20) |
| D0 | -0.19 [-0.20, -0.17] | 7% | D0 → Y (-0.19) |
| sigma | +0.19 [+0.17, +0.20] | 6% | sigma → failures → outage → device_peak → Y (+0.23) |
| k_heat | +0.18 [+0.16, +0.20] | 6% | k_heat → heat_peak → Y (+0.18) |
| K_design | +0.17 [+0.15, +0.18] | 5% | K_design → failures → outage → device_peak → Y (+0.21) |
| theta50 | -0.11 [-0.13, -0.10] | 2% | theta50 → failures → outage → device_peak → Y (-0.14) |
| battery | -0.08 [-0.10, -0.06] | 1% | battery → device_peak → Y (-0.08) |
| q | +0.06 [+0.04, +0.09] | 1% | q → device_peak → Y (+0.06) |
| cool_slope | -0.00 [-0.01, +0.01] | 0% | — (+0.00) |
| hosp_backup | +0.00 [-0.00, +0.00] | 0% | — (+0.00) |
| repair | +0.00 [-0.01, +0.01] | 0% | — (+0.00) |

