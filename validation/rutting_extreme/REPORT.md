# Pavement heat damage and travel time to hospitals under extreme heat (Davidson County)

Independent check of twin link K11 (C-T8, C-T11, C-T12). Run date: 2026-11-30. All scripts and outputs are in this directory. No existing repository file was changed.

## 1. Answer

**On the hottest observed days and at +4 °C, heat damage to pavement does not measurably change travel time to hospital emergency departments in Davidson County.** For every mechanism we could quantify, the population-weighted added time per trip to the nearest hospital stays below 0.02 min (about 1 s), even at the 95th percentile. On a major corridor it stays below 0.1 min (6 s).

Only one mechanism can cause a noticeable delay for individual trips: a concrete pavement **blow-up** with a lane closure. It is a rare local incident, not a county-wide effect. We found no recorded case in Davidson County, so we can only bound it.

| Condition (added min per trip; median [p5–p95]) | Rut accumulation during the heat episode | Concrete blow-up (expected value) | Long-run rutting from warming | Total |
|---|---|---|---|---|
| Hottest day 2023 (Tmax 36.7 °C) | 2.3e-6 [5e-7–1e-5] | ~1e-6 [1e-7–3e-6] | 0 (observed climate) | **< 2e-5** |
| Hottest day 2024 (38.9 °C) | 2.2e-6 [5e-7–9e-6] | ~1e-6 | 0 | **< 2e-5** |
| Hottest 7 days 2023 / 2024 / 2025 | 1.3e-5 / 1.0e-5 / 0.8e-5 (p95 ≤ 6e-5) | – | 0 | **< 1e-4** |
| +2 °C | (included in the long-run column) | 1.3e-6 [1e-7–4e-6] | E: 0.0004 [0.00003–0.0015]; P: 0.0013 [0.0003–0.005] | **≈ 0.001 (p95 0.005)** |
| +4 °C | extra on the hottest day: 5e-6 [1e-6–2.5e-5] | 1.5e-6 [1e-7–5e-6] | E: 0.0007 [0.00006–0.003]; P: 0.0030 [0.0008–0.012] | **≈ 0.003 (p95 0.012) = 0.2 s (0.7 s)** |
| *Stress case: +4 °C with an extreme speed–roughness slope* | | | P: 0.095 [0.024–0.37] | *≤ 0.4 min* |

Notes on the table:
- **Long-run columns:** E = local empirical rut–temperature slope; P = process model (§3.1).
- **Baseline:** population-weighted time to the nearest hospital at 17:00 is 7.81 min, so +4 °C adds about 0.04%.
- **Stress case:** this uses the instrumental-variable speed–roughness estimate of Bock et al. (2021). It is not peer reviewed and is about 30× all other estimates. We show it only as an outer bound.
- **Previous twin:** its K11 gives 0.0008 min at +2 °C and 0.0016 min at +4 °C (reproduced: rut_unit 0.01037 × k·ΔT·b·c). That falls inside our range.

**Major corridors** (network trip between the county end points of each HPMS route, 17:00 congestion; baseline 12–46 min). The +4 °C long-run rutting effect is:

| Corridor | Baseline min | +4 °C median | p95 |
|---|---|---|---|
| I-40 | 41.8 | 0.012 | 0.046 |
| I-65 | 36.0 | 0.012 | 0.043 |
| I-24 | 27.3 | 0.004 | 0.016 |
| I-440 | 12.3 | 0.008 | 0.030 |
| SR-155 Briley Pkwy | 21.5 | 0.012 | 0.046 |
| SR-1 (US-70) | 45.6 | 0.021 | 0.080 (largest) |
| SR-11 (US-41) | 41.1 | 0.015 | 0.054 |
| SR-254 | 26.6 | 0.016 | 0.058 |

All 13 corridors are in `results.json` (`long_run_warming`). At +2 °C the values are roughly 45% of the +4 °C values. During an observed hottest week, short-term rut accumulation adds at most about 5e-4 min to the worst corridor (p95).

## 2. Mechanisms and decisions

