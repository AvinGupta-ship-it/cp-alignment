# Prespecified Computational Experiments

Companion to `RESEARCH_MANUAL.md` §4 and §10.

## 1. Rules for all experiments

- **Versioning.** This file is version 1.6.0 (changes in `CHANGELOG.md`). Any change after an experiment's first full-configuration run increments the version, records the change and its reason in `CHANGELOG.md` under "Methods", and marks affected analyses `exploratory` in result metadata. Decision criteria are never changed after results are seen.
- **Common design.** Replay years 2019–2026 for 12CP (billing years ending 30 September) and summers 2018–2026 for 4CP, extended back to 2011 where data pass the eligibility rules (`DATA_CONTRACTS.md` §5). Forecast evaluation uses rolling origins with test years 2018–2026. Paired comparisons share system paths, prices, weather, forecasts and random streams (common random numbers seeded by (year, month, replicate)).
- **Default scenario values.** R = $66.76/kW-yr as a labeled scenario until the authoritative series (DS-03) is reproduced, then R(y) by year. CPD 100 MW. Contract: full real-time exposure, with hedge and partial exposure in E09. Information: M2 at 09:00 CPT. NCP resolution 15 minutes. Expansion basis incremental. Baseline B0 with B1 and B2 in E13–E17.
- **Uncertainty.** Block bootstrap over billing months resampled by year (2,000 replicates); proxy-error Monte Carlo (2,000 draws); scenario envelopes over archetype parameters (Sobol sequence of 1,024 points per archetype). Intervals are 90 % unless stated.
- **Outputs.** Each experiment writes `results/Exx/` with Parquet tables, a JSON run record and the figure or table sources named below.

## 2. Experiments

### E01 — Official 4CP reproduction and proxy characterization
- **Question.** Does the public demand data reproduce official 4CP intervals and loads, and how large is proxy error?
- **Inputs.** DS-01, DS-02, DS-04, DS-05, DS-10.
- **Procedure.** Build the demand source per `DATA_CONTRACTS.md` §2; calibrate the proxy on odd months and evaluate on even months, then swap; identify 4CP intervals; compare with official.
- **Dependent variables.** Exact and ±1-interval match rates; MW error at official intervals; hourly RMSE on holdout months; monthly-maximum timing agreement with DS-10.
- **Decision.** Component B acceptance criteria. Failure triggers the restriction rule (manual §5, Component B).
- **Outputs.** Table S1 (match table), discrepancy report, Table 2.

### E02 — Counterfactual 12CP event catalog
- **Question.** When would 12CP windows have occurred, how separated and stable are they, and how often do they coincide with 4CP intervals?
- **Independent variables.** Rule (4CP, 12CP), interpretations I-01, I-02.
- **Dependent variables.** Window timing (hour, day type), MW, identification probability, g₂, g₃, g₅, g₁₀, near-peak day counts at 1/2/3 %, δ, overlap with 4CP, count outside June–September, months affected by I-01.
- **Controls.** Identical demand series; eligibility rule.
- **Outputs.** Event catalog; Fig. 2; Table S2.
- **Interpretation.** Descriptive; feeds H1b, H3, H5.
- **Deviation recorded at execution.** The count of 12CP windows outside June–September is eight per period by construction; the reported variable is the number of non-summer windows above the lowest summer 12CP window of the same period. The degrees of freedom of the proxy-error innovations are chosen on a grid with lower bound 3; the fit sits at that bound, so identification probabilities use the heaviest tails on the grid.

### E03 — Stress coincidence of billing peaks
- **Question.** How often do 4CP intervals and 12CP windows coincide with each stress indicator?
- **Dependent variables.** For each indicator s: share of peak windows flagged; median rank of the peak window in the month's s-distribution; hours between the gross-load peak and the month's net-load peak.
- **Comparisons.** 4CP vs 12CP summer months; 12CP non-summer months by season.
- **Outputs.** Table S3; Fig. 2 panel.
- **Deviation recorded at execution.** Temperature is weighted by annual native-load shares of the eight weather zones rather than by population, which would need county population data outside the acquired set. The emergency-notice indicator awaits DS-09 and is not reported. After the December 2025 real-time co-optimization launch the ORDC reserve adder is no longer published, so the adder indicator then reflects reliability deployment adders only.

