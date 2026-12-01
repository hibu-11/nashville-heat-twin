# Heat, traffic crashes and added time to hospital care — Davidson County

This is an exploratory validation study for the Nashville heat-cascade twin, dated 2026-12-01. Every figure is an aggregate; no individual crash record is reproduced.

## Summary

- **Crashes:** extreme heat raises crashes a little; moderate heat does not.
  - **Extreme heat** means a daily maximum of at least 95 °F (35 °C). There were 190 such warm-season days in 2019–2026.
  - On those days, police-reported crashes are **+2.9 % [95 % CI +0.5, +5.3]** compared with warm-season days below 90 °F. That is about **+2.2 [0.5, 4.0] crashes per day** on a base of 75.5.
  - **Moderate heat** (90–94 °F) shows no effect: −0.2 % [−2.2, +1.9].
  - The extra crashes are property-damage-only (PDO) and hit-and-run crashes, mostly in the evening (19–23 h). Injury crashes do not rise.
  - Traffic volume is unchanged within ±3 %, so the crash rate per vehicle rises; there is not simply more driving.
- **Time to care:** the effect is negligible.
  - The extra crashes were turned into incident delay on the twin's road network. On an observed extreme day they add **about 0.00007 min [0.00001, 0.0002]** to each trip to the nearest hospital (about 0.004 s).
  - At +2 °C the figure is **0.00009–0.00013 min**, and at +4 °C **0.00011–0.00019 min**.
  - A deliberately generous top-down bound gives **at most 0.023 min now and at most 0.05 min (3 s) at +4 °C**. It uses Nashville's Travel Time Index and FHWA's share of congestion caused by incidents.
  - Heat crashes add no measurable emergency-department demand, so waiting time does not change.
- **Recommendation:** do not add this pathway as a simulated link. Record it as a deferred pathway with a negligible, bounded effect. Even the upper bound is under 2 % of the twin's +4 °C median added time to care (about 3 min). Section 5 says where it would attach if wanted.

## 1. Literature

Every DOI below was checked on Crossref; title, first author and year match. Effect sizes are quoted from abstracts or full texts.

| Study | Setting and design | Main heat result |
|---|---|---|
| Basagaña et al. 2015 | Catalonia 2000–2011, warm-season Poisson time series | Crashes with victims +2.9 % [0.7, 5.1] on heat-wave days. Crashes from driver-performance factors +7.7 % [1.2, 14.6], and +1.1 % [0.1, 2.1] per °C of maximum temperature. Roughly linear, same day. |
| Basagaña & de la Peña-Ramirez 2023 | Spain 1993–2013, distributed-lag model over 0–7 days, 1.9 M crashes | Almost linear. RR 1.15 [1.11, 1.20], 99th vs 1st percentile. Small extra heat-wave effect (1.020). |
| Wu, Zaitchik & Gohlke 2018 | Continental US, fatal crashes (FARS) May–Sep, case-crossover | Fatal crashes +3.4 % [0.9, 5.9] on heat-wave days. Larger on rural roads and dry, sunny days. |
| Hou et al. 2022 | New York and Chicago, threshold distributed-lag model | New York: +1.58 % [0.36, 2.79] per °C above a daily mean of 26.1 °C, over lags 0–2. Chicago: no heat effect. |
| Leard & Roth 2019 (working paper 2015) | 20 US states, 46.5 M crashes, travel exposure from the national travel survey | Warm days bring fewer non-fatal crashes but more fatal ones. About half of the fatality effect comes from more exposure (pedestrians, cyclists, motorcyclists). |
| Li et al. 2023 | Adelaide, quasi-Poisson distributed-lag model | J-shaped and driven by minimum temperature: RR 1.198 [1.049, 1.369] at the 99th percentile, lags 0–5. Maximum temperature not significant. No traffic-volume control. |
| Zhan et al. 2020 | Shenzhen, hourly case-crossover | J-shaped. +0.87 % [0.52, 1.22] per °C above 17 °C. Larger attributable share in peak hours. |
| Zhu et al. 2024 | China, case-crossover | Road traffic injuries +3.61 % during heat waves (no CI in the abstract). |
| Liang et al. 2022 | Meta-analysis | Pooled RR for accidents at high temperature 1.025 [1.014, 1.035]. The abstract does not define the unit. |
| Tavassoli Hojati et al. 2013 | Freeway incident duration, hazard models | Duration depends on severity, incident type and towing. Weather has no significant effect on duration. |

