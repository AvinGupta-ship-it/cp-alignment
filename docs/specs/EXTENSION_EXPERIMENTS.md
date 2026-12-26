# Extension Experiments

Experiments E19–E36 of `EXTENSION_MANUAL.md` §10. Each entry states the question, inputs, variables and partitions, the decision criterion (copied from manual §4 where a hypothesis applies; thresholds are not changed after results), the script, and the required outputs. Data source identifiers (DS-xx) refer to `DATA_CONTRACTS.md`; register identifiers (LL-xx, PR-xx) to `LARGE_LOAD_REGISTER.md` and `PUBLIC_RECORD_REGISTER.md`; framework sections (EF §x) to `EXTENSION_FRAMEWORK.md`.

Common conventions. Dollars are 2024 dollars deflated with CPI-U (DS-17). Time is UTC in files and Central time in tables. Monte Carlo seeds are fixed in each script. A hypothesis is reported as supported, not supported, or undetermined (intervals straddle the threshold); model disagreement is reported, not averaged.

---

## E19 — Instruments

- **Question.** Which instruments can direct which resources at a colocation campus, with what notice and compensation?
- **Inputs.** `LARGE_LOAD_REGISTER.md` (LL-01 onward).
- **Variables.** For each instrument: trigger, notice, duration, metered quantity, counterparty, compensation, eligible resources (tenant IT, cooling, storage, backup engines, host generator), emission constraint, register citations.
- **Validation.** Schema validation (`cpflex.instruments`): unknown fields rejected, identifier equals file stem, every resource in the controlled vocabulary, every register citation in the LL namespace. Interpretation alternatives are encoded as separate files rather than options.
- **Outputs.** `specs/instruments/*.yaml`; Fig. X1 (`studies/txdc/figures/figx1_instruments.py`); EF §3.

## E20 — Census acquisition and linkage

- **Question.** Which Texas data centers appear in public records, and where?
- **Inputs.** TDLR TABS project registrations (DS-30), TCEQ point-source emissions inventory (DS-33), EPA ICIS-Air (DS-48), TCEQ federal operating permits (DS-32), CyrusOne's published Texas facilities (DS-44; PR-12, PR-13), Census geocoder and boundaries (DS-43), 2015 ozone nonattainment counties.
- **Variables.** Record classification (data center or not, by name, SIC/NAICS and project description), address normalization, geocode status, linkage by distance (400 m) and name similarity.
- **Partitions.** Source; county; ozone nonattainment area.
- **Outputs.** `results/e20/census_v0_*.csv`, `results/e20/census_v1_facilities.csv` (288 facilities in version 1), released bundle from `studies/txdc/release_census.py --bundle`.

## E21 — Coverage (H9)