| Mechanism | Evidence | Decision |
|---|---|---|
| Long-run: warming → deeper ruts → rougher ride → lower free-flow speed | Local HPMS data (T1/T2); MEPDG model form (T3); speed–roughness literature (T3) | **Quantified** (§3.1). Negligible. |
| Short-term: asphalt softening and fast rut growth under trucks on the hottest days | MEPDG temperature dependence driven by hourly BNA temperatures (T3/T4) | **Quantified** (§3.2). The hottest day adds about 2e-5 in of rut. Negligible. |
| Bleeding / flushing | No speed or travel-time evidence was found. The effect is lower skid resistance, which is a safety issue. | **Described only.** No travel-time effect assigned. |
| Concrete (JPCP) blow-ups / buckling | Exposure from HPMS (T1). Timing from a Wisconsin DOT study (T3). Davidson rate unknown (T4). | **Bounded** (§3.3). Expected value is negligible. Conditional local delays can be large. |
| Emergency repairs / lane closures | hubNashville 311, summer 2023 (T1): pavement requests do not rise with heat | **Tested.** No signal (§3.4). |
| Heat speed restrictions | Tennessee has none. Germany posts preventive 120 km/h limits on old concrete autobahns (ADAC 2025; Autobahn GmbH June 2026). | **Not binding.** 120 km/h is about 75 mph, which is above Davidson's posted interstate limits of 55–70 mph. |

## 3. Methods and results

### 3.1 Long-run rutting (scripts `hpms_analysis.py`, `rut_rate.py`, `network_delay.py`, `combine.py`)

The added time follows the twin's chain: **added min = U · c · b · x**.