**Synthesis:**
- Typical effects are +1 to +1.6 % per °C above a threshold, and +3 to +4 % on heat-wave days.
- Effects appear on the same day or within lags 0–2.
- The excess is mostly in driver-performance crashes and among vulnerable road users.
- Almost no study controls for traffic volume.

**Agency sources used for parameters** (each document was checked at the URL given in References):
- **FHWA-HOP-13-042 (ATDM Guide), Appendix B, Table 39**, adapted from SHRP2-L08. Mean crash incident durations: 44.5 min for PDO crashes, 47.6 min for injury crashes, 190.2 min for fatal crashes.
- **HCM2010 Exhibit 36-25.** Quartiles of incident duration with one lane blocked: 20, 34 and 48 min.
- **HCM2010 Exhibit 10-17**, as reproduced in FHWA-HOP-13-042 Appendix C, Table 40. Capacity left on a road with 2 lanes per direction: 0.81 with a crash on the shoulder, 0.35 with one lane blocked, 0 with two lanes blocked. With 3 lanes per direction: 0.83, 0.49 and 0.17.
- **FHWA (2005), Traffic Congestion and Reliability.** Traffic incidents cause 25 % of congestion.
- **TTI, 2019 Urban Mobility Report, Table 1.** Nashville-Davidson Travel Time Index 1.22 (2017 data). The Travel Time Index is peak-period travel time divided by free-flow travel time.

## 2. Local crash analysis (tier T2: reproducible analysis of T1 data)

### Data

- **Crashes (T1).** Metro Nashville Open Data, "Traffic Accidents" (police-reported, MNPD), ArcGIS item 1df26ca05f3f407e95ab5a4fc013eab7.
  - 225,200 records from 2019-01-01 to 2026-11-28, downloaded 2026-12-01. That is 78 crashes per day on average.
  - 31 % involve an injury or death; 874 are fatal crashes.
  - 8 % of records are time-stamped exactly 00:00. They are left out of the time-of-day analyses.
- **Weather (T1).**
  - Daily BNA maximum and minimum temperature, precipitation and snow (GHCN-Daily, NCEI).
  - Hourly BNA observations (ASOS): weather codes for freezing precipitation, snow and fog, and dew point.
- **Traffic volume (T1).** Hourly counts from 6 FHWA TMAS stations in Davidson County, June–August 2023.

### Model

- Daily crash counts were fitted with a quasi-Poisson regression with Newey-West standard errors (lag 7). Negative-binomial fits agree; dispersion is 2.3.
- Controls:
  - day of week;
  - year × month fixed effects, covering season, trend and the 2020 drop;
  - holidays;
  - precipitation bins and rain the day before;
  - snow, and hours of ice and fog.

### Results

| Heat measure (May–Sep; reference: days below 90 °F) | Days | Crash change, % [95 % CI] |
|---|---|---|
| Moderate heat, 90–94 °F | 380 | −0.2 [−2.2, +1.9] |
| **Extreme heat, ≥ 95 °F** | 190 | **+2.9 [+0.5, +5.3]** |
| Hottest 5 % of summer days (≥ 98 °F) | 65 | +2.9 [−0.5, +6.4] |
| Hottest 1 % (≥ 100 °F) | 17 | +0.2 [−5.6, +6.4] |
| Heat wave (2+ consecutive days ≥ 98 °F) | 48 | +1.8 [−2.1, +5.8] |
| Slope above 90 °F, per °C | — | +0.4 [−0.2, +1.0] |
| Whole year: ≥ 95 °F vs 70–79 °F | 194 | +1.8 [−1.3, +5.1] |

**Shape of the relationship:**
- Over the whole year, every temperature band from below 40 °F to 94 °F is within ±2 % of the 70–79 °F reference.
- There is a step up at 95 °F and above.
- There is no clear further rise beyond that. The hottest 1 % rests on only 17 days and is imprecise.

**Crash types on extreme days:**

| Crash type | Change, % [95 % CI] | Comment |
|---|---|---|
| Property damage only | +4.3 [+1.3, +7.4] | |
| Hit-and-run | +4.4 [+0.3, +8.6] | |
| Injury | +0.0 [−3.8, +3.9] | Consistent with Leard & Roth |
| Fatal | +6 [−21, +43] | Too few crashes to say |
| Single-vehicle | +1.2 | Not significant |
| Rear-end | +1.5 | Not significant |
| Angle | +2.0 | Not significant |