### E04 — Overview arithmetic and revenue-neutral rate ratios
- **Question.** Verify the overview's illustrative arithmetic and estimate ρ_R(y).
- **Procedure.** (a) 100 MW constant load: charges at R = $66.76 under 4CP and 12CP (fixed rate); per-interval values R/4 and R/12; (b) ρ_R(y) = ERCOT 4CP(y) / ERCOT 12CP(y), no response, no LLMBD; with proxy-error intervals; with response add-back bounds; (c) the same with illustrative LLMBD adjustments A ∈ {0, 1, 5, 10} GW.
- **Decision.** H1a exact; H1b per manual §4.
- **Outputs.** Table 1; Fig. 1 panel.
- **Deviation recorded at execution.** Year-specific response add-back bounds are not yet compiled (Component F); the published 2025 peak-day estimates (1,501 MW of 4CP reduction; 4,652 MW including crypto-mining reduction) are applied to every year as a sensitivity, added to the four 4CP intervals and the four summer 12CP windows. Months without interchange data use the larger error scale observed for that series in E01.

### E05 — LLMBD regime analysis
- **Question.** Verify P2 and P2′ on archetype profiles and quantify the remaining incentive for covered loads.
- **Independent variables.** Archetype, load factor (0.5–0.98), κ = NCP/CPD (0.6–1.0), NCP resolution ρ (15, 30r, 30c, 60), expansion basis (incremental, total), TIC.
- **Dependent variables.** Binding term frequency; ω (12CP term excess under coarse ρ); v*_NCP(x) curves; W₂₅₀ (MW of NCP reduction with v*_NCP − p̄ ≥ $250/MWh); savings from NCP capping and required curtailed energy; ∂b/∂d¹² for expansions; timing of NCP-capping curtailment.
- **Decision.** H2a: zero violations for ρ ∈ {15, 30r}. H2b and H2c per manual §4.
- **Outputs.** Fig. 4 panel (regime map), Table S5.
- **Deviation recorded at execution.** Load factor is an outcome of the facility parameters (zone temperature, PUE₀ ∈ {1.10, 1.20, 1.35}, β ∈ {0, 0.005, 0.01, 0.02} per °C above 20 °C, idle share ∈ {0.3, 0.6}, eight utilization patterns) and is binned rather than set directly; the grid spans 0.57–0.99. These ranges are scenario inputs. W₂₅₀ uses the average break-even R·x/E(x) as preregistered; the marginal break-even is reported alongside.

### E06 — Forecast skill, calibration and alert trade-offs
- **Question.** How skillful and calibrated are public-information peak probabilities by month, and what is the capture–burden trade-off?
- **Independent variables.** Model (M0–M3), rule, decision time (09:00 day-of; 15:00 day-ahead), month class (summer, winter, shoulder).
- **Dependent variables.** Daily-peak MAPE; pinball and CRPS; Brier and log scores for peak window and peak day; reliability slopes; recall at alert budgets (5, 10, 20, 40 alerts per month); false alarms per capture.
- **Partitions.** Rolling origin, test years 2018–2026; extreme months included in tests and also reported separately.
- **Decision.** Component C acceptance criteria; model selection by economic value in E07 among models not significantly worse on Brier score.
- **Outputs.** Fig. 3 panel, Tables S6–S7, reliability diagrams.
- **Deviation recorded at execution.** The truth is the Component B 15-minute demand series and the month-peak windows selected from it. An alert is one hour of curtailment on the operating day; thresholds are set on the training years to give the budgeted alerted hours per month on average, and the realized test-year rate is reported. Three configurations are run. `eia930_full` uses the EIA-930 forecast with the scenario model trained from 2015 and test years 2018–2026; its day-ahead variant sees only the forecast for D−1 and is labeled pseudo-real-time. `eia930_matched` and `ercot_matched` share a scenario-model training window starting 12 December 2023 (the start of the DS-13 archive) and test years 2025–2026, and differ only in the forecast: the second uses ERCOT's in-use seven-day forecast as posted at or before 08:45 on D (day-of) or 14:45 on D−1 (day-ahead), so its day-ahead decision sees a genuine forecast of D. They are compared on common test days by the Brier skill of one against the other with the same block bootstrap (Table S6 paired). Climatology is trained on the full history in every configuration. Training rows for the scenario model's hour distribution and alert thresholds are restricted to days with a forecast. The M1 alert rule is evaluated for the day-of decision only, as in the overview. M3 is not yet fitted. Recalibration is isotonic, fitted only on out-of-sample predictions of earlier test years (none for 2018).