**U: network unit response (T2).** U is the population-weighted change in minutes to the nearest hospital at 17:00 when every rutted asphalt edge slows by 1 mph per inch of rut. It is computed on the twin's own network (`pipeline.access.prepare`) and is linear (dv = 1 and dv = 10 agree within 3%).
- Measured HPMS ruts only (the twin's choice) cover 6.2% of network length and give U = 0.0103. This reproduces the twin's 0.01037.
- Measured ruts plus imputed ruts give U = 0.0238. HPMS measures rutting only on functional classes 1–3. Here the remaining asphalt roads get the class median (0.07 in on freeways, 0.10 in elsewhere; T4).
- The Monte Carlo samples U uniformly between the two values.

**b: rut → IRI.** Our re-fit of the local cross-section gives:
- 391 in/mi per inch raw;
- 335 ± 23 with cracking and functional class as controls;
- 334 within route.

The AASHTO MEPDG IRI equation gives only **40 in/mi per inch** for an asphalt rut, with cracking modelled separately (Manual of Practice interim edition, Eq. 15a; T3). The cross-sectional slope is confounded: older pavements have both deeper ruts and higher roughness. We therefore use log-uniform 40–391 for b.

**c: speed–roughness.** We use Wang et al. (2014): 0.3–0.4 mph per 63 in/mi on California freeways, i.e. 0.0048–0.0063 mph per in/mi (T3).
- The twin's high end of 0.0083 cites a thesis that is not in its references. We did not use it.
- Chandra (2004) reports larger slopes, but on very rough Indian two-lane roads (IRI 2–7 m/km). That setting does not transfer to Davidson.
- Bock et al. (2021) is used only for the stress case.

**x: fractional rut deepening.** We used two independent estimates.

- **E, empirical (T2).** This is our own re-estimate of the rut–LST cross-section, on asphalt sections only (n = 4,246).
  - The pooled slope is 1.70%/°C, close to the twin's 1.76%.
  - The 2 km spatial block bootstrap gives SE 0.92%/°C, 95% CI −0.1 to +3.4%/°C. The twin's HC1 SE of 0.35 understates the uncertainty about 2.6× because it ignores spatial autocorrelation.
  - Within routes the slope is 2.0%/°C (CI −0.4 to 4.2).
  - **Within 2 km neighbourhoods it is 0.06%/°C (CI −2.7 to 2.9).**
  - So the local association is not distinguishable from zero once broad urban gradients are removed. A spatial contrast in daytime satellite LST is also not the same thing as warming the whole climate.
- **P, process (T3/T4).** We drove the asphalt permanent-deformation temperature term of the AASHTO MEPDG with hourly pavement temperatures, 2014–2025. The model is described in the `rut_rate.py` docstring.
  - The rate is proportional to T_F^1.5606 × 10^(β·T_F), weighted by the TMAS hourly traffic profile. β is the modulus–temperature slope: 0.015–0.030 per °F (T4).
  - Pavement temperature = air + A·solar·cloud. The amplitude A was anchored on local data. The July 2023 hourly road LST is 15.7 °C above BNA air during daytime (152 non-duplicate frames). Its within-hour slope on air is 1.0 (95% CI 0.06–1.68), which supports the twin's one-for-one assumption, though only weakly.
  - Result: the asphalt-layer rut rate rises **+28% at +2 °C (20–36%) and +64% at +4 °C (43–84%)**, i.e. 11–21%/°C.
  - This is scaled by the asphalt share of total rut (0.5–0.9; T4) and by maintenance damping (0.3–1.0; T4). A damping of 1 means a fixed resurfacing cycle. Below 1, trigger-based resurfacing removes part of the extra depth, which then shows up as cost rather than as deeper ruts.
  - Net: rut depth +12% [5–23%] at +2 °C and +27% [12–54%] at +4 °C.
  - This is consistent with Gudipudi et al. (2017). They report total rutting +5–34% after 20 years under RCP4.5/8.5 at five US sites, with no adaptation.

**Result.** Even with P, a +4 °C climate deepens the median 0.09 in rut by about 0.025 in. That raises IRI by 1–10 in/mi and lowers free-flow speed by 0.005–0.06 mph. The added time is **0.003 min per hospital trip (p95 0.012)**.

This is a chronic, year-round effect of a warmer climate. It is not specific to heat-wave days.

### 3.2 Short-term rut accumulation on the hottest days (`rut_rate.py`)

**Hottest days 2023–2025 (BNA Tmax).**
- 2023: 36.7 °C (23–25 Aug); hottest 7-day mean 35.6 °C.
- 2024: 38.9 °C (29 Aug); hottest 7-day mean 36.6 °C.
- 2025: 37.2 °C (19 Aug); hottest 7-day mean 35.8 °C.

**Rutting rate on those days.** The hottest day accrues rut 1.4–2.0× as fast as a median July–August day. That excess equals only **0.2–0.7% of a year's asphalt rutting**. The hottest week is 0.9–4.2% (central 1.6–2.8%).

**Rut added.** Annual rut increment relative to current depth is 0.479/age (rut grows as N^0.479; pavement age 4–15 years; T4). With that:
- the hottest day adds about **2e-5 in** to a 0.10 in rut;
- the hottest week adds about 1e-4 in.

That is far below what a profiler can measure (0.01 in resolution in HPMS). The resulting added travel time is about 1e-5 min.

**At +4 °C.** Re-living the hottest day 4 °C warmer adds about 1.2% of a year's rutting. That is still 5e-6 min per trip.

**Not captured.** Local shoving and rutting at intersections and bus stops with slow, channelled truck traffic can be faster than this average model predicts. It produces localized distress and repair needs. It does not produce a measurable county-level slowdown.

### 3.3 Concrete blow-ups (`network_delay.py`, `combine.py`)

**Exposure (T1).** Davidson has 16.5 centreline miles of jointed plain concrete pavement (JPCP; 5% of HPMS surface-coded mileage; 43.5 km of network edges). It is mostly I-65 (8.2 mi), SR-155 Briley Parkway (2.9 mi) and I-440 (1.4 mi). Median AADT is 88,000.

**Per event.** We simulated one-direction lane closures starting at 15:00 at 19 JPCP freeway locations. Each used a deterministic queue on the TMAS hourly profile, and each trip's delay was capped at its detour cost. Three closure cases were run: capacity ×0.9 for 2 h, ×0.8 for 4 h, and ×0.7 for 8 h.
- About 0.8% of the population routes to its nearest hospital through any one site.
- **Population-weighted:** 0.00007–0.0002 min per ED trip averaged over the day (worst site 0.0014).
- **Corridor trips:** 0.014–0.041 min averaged over the day.
- **Drivers who do not divert:** at the worst sites they could queue 2–7 h. The median is 0–29 min.
- **Worst-affected cells:** day-average delays of 4–47 min. The upper values include network artefacts: removing an edge cuts off some nodes in the undirected graph.

**Probability.** Our searches found no Davidson or Tennessee blow-up report for 2012–2025. In Wisconsin, 2013–2020, 95% of blow-ups fell in May–July, 82% between 14:00 and 19:30, and 83% at estimated surface temperatures ≥ 90 °F (Rao et al. 2022; T3).
- Blow-ups are therefore an early-summer, afternoon phenomenon. They are not specific to the late-August extremes that define Nashville's hottest days.
- With a T4 rate bound of 0–1 per year, the chance of a blow-up on any given hottest day is about 1% (p95 2%). At +4 °C it is about 1.3% (p95 3.3%).
- **Expected value: about 1e-6 min per trip.**

### 3.4 Emergency repairs: hubNashville 311, June–August 2023 (`hub311_pavement.py`, aggregates only)

This is a Poisson regression of daily request counts on the 3-day mean Tmax, with controls for rain and day of week and a week-block bootstrap.

| Request type | Count | Per day | Rate ratio per °C (95% CI) | Mean on hottest 10% of days (Tmax ≥ 34.4 °C) | Mean on other days |
|---|---|---|---|---|---|
| Potholes | 650 | 7.1 | 1.013 (0.97–1.05) | 6.3 | 7.2 |
| All pavement | 887 | 9.6 | 1.02 (0.98–1.06) | – | – |
| Roadwork complaints | 403 | 4.4 | 0.98 (0.93–1.03) | – | – |

There is no sign of heat-driven pavement failures or repair activity. The test covers only one summer, and 311 reflects Metro streets rather than TDOT interstates.

## 4. Verdict on the existing implementation (K11, C-T8/11/12, `care.rut_unit`)

**The conclusion is right.** Rutting adds about 0.002 min at +4 °C, and our central estimate is 0.003 min (p95 0.012). We agree that the effect is negligible. The code is correct: the population-weighted unit 0.01037 reproduces, and the response is linear.

**The parts are wrong or incomplete, and the errors partly cancel:**

1. **C-T8 (k_rut 1.76%/°C ± 0.7) is overconfident and is the wrong kind of evidence.**
   - With spatial block resampling the CI includes zero. Within neighbourhoods the slope is 0.06%/°C.
   - A process-based estimate of climate warming gives a much larger rut-rate response: 11–21%/°C for the asphalt layer, or about 3–13%/°C for rut depth after the asphalt share and maintenance damping.
   - Change: range 0–0.13 per °C, central about 0.05–0.07, documented as a process transfer (T3). Do not present it as a local cross-sectional estimate.
2. **C-T11 (395 in/mi per inch) is confounded.** The MEPDG coefficient is 40. Use 40 as the central value and keep the local fit as the upper end of the range.
3. **Coverage.** Ruts exist only on the 6.2% of network length that has HPMS measurements. Local and collector asphalt is treated as rut-free, which understates U by about 2.3×. Concrete edges should be explicitly excluded from rutting.
4. **C-T12 high end (0.0083)** cites a source that is not in `references.yaml`. Drop it or add the reference. The California freeway transfer to signalized arterials is also untested. Arterial speeds are mostly limited by signals and posted limits, so the effect there is probably smaller.
5. **Framing.** K11 is a chronic, year-round effect of a warmer climate. The twin adds it to a heat-wave day as if it were part of that day's cascade. At ΔT = 0 it is exactly zero. That happens to be right in magnitude (we get about 1e-5 min), but by construction rather than through a modelled short-term mechanism.
6. **Missing mechanism.** Concrete blow-ups, the only heat-pavement mechanism that can cause a large delay for individual trips, are absent. Their expected effect is about 1e-6 min, but per event they can mean queues of hours at a site.

**What we would change:**
- Keep K11 in the evidence and documentation, but treat it as a "verified negligible" link, as the K11 framing already half-says.
- Fix the parameter ranges as in items 1, 2 and 4, and impute ruts on unmeasured asphalt. The net effect is roughly neutral to 2× on the result, which stays far below 0.1 min.
- Record blow-ups as a deferred, rare-incident scenario, e.g. a lane-capacity shock on JPCP edges of I-65, Briley and I-440 in May–July afternoons. Do not add it to the main Monte Carlo without a local event record. Nashville's maintenance and incident logs (TDOT SmartWay / TITAN incident data) would be the data to obtain.
- Model bleeding as a safety and friction issue, not a travel-time issue.

## 5. Main uncertainties

- **Speed–roughness transfer.** This is the largest uncertainty: c spans 0.005 (Wang et al.) to 0.175 (Bock et al., IV) mph per in/mi. Even at the upper end, +4 °C gives ≤ 0.4 min.
- **Rut–IRI slope:** a factor of 10 between 40 and 391.
- **Process model inputs.** β (asphalt modulus–temperature slope), pavement age, asphalt share of total rut, and maintenance response are all T4. These dominate the ×5 spread between the empirical and process estimates.
- **Blow-up rate in Davidson:** unknown (T4). The absence of news reports is weak evidence. Per-event delays come from a point-queue model with no spill-back and are indicative only.
- **Data limits.** HPMS rutting covers only functional classes 1–3, from one year (2024). The 311 data cover one summer. The hourly LST is a modelled product, and 13 duplicate frames were dropped.
- **Network model.** The network is undirected BPR at 17:00, so lane closures are approximated.

## 6. Files

| File | Contents |
|---|---|
| `hpms_analysis.py` → `hpms_results.json` | Rut by class; rut–LST with block bootstrap and fixed effects; rut→IRI; JPCP exposure |
| `lst_vs_air.py` → `lst_vs_air.json` | Hourly road LST vs BNA air temperature (July 2023) |
| `rut_rate.py` → `rut_rate.json` | Temperature-weighted asphalt rutting rate; hottest days; +2/+4 °C |
| `network_delay.py` → `network_units.json` | Network unit responses (hospital and corridors); blow-up incidents |
| `hub311_pavement.py` → `hub311_pavement.json` | 311 pavement requests vs heat (aggregates) |
| `combine.py` → `results.json` | Monte Carlo combination, data tiers, twin reproduction |

Run order (project venv): `hpms_analysis.py`, `lst_vs_air.py` (about 3 min), `rut_rate.py`, `network_delay.py` (about 2 min), `hub311_pavement.py`, `combine.py`.

## 7. References (DOIs checked on Crossref, 2026-11-30)

- Wang, T., Harvey, J., Lea, J., Kim, C. (2014). Impact of pavement roughness on vehicle free-flow speed. *J. Transp. Eng.* 140(9). doi:10.1061/(ASCE)TE.1943-5436.0000689
- Chandra, S. (2004). Effect of road roughness on capacity of two-lane roads. *J. Transp. Eng.* 130(3), 360–364. doi:10.1061/(ASCE)0733-947X(2004)130:3(360)
- Bock, O., Cardazzi, A., Humphreys, B. (2021). Where the rubber meets the road: pavement damage reduces traffic safety and speed. NBER Working Paper 29176. doi:10.3386/w29176 (not peer reviewed)
- Gudipudi, P., Underwood, B.S., Zalghout, A. (2017). Impact of climate change on pavement structural performance in the United States. *Transp. Res. Part D* 57, 172–184. doi:10.1016/j.trd.2017.09.022
- Underwood, B.S., Guido, Z., Gudipudi, P., Feinberg, Y. (2017). Increased costs to US pavement infrastructure from future temperature rise. *Nature Climate Change* 7, 704–707. doi:10.1038/nclimate3390
- Tsapakis, I., Cheng, T., Bolbol, A. (2013). Impact of weather conditions on macroscopic urban travel times. *J. Transport Geography* 28, 204–211. doi:10.1016/j.jtrangeo.2012.11.003. Temperature effects on travel time are "nearly negligible" (London, autumn).
- AASHTO (2008). *Mechanistic-Empirical Pavement Design Guide: A Manual of Practice*, interim edition; the draft of 31 May 2007 was read. Eq. 1a, the asphalt rutting term with T^1.5606 and N^0.4791; Eq. 15a, IRI with 40.0·RD. No DOI.
- Rao, S., Abdualla, H., Lee, H., Darter, M. (2022). *Evaluation of Concrete Pavement Buckling in Wisconsin*. WisDOT WHRP 0092-20-02. No DOI; report text read.
- ADAC (2025). "Neue Tempolimits auf Autobahnen", https://www.adac.de/news/verkehr-neue-tempolimits-autobahnen/. Autobahn GmbH (June 2026). "Hitzeschäden: Autobahn GmbH hat gefährdete Abschnitte im Blick", https://www.autobahn.de/aktuelles/aktuell/hitzeschaeden-autobahn-gmbh-hat-gefaehrdete-abschnitte-im-blick (both pages read 2026-11-30).