**Time of day on extreme days:**

| Window | Hours | Change, % [95 % CI] |
|---|---|---|
| Evening | 19–23 h | **+11.5 [+5.0, +18.4]** |
| Afternoon peak | 15–18 h | +3.2 [−1.7, +8.4] |
| Midday | | +2.1 |
| Morning peak | | −3.2 |
| Night | 01–05 h | −1.4 |

The excess falls after the hottest part of the day, when leisure and outdoor travel are high.

**Lags:**
- Same day: +3.3 % [+0.7, +5.9]. Next day: +0.5 %. Two days later: −2.3 % [−4.8, +0.3].
- Summed over days 0–2: +1.4 % [−1.5, +4.3]. Some of the same-day excess may be crashes moved forward from the following days.
- Hot nights (minimum temperature ≥ 75 °F) have no separate effect.

**Robustness of the extreme-day estimate:**

| Check | Change, % [95 % CI] |
|---|---|
| Without 2020 | +3.2 [+0.9, +5.7] |
| Negative-binomial model | +2.9 [+0.2, +5.6] |
| Adjusted for dew point | +4.5 [+1.7, +7.3] |
| Weekdays only | +2.8 [−0.1, +5.9] |

**Traffic volume (T1/T2):**
- The volume model used station-lane units, weekday, holiday and rain controls, with standard errors clustered by day. It covers 19 lane-direction units.
- Daily volume changed −0.8 % [−3.0, +1.5] on days ≥ 95 °F (12 days) and −1.2 % [−3.2, +0.8] on 90–94 °F days.
- Volume does not rise, so the extra crashes are a rise in the **crash rate per vehicle (about +3–4 %)**, not more driving.
- Limits: one summer only, mostly freeway and arterial stations. Local streets and evening leisure trips are not counted.

**Reading:** the extreme-day effect is modest and matches the international heat-wave estimates (+3–4 %). It holds up in the robustness checks, but it is borderline (p = 0.018). The heat-wave and hottest-1 % measures are not significant, and several heat definitions were tried. Treat it as "probably real, about 3 %, at most about 5 %".

## 3. From crashes to added travel time to hospitals

### 3.1 Bottom-up network model (output tier T3, with some T4 inputs)

**Method:**
1. **Twin network and population.** The model uses the twin's own network, population grid and hospitals, built with `pipeline.access.prepare`:
   - 69,707 road segments with traffic volumes from the 2024 national highway inventory (HPMS);
   - BPR (volume-delay) travel times, as used in the twin's transport-to-hospital-access link (K8);
   - 250 m population cells, 695,003 people;
   - 12 hospitals.

   The population-weighted time to the nearest hospital is 7.7 min (7.72 min free flow, 7.81 min at 17:00).
2. **Crash sample.** 3,000 crashes from May–Sep were sampled.
   - They come from the 82 % of records that lie within 30 m of a network road segment.
   - By road class they are 48 % arterial, 38 % local and 14 % freeway.
   - Records farther than 30 m from a road are treated as off-road or parking-lot crashes with no network effect.
3. **Detour cost.** For each sampled crash, the shortest-path search is rerun at the crash hour with that road segment removed. This gives each population cell's detour cost s_c. If a delay δ is added to that segment, the cell's time to the nearest hospital rises by exactly min(δ, s_c).
4. **Incident delay δ.**
   - Capacity on the blocked direction is cut by the HCM factor for the number of lanes blocked.
   - If demand exceeds the reduced capacity, delay follows a deterministic queue over the blocking period plus recovery (recovery capped at 1 h).
   - Otherwise the delay is the BPR increase.
   - Durations by severity follow Table 39, with a lognormal spread (σ = 0.65, from the HCM quartiles).
   - A trip uses the blocked direction with probability 0.5.
5. **Expected added minutes per emergency-department (ED) trip.** For a day with N crashes:
   E = N · mean over crashes i of [ a(h_i) · W_i · Σ_c share_c · 0.5 · min(δ_i, s_ic) ]
   - a(h) is the hourly share of ED trips. It is the TMAS weekday traffic profile or a flat profile, with equal weight.
   - W_i is the length of time the incident affects traffic, in hours.
   - The heat effect is E for the extra crashes: N0 · (RR − 1), with N0 = 75.5.