### E07 — Information attainability α
- **Question.** What share of perfect-foresight value can be attained with public information, by rule and month?
- **Independent variables.** Rule (4CP, 12CP), archetype constraints (A2, A3, A4, A5), v ∈ {100, 1,000, 5,000} USD/MWh treated as a free parameter for every archetype, information set.
- **Dependent variables.** α overall and by month; value per curtailment hour; H.
- **Comparisons.** Paired Δα = α₁₂ − α₄.
- **Decision.** H3 criteria (manual §4).
- **Outputs.** Fig. 3; Table S8.
- **Interpretation.** A finding of α₁₂ ≈ α₄ would imply that dilution, not information, dominates the change in private value; that would be reported as a contradiction of H3.
- **Deviation recorded at execution.** Archetype A4 only (flat interruptible load at fixed depth; α then depends on neither depth nor size); A2, A3 and A5 need the workload model and are evaluated in E08. Information: two decisions per operating day D, at 15:00 on D−1 for intervals before 09:00 and at 09:00 on D for the rest, using the E06 rolling fits; hour probabilities are spread evenly over the hour's intervals. Candidate policies: the P6 rule on expected incentive densities for M0, M2 and isotonic-recalibrated M2, and threshold alerts on M1 and M2 day-of scores at budgets of 5, 10, 20 and 40 hours per month; the best feasible policy for a test year is the candidate with the highest summed realized value over earlier test years (MY-M2iso in the first year). Contract: the confirmatory analysis uses the fixed-price hedge, because under full real-time exposure, the default in §1, energy arbitrage that is identical under both rules enters the numerator and denominator of α and dilutes the information contrast the estimand targets; the exposed contract is reported alongside, with its own verdict. Rates: the 2026 postage stamp for both rules; the 12CP rate scaled by E04's median revenue-neutral ratio is a sensitivity. Both rules are evaluated over the same calendar months (4CP months outside June–September carry no peak). Bootstrap: within each year, summer and other months are resampled separately, with the same draws for both rules (2,000 replicates). The ERCOT-forecast configuration (2025–2026) is a sensitivity. Analyses added after the first full-configuration run (learned within-hour weights, the matched EIA-930 configuration, and the exposed contract after the month-alignment correction) are marked exploratory (`CHANGELOG.md`).

### E08 — Archetype comparison
- **Question.** How do archetypes differ in value and outcomes under the same tariff and information?
- **Dependent variables.** Net value, curtailed MWh, deferred work, rebound MWh, peaks captured, transmission charges, v*.
- **Outputs.** Fig. 5; Table S9.
- **Deviation recorded at execution.** Archetypes are scenario points inside Component D's ranges (parameters in the run record): A0 flat and inflexible; A1 inference, 10 % curtailable, work lost; A2 training, on-off utilization, 80 % curtailable, deferral within 72 h at 5 % restart energy and $20/MWh deferral cost; A3 batch, diurnal utilization, 60 % curtailable, deferral within 6, 24 or 72 h at $5/MWh; A4 mining, 95 % curtailable, work lost; A5 mixed site, 30 % shed on M1 alerts at 10 hours per month (20 and 40 as exploratory variants added after the first run). Facility demand is the §6.1 profile scaled to NCP/CPD of 0.90–0.95, and rebound is capped at contracted demand. Information is the same for every archetype: M2iso hour probabilities from the E06/E07 rolling fits (EIA-930, test years 2018–2026) at the two daily decision times. A1 and A4 use the P6 rule; A2 and A3 a receding-horizon LP over the decision block plus the deadline, with that test year's climatology beyond the operating day and, under exposure, the operating day's day-ahead prices repeated by hour; A5 the alert rule; PF the same problems with realized peaks and real-time prices, solved by month. Contracts: fixed-price hedge (v net of the contract price, rebound energy not charged) and real-time exposure at the hub average. Rate: 2026 postage stamp for both rules. Envelopes: interquartile range over test years and the value-of-computing range endpoints under the hedge for A1, A2, A4 and A5; the Sobol envelopes belong to E09. A2's restart overhead enters per deferred MWh rather than per pause; the per-pause MILP with a minimum pause length is used in E10. Covered loads are analyzed in E05 and E10.

### E09 — Interactions
- **Question.** How do forecast quality, deferral capability, floors, load factor, price exposure and v interact?
- **Design.** Sobol sequence over (forecast-skill multiplier on error scale 0.5–1.5, T_d, κ, load factor, φ_p, v on log scale), 1,024 points per archetype, each evaluated with E-RH (or the verified myopic surrogate) over all replay years.
- **Dependent variables.** Net value; summer-peak reduction; alignment index.
- **Analysis.** Morris screening; Shapley effects for correlated groups (weather–price–load drawn jointly; v and φ treated as a group).
- **Outputs.** Response surfaces (SI), Table S10.