- **Question.** How complete is the census?
- **Variables.** Capture histories by source; known population K (CyrusOne's published Texas facilities, place-level matching).
- **Estimands.** Recall r_s and union recall with Clopper–Pearson 95 % intervals; log-linear multiple-systems estimates N̂ (independence and all single-interaction models; AIC selection), unseen fraction with bootstrap 95 % interval.
- **Decision (H9).** Supported if r_∪ ≥ 0.95, at least two sources with r_s ≥ 0.8, and unseen fraction ≤ 0.10 with upper bound ≤ 0.20. Refuted (documented partial inventory) if r_∪ < 0.90 or the upper bound exceeds 0.30.
- **Scripts.** `studies/txdc/e21_mse.py`, `studies/txdc/e21_h9.py`.
- **Outputs.** `results/e21/recall_v1.csv`, `mse_v1.csv`, `h9_decision.csv`; Fig. X3.

## E22 — Backup capacity ratios (H10)

- **Question.** How much permitted backup capacity do existing Texas data centers hold relative to their demand?
- **Inputs.** TCEQ statements of basis and draft permits for data center Title V permits (DS-32); census (E20); published IT capacities (PR-12, PR-13).
- **Variables.** Generator count (larger of narrative and unit list), rating floor from the applicability attributes, capacity floor = count × floor, facility demand = IT capacity × PUE with PUE ∈ [1.2, 1.5].
- **Decision (H10).** Supported if the lower 95 % bootstrap bound of the share of sites with β ≥ 0.5 is ≥ 0.85, the median's lower bound ≥ 1.0, and the lower bound of the difference from ERCOT's planned-fleet share (0.49) is ≥ 0.3. Undetermined when fewer sites than a bootstrap requires have both quantities.
- **Script.** `studies/txdc/e22_backup_ratios.py`.
- **Outputs.** `results/e22/title_v_data_centers.csv`, `beta_sites_with_both_quantities.csv`, `h10_decision.csv`.

## E23 — Reported emissions and implied run hours

- **Question.** Are reported data center emissions consistent with backup engines run within the 100-hour non-emergency limit?
- **Inputs.** TCEQ point-source inventory records at census candidate sites (DS-33); Title V capacity floors (E22).
- **Variables.** Reported NOx (short tons per year, converted to metric); engine output bracket between the Tier 2 ceiling (6.23 kg/MWh) and AP-42 uncontrolled (14.6 kg/MWh) rates; full-load hours of the permitted fleet where a capacity floor is linked (within 400 m or by site name).
- **Criterion.** Plausibility only: implied full-load hours are compared with the 100-hour limit (40 CFR 63.6640(f)). No inference about any facility's operation is drawn.
- **Script.** `studies/txdc/e23_implied_runtime.py`.
- **Outputs.** `results/e23/implied_runtime.csv`.

## E24 — Flexibility envelopes (H11)

- **Question.** When the operator alone must cut grid demand, how much of the cut is combustion?
- **Inputs.** CyrusOne Texas campuses that publish IT capacity (PR-12, PR-13); ERCOT fuel-duration survey range (LL-37).
- **Variables.** Instruction share of facility demand ∈ {0.25, 0.5, 1.0}; duration d ∈ {0.25, 0.5, 1, 2, 4, 8} h; envelopes (scrambled Sobol, 1,024 draws per campus): UPS minutes 5–15 where unpublished, UPS share held 0.5–1.0, cooling COP 2.0–5.0, cooling shed limit 0.3–1.0, thermal coast 0–20 minutes of IT heat, engine capacity 1.0–1.5 × demand, fuel 12–48 h.
- **Decision (H11).** Supported if σ(d) ≥ 0.9 for d ≥ 0.5 h at every diesel-backed campus in ≥ 90 % of draws and the sustainable cooling reduction over 0.5 h is ≤ 5 % of facility demand at T_out ≥ 35 °C. Refuted by any campus with σ(1 h) < 0.7 in more than 10 % of draws.
- **Script.** `studies/txdc/e24_flex_envelopes.py`.
- **Outputs.** `results/e24/*.csv`; Fig. X4.

## E25 — Emergency events

- **Question.** When has ERCOT been short of reserves, and for how long?
- **Inputs.** SCED physical responsive capability (PRC) 2015–December 2025 (DS-08, NP6-792-ER), ERCOT EEA declarations (LL-41), February 2021 load-shed directives (DS-36).
- **Variables.** Cleaned PRC (non-positive values and isolated dips removed); episodes = runs of PRC < 3,000 MW merged within 60 minutes; implied alert level from the thresholds in force (LL-40); duration, minimum PRC, energy below 3,000 MW.
- **Validation.** Every declared PRC-era EEA must coincide with an implied episode of at least EEA1; implied and declared levels are tabulated.
- **Script.** `studies/txdc/e25_event_catalog.py`.
- **Outputs.** `results/e25/episodes.csv`, `annual_summary.csv`, `validation_declared.csv`, `uri_load_shed_hourly.csv`.

## E26 — Deployment replay

- **Question.** What would deploying the backup fleet have bought in each historical shortfall?
- **Variables.** Required reduction R_t = max(0, 3,000 MW − PRC_t) per SCED interval; fleet resampled per draw from public-record capacities (2,000 draws; Uri 500 draws), engine class (Tier 2 share U(0.7, 1.0)), availability U(0.90, 0.99), fuel 12–48 h; fleet totals 2, 5, 10, 20 and 71 GW and the census resample.
- **Partitions.** Episode; season; fleet total; Uri case separately with fuel limits against the minute load-shed directive.
- **Outputs.** `results/e26/*.csv`; Fig. X5 inputs.

## E27 — Damages (H12)

- **Question.** What does an engine MWh cost in health damages at each site, and how does that compare with VOLL and prices?
- **Inputs.** EASIUR county marginal costs (DS-38), InMAP ISRM marginal values (DS-39), EPA 2024 benefit-per-ton for ICE in Texas (DS-49), CPI (DS-17), real-time hub prices (DS-07), PRC (DS-08).
- **Variables.** Model (EASIUR Area/P150; InMAP ground/low; EPA low/central/high); season; emission scenario (Tier 2 ceiling, AP-42 uncontrolled); valuation (native, common VSL $11.3 M 2019$).
- **Decision (H12).** (a) D̄/VOLL < 0.1 for every model and site in hours where deployment avoids load shed (VOLL $35,000/MWh). (b) D̄ > λ_RT in ≥ 50 % of pre-EEA2 site-intervals. (c) Summer D̄ ≥ 1.5 × winter D̄ in ozone nonattainment areas for models resolving season. Each part decided separately; disagreement reported.
- **Scripts.** `studies/txdc/e27_site_damages.py`, `studies/txdc/e27_h12.py`.
- **Outputs.** `results/e27/*.csv`; Fig. X6.

## E28 — Near-field NO₂ (H13)

- **Question.** Can simultaneous operation of a large campus engine fleet exceed the 1-hour NO₂ standard beyond the fence line?
- **Inputs.** AERMOD 26135, AERMET and BPIP-PRIME compiled from EPA source (DS-50) and validated against EPA test cases; ISD surface (DFW 03927, SAT 12921) and IGRA upper-air (72249, 72261) observations 2015–2023 (DS-42); E25 event hours.
- **Archetype.** 68 engines of 2,250 kW (the published fleet size of a CyrusOne Houston campus, PR-13) in four rows, one 250 × 120 × 15 m hall, Tier 2 NOx at rated load, ARM2 (0.5–0.9), flat terrain, receptor rings 30–1,000 m. Configurations: primary (12 m stacks, full load, rural), 6 m stacks, half load, urban.
- **Decision (H13).** Supported if 1-hour NO₂ exceeds 188 µg/m³ at some receptor beyond the fence (75 m primary) in ≥ 50 % of event hours under AERMOD at both sites. Screening results (`e28_nearfield_screening.py`) support only a "cannot be excluded" statement.
- **Scripts.** `studies/txdc/e28_aermod_validation.py`, `e28_aermod.py`, `e28_aermod_rings.py`.
- **Outputs.** `results/e28/aermod_validation.csv`, `aermod_summary.csv`, `h13_decision_aermod.csv`, ring quantiles; Fig. X7.

## E29 — Host output at 12CP windows

- **Question.** How much of a co-located load's 12CP determinant would host output cover?
- **Inputs.** 60-day SCED disclosures for the Bosque County resources (DS-34), parent 12CP window catalog, EIA-923 monthly generation for reconciliation (DS-35).
- **Variables.** Mean telemetered output over each 30-minute window; coverage min(L, G)/L for L = 190 and 400 MW; month.
- **Outputs.** `results/e29/*.csv`; Fig. X8.

## E30 — Cost shift (H14)

- **Decision (H14).** Supported if annual f ≥ 0.8 and f in March–May and October–November is lower than in June–September by ≥ 0.1.
- **Variables.** f_m by month (EF §5); shifted determinant S = f L; cost shift R S at the 2026 postage-stamp rate and at the revenue-neutral 12CP rate; rate factor ΣD/(ΣD − S) for pipeline scenarios.
- **Script.** `studies/txdc/e29_decision.py`, `studies/txdc/e30_cost_shift.py`.
- **Outputs.** `results/e29/h14_decision.csv`, `results/e30/*.csv`.

## E31 — Deployment rules (H15)

- **Variables.** Rules: pro rata, damage-weighted (P14), cleanest technology first, at equal served MW in every interval; damages from E27 by model and season.
- **Decision (H15).** For each draw, the share of episodes in which damage-weighted deployment reduces damages by ≥ 30 % relative to pro rata; supported if the 5th percentile of that share across draws is ≥ 0.8, not supported if the 95th percentile is < 0.8, undetermined otherwise. Models decided separately.
- **Script.** `studies/txdc/e26_e31_replay.py`.
- **Outputs.** `results/e31/h15_decision.csv`, `episode_damages_census_fleet.csv`; Fig. X9.

## E32 — Self-generation value (H16)

- **Decision (H16).** Part 1 is Proposition P11 (property tests). Part 2: supported if the upper bound of the 90 % year-block bootstrap interval of T_12/T_4 is ≤ 0.5 at v = $100 and $1,000/MWh; not supported if the lower bound exceeds 0.5 at both; undetermined otherwise.
- **Inputs.** Parent out-of-sample month ledgers (E07).
- **Script.** `studies/txdc/e32_selfgen_value.py`.
- **Outputs.** `results/e32/*.csv`; Fig. X10.

## E33 — Substitutes

- **Question.** How much non-combustion storage would a diesel-backed campus need to escape the substitution trap, and what does it cost against the damages it avoids?
- **Variables.** Added battery energy h ∈ [0, 4] hours of facility demand at the E24 campuses (power equal to the instruction), instruction 50 % of facility demand, d ∈ {0.5, 1, 2, 4} h; σ(d) from the E24 envelopes; battery capital cost from a public cost projection; damages avoided per MWh from E27.
- **Criterion.** Reports the storage duration at which σ(1 h) < 0.7 in at least 90 % of draws (the H11 refutation design) and the levelized cost of that storage per MWh of avoided engine output against D̄ by model. No hypothesis.
- **Script.** `studies/txdc/e33_substitutes.py`.
- **Outputs.** `results/e33/*.csv`.

## E34 — Robustness and ablations

- **Question.** Do the H12 and H15 decisions survive the modeling choices they depend on?
- **Alternatives.** Stack height (EASIUR 150 m; InMAP low layer); EPA low and high pairings; common VSL; all engines at AP-42 uncontrolled rates; all engines Tier 2; replay target 2,500 MW instead of 3,000 MW. H13 alternatives are the AERMOD configurations of E28; H9 alternatives are the multiple-systems models of E21.
- **Criterion.** Each decision is recomputed under each alternative with the primary rule; a decision is called robust if it is unchanged under every alternative.
- **Script.** `studies/txdc/e34_ablations.py`.
- **Outputs.** `results/e34/ablations.csv`.

## E35 — Analytical limits and negative controls

- **Question.** Do the implementations reproduce Propositions P10–P14 and their limiting cases?
- **Tests.** EF §7 lists every test, the property checked and the number of cases (≥ 10⁴ for each proposition's main property where randomized).
- **Outputs.** Test report from `pytest packages/cpflex/tests`.

## E36 — Portability

- **Question.** Does `cpalloc` reproduce a published coincident-peak determinant outside ERCOT?
- **Design.** Encode a non-ERCOT transmission coincident-peak rule as a rule specification, compute the determinant from the operator's published hourly loads, and compare with the operator's published peak or allocation factor.
- **Criterion.** Release criterion: the reproduced peak hour matches the published one and the determinant agrees within the published rounding.
- **Script.** `studies/txdc/e36_portability.py`.
- **Outputs.** `results/e36/*.csv`; a bundled rule specification.