6. **Uncertainty.** 2,000 Monte Carlo draws over:
   - the crash rate ratio, drawn from its CI;
   - a duration scale factor of 0.5–1.2, because urban crashes clear faster than freeway incidents;
   - the share of crashes that block at least one lane (0.25–0.60), and of those, the share blocking two lanes (0.05–0.20);
   - ±20 % on the HCM factors;
   - the ED arrival profile;
   - the warming slope above 90 °F: either the local estimate (0.4 %/°C, CI from the model) or the literature range of 0.9–1.6 %/°C (Zhan 2020; Hou 2022).

**Results — added minutes per ED trip to the nearest hospital, population-weighted:**

| Scenario | Extra crashes per day | Added min per trip, mean [95 % interval] |
|---|---|---|
| Moderate heat (90–94 °F), now | −0.2 [−1.7, +1.4] | −0.000005 [−0.00007, +0.00005] |
| **Extreme heat (≥ 95 °F), now** (mean maximum 96.9 °F) | **2.2 [0.5, 4.0]** | **0.00007 [0.00001, 0.00018]** |
| Extreme, +2 °C, local slope (T2) | 2.9 [1.0, 4.9] | 0.00009 [0.00002, 0.00023] |
| Extreme, +2 °C, literature slope (T3) | 4.2 [2.3, 6.1] | 0.00013 [0.00004, 0.00030] |
| Extreme, +4 °C, local slope | 3.6 [1.1, 6.1] | 0.00011 [0.00002, 0.00028] |
| Extreme, +4 °C, literature slope | 6.2 [4.0, 8.4] | 0.00019 [0.00006, 0.00044] |

**Why the numbers are so small:**
- On average only 0.6 % of the population's hospital routes cross the road segment where a given crash happens (99th percentile 6.6 %). 27 % of crash segments are on no route to a hospital at all.
- On an extreme day, the chance that an ED trip meets one of the extra heat crashes while it is still blocking traffic is about 2 × 10⁻⁴.
- When a trip does meet one, the delay is short. For lane-blocking crashes on the route, the median is 0.18 min and the 90th percentile 1.9 min. In the twin's BPR model, demand rarely exceeds the reduced capacity, and rerouting caps the cost.
- For comparison, all crashes on an extreme day together add 0.0024 min [0.0009, 0.0051] per trip in this model.

**Sensitivity:**
- Using the TMAS traffic profile instead of a flat profile for ED arrivals raises the result by a factor of 1.39.
- The result is correlated with the duration scale (r = 0.56) and with the share of lane-blocking crashes (r = 0.55).
- Weighting the extra crashes by the time-of-day ratios (mostly evening) gives 0.000055 min, close to the main estimate.

### 3.2 Upper bounds (BPR understates queueing)

- **Full closure.** Assume every crash closes its segment in both directions for 1.2 × the Table 39 mean duration. Trips either wait half the closure or detour, whichever is shorter.
  - Per daily crash: 0.00018 min.
  - Extreme day now, at the upper 95 % limit of the rate ratio: **0.0007 min**.
  - +4 °C with the literature slope: 0.0017 min.
- **Top-down.** Multiply the Travel Time Index excess (0.22, T2) by the free-flow trip time (7.7 min) and by the incident share of congestion (25 %, national, T3). This gives **0.42 min per trip from all incidents**, which overstates the delay for three reasons: it treats every incident as a crash, assumes peak conditions all day, and applies the delay to the whole trip. Scaled to the heat excess:

| Scenario | Added min per trip |
|---|---|
| Extreme day now | 0.012 (0.023 at the upper limit of the rate ratio) |
| +2 °C | at most 0.037 |
| +4 °C | at most 0.052 |

### 3.3 Waiting time and how often extreme days occur

- **Waiting time:** no change.
  - Injury crashes do not increase on hot days: RR 1.00 [0.96, 1.04], against 24.7 injury crashes per day.
  - Extra ED visits from heat crashes are therefore about zero (95 % CI roughly −0.9 to +1.0 injury crashes per day).
  - Queueing at emergency departments does not change.
- **Frequency:** shifting BNA maximum temperatures for 2019–2026 up uniformly, days ≥ 95 °F per warm season go from 24 now to 52 at +2 °C and 88 at +4 °C. On each such day the added time per trip stays below 0.05 min under every bound.

## 4. Data tiers