### E10 — Curtailment without recovery versus deferral with rebound
- **Question.** How do outcomes change when curtailed work is deferred rather than lost?
- **Design.** Paired runs of A2 and A3 with deferral enabled and disabled; rebound priced and peak-tested.
- **Dependent variables.** Net value; rebound timing; incidence of rebound creating new own-NCP (covered loads) or new system peaks.
- **Outputs.** Fig. 5 panel.
- **Deviation recorded at execution.** E08's archetype table, facility profiles, information (M2iso, two decisions a day, test years 2018–2026), rate and contracts are reused. Deferral runs: A2 and A3 at deadlines of 6, 24 and 72 h, and A2 with the hourly pause model (MILP: minimum pause 1 h, 15 minutes of flexible work redone per pause, no per-MWh rebound overhead; pauses are chosen within the operating day and rebound over the deadline). Their twins curtail the same flexible share without recovery under the P6 rule at the archetype's value of computing. Peak testing splits transmission savings into deferral and rebound inside the realized peak windows. Covered loads: every schedule is also billed under the minimum bill, max(0.85 CPD, NCP, 12CP demand) by billing year October–September 2019–2026 with NCP at 15 minutes, as a counterfactual for a new interconnection; covered loads are also run deferring for real-time energy prices only, with rebound capped at contracted demand or at the baseline annual peak. New system peaks are tested open loop: D = 1, 5 and 10 GW following the same public schedule, peaks recomputed on system demand plus the aggregate change; the closed loop belongs to Component F.

### E11 — Break-even compute values
- **Question.** Which compute values make curtailment worthwhile under each rule?
- **Dependent variables.** v* as a function of H for 4CP, 12CP, covered (NCP), expansions; under perfect foresight and each information set.
- **Outputs.** Fig. 4.
- **Deviation recorded at execution.** Flat interruptible load at full depth; v* is the transmission part R·ΔB/E, with the average real-time hub price over the curtailed intervals reported for reading the curves as an exposed load. Information sets: perfect foresight and public information as in E07's confirmatory analysis (two decisions a day, M0, M2 and recalibrated M2, even spread within the hour, EIA-930, test years 2018–2026); each curve is traced by sweeping the P6 threshold over 400 values from $1 to $300,000/MWh. The break-even value of computing is where the P6 policy first stops earning non-negative realized net value, with a 90 % interval from E07's year-stratified month bootstrap (2,000 replicates). Covered loads: capping curves on E08's facility profiles by billing year October–September 2019–2026, NCP at 15 minutes, down to the depth where 0.85·CPD or 12CP demand binds; the load is assumed to know its own uncurtailed profile. Expansions take the share of facility-years keeping the 12CP incentive from E05.

### E12 — Demand-management-service scenario
- **Question.** How would a 24-hour-notice availability product interact with 12CP incentives?
- **Design.** Labeled hypothetical payments (availability USD/MW-month on a grid) and deployment frequencies; mutual exclusivity with price-responsive curtailment; for large D, partial-equilibrium price sensitivity using an empirically fitted relation between real-time price and net load (sensitivity only).
- **Outputs.** Table S12, labeled hypothetical.
- **Deviation recorded at execution.** Proposed 16 TAC §25.521 (Project No. 58482, *Texas Register* 14 August 2026) had not been adopted, so the product is hypothetical: commitment of the flexible share of the facility's peak over obligation months June–September and December–February, paid per MW-month; 2, 6 or 12 four-hour deployments per billing year on the highest net-load days at each day's highest four clock hours, with at least 24 hours' notice (targeting uses realized net load). The participant forgoes price-responsive curtailment (fixed-price contract); coincident-peak response is either allowed (a transmission charge is not a wholesale price) or excluded. Instead of a payment grid alone, the break-even availability price against the best non-participating alternative (coincident-peak response under either contract, or no response) is reported, on average and by billing year, for E08's archetypes as existing loads (12CP) and covered new interconnections (minimum bill), billing years 2019–2026. Price sensitivity uses the mean real-time hub price by net-load bin.