| Input | Tier |
|---|---|
| MNPD crash records | T1 |
| BNA GHCN-Daily and ASOS weather | T1 |
| TMAS 2023 traffic volumes | T1 |
| Crash–heat and volume models | T2 |
| Twin network and BPR travel times (a lower bound on congestion) | T2 |
| Nashville Travel Time Index (Urban Mobility Report) | T2 |
| Literature warming slope | T3 |
| Freeway incident durations and HCM capacity factors, transferred to urban streets | T3 |
| National share of congestion caused by incidents | T3 |
| Share of crashes blocking lanes; urban duration scale; ED arrival profile; 0.5 direction factor | T4 |

The added minutes per trip inherit **T3, with T4 components**. The conclusion that the effect is negligible holds across all T4 ranges and both upper bounds.

## 5. Should this pathway be added to the twin?

**No, not as a simulated link.**
- At +4 °C it adds at most 0.05 min per ED visit under the generous top-down bound; the central estimate is about 10⁻⁴ min.
- The twin's +4 °C median added time to care is about 3 min, and signal-outage congestion (K8) is already a small part of that.

**What to do instead:**
- Register it as a deferred pathway (a "D" item in `twin/core.yaml`), citing this study and the bound.
- Keep the crash rate ratio as evidence: RR 1.029 [1.005, 1.053] for days ≥ 95 °F (T2).

**If it is added later:**
- **Where it attaches:** at K8 (transport → road-segment travel time → hospital access), as random incident capacity cuts on road segments that feed the congestion term in `pipeline/care.py`.
- **Parameters needed:**
  - baseline crash rate per segment and hour (MNPD, T1/T2);
  - the heat rate ratio for days ≥ 95 °F, 1.029 [1.005, 1.053], plus a slope above the threshold: 0.4 %/°C [−0.2, 1.0] local, or 0.9–1.6 %/°C from the literature;
  - durations by severity (Table 39);
  - share of crashes blocking lanes (T4; ask NDOT or TDOT incident management for local clearance times);
  - HCM capacity-remaining factors.

The **baseline** incident delay (at most about 0.4 min per trip, from all incidents) is much larger than the heat increase. It matters more as a correction to the BPR lower bound than as a heat pathway.

## 6. Caveats

- **Crash data coverage.** MNPD records are police-reported. Some interstate crashes handled by the Tennessee Highway Patrol may be missing, although 14 % of the snapped sample is on freeways.
- **No clearance times.** The crash data have no clearance or lane-closure times, so durations are SHRP2 freeway defaults applied to all roads.
- **Traffic volume.** Volume comes from one summer (2023, 12 extreme days) and 6 mostly major-road stations.
- **Multiple definitions.** Several heat definitions were tested; only "≥ 95 °F" and the evening window are clearly significant. The shape above 98 °F is uncertain.
- **Warming extrapolation.** Warming scenarios go beyond the hottest observed day (102 °F) and rely on a local slope whose CI includes zero.
- **Network model limits.**
  - BPR plus a deterministic queue ignores queues spilling back into upstream roads, rubbernecking, delay in the opposite direction and secondary crashes.
  - Ambulances (lights and siren) are treated like private trips.
  - ED arrival timing is assumed.
  - The upper bounds are meant to cover these gaps.
- **Single weather station.** BNA is one station. Downtown is hotter, so the effect may be underestimated where crashes cluster.

## 7. Files and how to reproduce

All files are under `validation/heat_crashes/`:

| File | Purpose |
|---|---|
| `fetch_crashes.py` | Downloads MNPD crash records (officer names not requested) |
| `glm.py` | Quasi-Poisson with Newey-West standard errors, and negative-binomial (NB2) |
| `analyze_crashes.py` | Crash–heat models → `results_crash_model.json` |
| `delay_model.py` | Network incident delay → `results_delay.json` |
| `build_results.py` | Headline numbers and tiers → `results.json` |
| `data/` | Raw downloads, not for publication (gitignored): `crashes_raw.parquet`, `crashes_manifest.json`, `ghcnd_bna_daily.csv`, `asos_bna_hourly_2026.csv`, `umr/umr2019.pdf`, `delay_log.txt` |

Run order (about 3 minutes in total):

```
.venv/bin/python validation/heat_crashes/fetch_crashes.py
.venv/bin/python validation/heat_crashes/analyze_crashes.py
.venv/bin/python validation/heat_crashes/delay_model.py
.venv/bin/python validation/heat_crashes/build_results.py
```