### E13 — Aggregate displacement and fixed points
- **Question.** How much does aggregate curtailment reduce recomputed peaks?
- **Independent variables.** D ∈ {1, 2, 5, 10, 20} GW; mix; baseline B0/B1/B2; aggregation mode (open loop, fixed point, centralized); rule.
- **Dependent variables.** γ_m(D), γ*_m, rebound peaks, timing shifts, fixed-point status, ψ (H4).
- **Decision.** H4 and H5 criteria; zero γ > γ* violations.
- **Outputs.** Fig. 6; Table S13.
- **Deviation recorded at execution.** Mixes use E08's facility profiles and public information (M2iso, two decisions a day, EIA-930, test years 2018–2026): interruptible (A4, P6 at $100/MWh, fixed-price contract), deferrable (A3 with a 24-hour deadline, receding-horizon LP with rebound) and a half-half blend; D is aggregate flexible capacity. B1 and B2 add back 1,501 MW and 4,652 MW (E04) at 15:00–19:00 on summer weekdays whose baseline daily maximum window is within 3 % of the month's peak window. The response-aware fixed point is run for the interruptible population on B0 with revenue-neutral rate feedback by test year: agents re-evaluate the fitted models with forecasts and running maxima that include the expected aggregate change (the models are not refitted), with damping 0.5, the 1 MW sup-norm tolerance, at most 200 iterations and five initializations (none, the open-loop response, three random scalings of it); a decision pattern repeating with period 2–10 for three periods ends a run as a cycle, and every run reports how many intervals changed decision in its last ten iterations. Deferrable and blended populations are run open loop only, because each fixed-point iteration would need a receding-horizon solve for every agent. The centralized benchmark uses the open-loop mix's curtailed energy and excludes rebound, so it bounds attainable reduction from above. γ uses months with curtailment in the originally identified window; the P7 check is applied to absolute reductions with the capacity and energy actually used. H5 is decided on the interruptible population, B0, open loop, 12CP, at 5 GW. H4 allocates each budget by the public densities with a threshold set on the previous test year (evaluation 2019–2026) for the facility profiles of A1, A4, A5 and a flat load; ψ is measured at the summer monthly 12CP windows, with ψ at the 4CP intervals as a sensitivity.

### E14 — Alignment with stress
- **Question.** Do induced reductions coincide with stress?
- **Dependent variables.** A_r(s) for each indicator and for E-NCP curtailment by covered loads; paired differences between rules and between indicators.
- **Decision.** H6a criteria; H6b reported two-sided.
- **Outputs.** Fig. 7; Table S14.
- **Deviation recorded at execution.** Curtailment is induced by the transmission incentive alone (fixed-price contract) on E08's facility profiles and public information, test years 2018–2026: A4 under the P6 rule at $100/MWh (the schedule used for the H6a and H6b decisions), A3 with a 24-hour deadline (deferred MWh, rebound reported separately), A4 under perfect foresight (reference), and E-NCP capping by covered loads for the profiles of A1–A5, which cap their own billing-year peak to the capturable depth (billing years October–September 2019–2026, own profile known). The emergency indicator uses the compiled DS-09 table of ERCOT conservation requests and emergency operations (`specs/events/`), with default windows where ERCOT stated no hours; Weather Watches are not included. Indicators with missing data are evaluated over observed intervals only. Intervals come from E07's year-stratified month bootstrap, paired across rules, indicators and schedules. H6a is not supported unless the criterion holds for both rules.

### E15 — Robustness and ablations
- **Ablations (one at a time, then pairwise for the three largest effects).** Information (perfect vs public vs climatology); peak weighting (N, interval length); floors (none, adopted, 100 % CPD); price exposure; workload recovery; endogeneity (open loop vs fixed point); pass-through (wholesale vs TCRF class structure); participation share; baseline (B0/B1/B2); demand source (official-calibrated proxy vs alternative calibration); NCP resolution; solver tolerance; risk aversion (CVaR 95 %).
- **Robustness criterion.** A headline conclusion is "robust" if its sign is unchanged across all ablations and baselines and its magnitude changes by less than a factor of two; otherwise reported as conditional with the conditions listed.
- **Outputs.** Table S15.
- **Added before the first run.** An information ablation that rescales each decision stage's hour probabilities so that their monthly sum in the training years matches the training outcome frequency (a calibration-in-the-large correction fitted on training data only). Added after the E18 diagnostic showed public incentive mass above R on average (E06 had already reported calibration slopes outside the acceptance range).