The daily weather (GHCN-D), 2026 hourly weather (ASOS) and Urban Mobility Report files were downloaded with curl; their URLs are listed in `results.json`.

## References

Each DOI was checked on Crossref (title, first author and year match).

1. Basagaña X, Escalera-Antezana JP, Dadvand P, et al. High ambient temperatures and risk of motor vehicle crashes in Catalonia, Spain (2000–2011): a time-series analysis. *Environ Health Perspect* 2015;123(12):1309–1316. doi:10.1289/ehp.1409223
2. Basagaña X, de la Peña-Ramirez C. Ambient temperature and risk of motor vehicle crashes: a countrywide analysis in Spain. *Environ Res* 2023;216:114599. doi:10.1016/j.envres.2022.114599
3. Wu CYH, Zaitchik BF, Gohlke JM. Heat waves and fatal traffic crashes in the continental United States. *Accid Anal Prev* 2018;119:195–201. doi:10.1016/j.aap.2018.07.025
4. Hou K, et al. Ambient temperatures associated with increased risk of motor vehicle crashes in New York and Chicago. *Sci Total Environ* 2022;830:154731. doi:10.1016/j.scitotenv.2022.154731
5. Leard B, Roth K. Voluntary exposure benefits and the costs of climate change. *J Assoc Environ Resour Econ* 2019;6(1):151–185. doi:10.1086/700268. Working paper: Weather, traffic accidents, and climate change, RFF DP 15-19, doi:10.2139/ssrn.2622713
6. Li Y, Varghese BM, Liu J, Bi P, Tong M. Association between high ambient temperatures and road crashes in an Australian city with temperate climate: a time-series study, 2012–2021. *Int J Environ Res Public Health* 2023;20(11):6000. doi:10.3390/ijerph20116000
7. Zhan ZY, et al. Effects of hourly precipitation and temperature on road traffic casualties in Shenzhen, China (2010–2016). *Sci Total Environ* 2020;720:137482. doi:10.1016/j.scitotenv.2020.137482
8. Zhu Q, et al. Heatwaves increase road traffic injury morbidity risk and burden in China and its provinces. *Environ Int* 2024;188:108760. doi:10.1016/j.envint.2024.108760
9. Liang M, et al. The relationship between ambient temperatures and road traffic injuries: a systematic review and meta-analysis. *Environ Sci Pollut Res* 2022;29(33):50647–50660. doi:10.1007/s11356-022-19437-y
10. Tavassoli Hojati A, Ferreira L, Washington S, Charles P. Hazard based models for freeway traffic incident duration. *Accid Anal Prev* 2013;52:171–181. doi:10.1016/j.aap.2012.12.037
11. FHWA. *Analysis, Modeling, and Simulation for Traffic Incident Management / ATDM Guide*, FHWA-HOP-13-042, Appendix B, Table 39 (incident durations, adapted from SHRP2-L08) and Appendix C, Table 40 (HCM2010 Exhibit 10-17, capacity remaining). https://ops.fhwa.dot.gov/publications/fhwahop13042/appb.htm and /appc.htm
12. Transportation Research Board. *Highway Capacity Manual 2010*, Chapter 36, Exhibit 36-25 (default incident durations). https://hcmvolume4.org/wp-content/uploads/2024/10/HCM2010-Chapter-36-Travel-Time-Reliability.pdf
13. Cambridge Systematics, Texas Transportation Institute. *Traffic Congestion and Reliability: Trends and Advanced Strategies for Congestion Mitigation.* FHWA, 2005, Figure ES.2. https://ops.fhwa.dot.gov/congestion_report/congestion_report_05.pdf
14. Schrank D, Eisele B, Lomax T. *2019 Urban Mobility Report*, Table 1 (Nashville-Davidson TN, Travel Time Index 1.22, 2017). Texas A&M Transportation Institute. https://static.tti.tamu.edu/tti.tamu.edu/documents/umr/archive/mobility-report-2019.pdf

**Data sources:**
- Metro Nashville Open Data, Traffic Accidents (MNPD), ArcGIS item 1df26ca05f3f407e95ab5a4fc013eab7.
- NOAA NCEI GHCN-Daily, station USW00013897.
- Iowa Environmental Mesonet, ASOS BNA.
- FHWA TMAS (local copy in `raw/traffic`).