### E16 — Revenue-equivalent design comparison
- **Designs.** 4CP; 12CP; 12CP + LLMBD (adopted); 12CP using net-load peaks; stress-weighted allocation (weights proportional to a stress indicator over the top 1 % intervals); LLMBD with a curtailable-capacity carve-out; LLMBD at 100 % CPD; 1CP annual peak. All hypothetical except the adopted design.
- **Outcomes.** Attainable private value per MW of flexible capacity; stress-aligned recomputed-peak reduction; flat-load charge; residual-class charge.
- **Decision.** H8 dominance criterion (≥ 80 % of uncertainty draws).
- **Outputs.** Fig. 9; Table S16.
- **Design recorded at execution.** TCOS (2026) is recovered through a revenue-neutral rate in each period 2019–2026. The system is historical demand plus 10 GW of contracted demand of new large loads (equal mix of the E08 profiles A1–A5), which are covered loads under the LLMBD designs and ordinary loads otherwise; only they respond, existing load is fixed. The carve-out applies the 0.85 floor to firm capacity, 0.85 (1 − flexible share) CPD; the stress-weighted determinant weights load by the excess of net load over its period's 99th percentile; 1CP uses the period's highest 15-minute interval. Under peak-based designs the new loads curtail without recovery by the P6 rule at their E08 value of lost computing, against public densities: M2iso for 4CP, 12CP and 12CP-net (net-load windows with the EIA-930 demand forecast as reference), the 4CP model times the climatological probability that a month holds the annual peak for 1CP, and the climatological mean weight per calendar slot for the stress-weighted design. Under LLMBD designs they cap their own NCP at the private optimum within their flexible share. Outcomes: O1 private value per MW of flexible capacity at the no-response determinants (also under perfect foresight), O2 reduction of mean net load over the top 1 % of intervals in the October–September period (sets recomputed), O3 the flat 100 MW load's charge and O4 the charge of existing load other than the flat load and a flat 10 GW block, both after the response (open loop). Uncertainty: 2,000 bootstrap draws of the eight periods. Rankings under stated normative weights are reported alongside the dominance test.

### E17 — Incidence
- **Question.** Who pays under each rule and scenario?
- **Levels.** ERCOT, DSP (exact for 4CP; bounded for 12CP), rate class (scenario), archetype (exact in model).
- **Decision.** H7 criteria.
- **Outputs.** Fig. 8; Table S17.
- **Design recorded at execution.** TCOS is held at its 2026 value and allocated in proportion to billing demand, so results are shares of a fixed total with revenue-neutral rates by rule and period; periods pair the 4CP summer of year p with the 12CP period ending 30 September p (2019–2026). DSP 4CP shares come from ERCOT's published DSP 4CP demands; DSP 12CP shares are bounded by assuming each DSP's load is a nonnegative combination of the eight weather-zone load shapes (DS-04) and a flat load, together with the ERCOT total (years with published DSP data: 2019, 2020, 2023–2026). Class entities are scenarios: a flat 100 MW load; a flat high-load-factor block of 5, 10 or 20 GW with the rest of ERCOT load as the summer-peaking proxy; new covered loads of 5, 10 or 20 GW of contracted demand (equal mix of the E08 profiles A1–A5) added to system demand; and 1 or 5 GW of existing flexible load following A4 and the P6 rule at $100/MWh with public information (open loop, peaks reselected). Modeled response for covered loads is NCP capping at the deepest level whose average break-even value stays at or above $250/MWh. Archetype charges rescale E08's monthly ledgers (hedged, public information, central v) to revenue-neutral rates.

### E18 — Analytical limits and negative controls
- **Tests.** P1–P9 identities; E-NR equals baseline; zero flexibility; v → ∞; constant price; known peaks equal E-PF; flat load; floor binding and nonbinding; deferral versus loss; single customer pays TCOS; myopic closed form equals LP; enumeration equals MILP; γ ≤ γ*.
- **Decision.** All pass; any failure blocks downstream experiments.
- **Outputs.** Test report in `results/validation/`.
- **Deviation recorded at execution.** E18 ran after E06–E14 rather than before them. Its P8 check found that the covered-load capturable depth stopped at the 12CP demand; the correction (version 1.5.0) reran E05, E11 and E14 before the E18 run recorded here. The tests run in two parts: the unit and property suites, with each E18 test mapped to the tests that carry it (`results/validation/e18_tests.csv`), and controls on the experiment pipeline with ERCOT data (E08 profiles, public information, both rules). P4 is checked with ERCOT system demand, P2 and P8 on facility profiles, and P7 for the centralized optimum and for aggregate open-loop curtailment at 1 and 5 GW. The incentive mass of each forecast model is reported as a diagnostic, not a pass criterion.
