# Research Manual

## Incentive–Stress Alignment of Flexible Computing Loads under Coincident-Peak Transmission Cost Allocation: ERCOT's 4CP-to-12CP Reform and Large-Load Minimum Billing Demand

| Field | Value |
|---|---|
| Document | `RESEARCH_MANUAL.md`, version 1.0.0 |
| Principal investigator | Avin Gupta |
| Software | `cpalloc` (coincident-peak allocation engine) and `cpflex` (flexible-load decision, aggregation and alignment framework) |
| Regulatory vintage cutoff | Documents filed or published on or before 21 December 2026 |
| Confirmatory data window | Billing periods ending on or before 30 September 2026 |
| Status of this document | Authoritative specification. Empirical results are not reported here; every empirical quantity below is either a verified published value (with source) or a prespecified estimand. |

### Linked specifications

| File | Content |
|---|---|
| [`docs/specs/REGULATORY_REGISTER.md`](docs/specs/REGULATORY_REGISTER.md) | Source register, clause-level crosswalk from adopted rule text to implemented equations, and the clause-by-clause audit of the project overview |
| [`docs/specs/MATHEMATICAL_FRAMEWORK.md`](docs/specs/MATHEMATICAL_FRAMEWORK.md) | Notation, definitions, propositions with proofs, optimization formulations, aggregation fixed point, incidence algebra, welfare boundary |
| [`docs/specs/DATA_CONTRACTS.md`](docs/specs/DATA_CONTRACTS.md) | Data source registry, storage layers, temporal and monetary conventions, record schemas |
| [`docs/specs/EXPERIMENTS.md`](docs/specs/EXPERIMENTS.md) | Prespecified experiments E01–E18 with variables, controls, partitions, decision criteria and required outputs |
| [`docs/specs/LITERATURE_AND_BENCHMARKS.md`](docs/specs/LITERATURE_AND_BENCHMARKS.md) | Literature map, novelty assessment, named benchmark register |
| [`specs/rules/`](specs/rules/) | Machine-readable rule specifications (`ercot_4cp.yaml`, `ercot_12cp_2026.yaml`, `ercot_llmbd_2026.yaml`) |
| [`specs/schemas/records.yaml`](specs/schemas/records.yaml) | Machine-readable record schemas referenced by `DATA_CONTRACTS.md` |

---

## 1. Project identity

### 1.1 Title and software names

**Program title.** Incentive–Stress Alignment of Flexible Computing Loads under Coincident-Peak Transmission Cost Allocation.

**Principal manuscript working title.** *When the coincident peak stops paying: transmission allocation, minimum billing demand, and the alignment of large computing-load flexibility with grid stress in ERCOT.*

**Software.**

- `cpalloc` — a rule-specified engine for coincident-peak and non-coincident-peak billing determinants, minimum billing demands, revenue-requirement allocation and retail pass-through. It is independent of ERCOT and of computing loads and depends only on NumPy, pandas, PyArrow and pydantic.
- `cpflex` — a framework for information-constrained curtailment decisions by large flexible loads, workload-consistent load archetypes, endogenous recomputation of system peaks under aggregate response, incentive–stress alignment metrics and cost incidence. It depends on `cpalloc`.

**Naming checks (performed against the research vintage).** The PyPI simple index returned HTTP 404 (no registered project) for `cpalloc` and `cpflex`. A GitHub repository search returned one repository whose name contains `cpalloc` (`tsantanam/CPAllocation`, unrelated) and one named `cpFlex` (`luiiiq/cpFlex`, no description). Names considered and rejected: `peakalign` (collides with established peak-alignment software in chromatography, NMR and genomics), `flexalign` (14 GitHub repositories including a short-read aligner), `gridalign` (11 repositories including a grid-planning dashboard). The checks are re-run by the release workflow (§17) and their results recorded in the release manifest.

### 1.2 Abstract

Coincident-peak (CP) transmission charges allocate sunk network costs in proportion to each customer's demand during a few system peak intervals. In ERCOT the four-coincident-peak (4CP) rule has been the dominant source of demand response, and large flexible loads are its most responsive participants. On 17 December 2026 the Public Utility Commission of Texas adopted amendments to 16 TAC §§25.192–25.193 and a new §25.252 (Project No. 58000) that replace 4CP with twelve monthly 30-minute coincident peaks (12CP) and impose a large-load minimum billing demand (LLMBD) on new and expanded loads of 75 MW or more, set at the greatest of 85 % of contracted peak demand, the customer's highest annual non-coincident peak, and its 12CP demand, for no less than fifteen years. This program asks how these provisions change (i) the private value of curtailment by large computing loads, (ii) the share of that value attainable under realistic forecast information and workload constraints, (iii) the alignment of the resulting load reductions with independently measured grid stress, and (iv) the allocation of transmission costs, relative to 4CP and to alternative tariff designs held to equal revenue recovery. The program introduces a temporal incentive density representation of tariffs, a break-even compute-value frontier, an information-attainability decomposition, an endogenous peak-recomputation model for aggregate response, and a revenue-reconciled incidence analysis, implemented in two open-source packages and applied to a historical replay of ERCOT billing periods. A preliminary analytical result motivates the design: because a customer's non-coincident peak, metered at 15-minute or rolling 30-minute resolution, bounds every coincident demand from above, the 12CP term in the LLMBD of a new interconnection can never bind. Covered new interconnections therefore face no marginal coincident-peak incentive for the duration of the minimum-bill term. Their transmission bill responds only to their own annual maximum demand above an 85 % floor. Expanded interconnections, whose floor adds the 12CP demand to 85 % of contracted demand, retain the incentive unless an interconnection-capacity cap binds. All empirical findings are produced by historical replay and model-conditioned counterfactuals; no post-implementation behavioral effect is claimed.

### 1.3 Central research question

> Under realistic information and operational constraints, to what extent do coincident-peak transmission allocation rules — specifically ERCOT's adopted 12CP methodology and large-load minimum billing demand, compared with the 4CP rule they replace and with revenue-equivalent alternatives — create private incentives for large computing loads to reduce demand that are (a) economically attainable, (b) aligned with periods of genuine grid stress, and (c) consistent with the incidence of transmission costs across customers?

Subsidiary questions, each mapped to hypotheses in §4:

- **Q1 (determinants and rates).** How do billing determinants, the revenue-neutral network rate and the charge of each load archetype change between 4CP, 12CP and 12CP with LLMBD, holding load, prices and weather fixed?
- **Q2 (incentive structure).** What is the temporal incentive density (dollars per MWh of demand reduction, by interval) that each regime places on a load, and what break-even value of computing makes curtailment privately worthwhile?
- **Q3 (information).** How much of the theoretical incentive can be captured with information genuinely available before curtailment decisions, and how does attainability vary across months?
- **Q4 (heterogeneity).** How do incentives and outcomes differ across computing archetypes (inference, training, batch, interruptible mining), across covered and non-covered loads, and across load factors and contracted demands?
- **Q5 (aggregate and endogeneity).** When flexible capacity is large, how much does curtailment at forecast peaks reduce the recomputed monthly maxima, and how much is displaced into adjacent intervals?
- **Q6 (alignment).** How well do incentive-induced reductions coincide with independently defined stress indicators (net-load peaks, reserve scarcity, scarcity pricing, emergency operations), in each season?
- **Q7 (incidence).** Who bears the transmission cost reallocations, and which of the modeled changes are transfers rather than changes in resource cost?
- **Q8 (design).** Under equal revenue recovery, which tariff structures dominate others on the joint criteria of incentive attainability, stress alignment and distributional outcomes, and how robust are the rankings?

### 1.4 Principal contribution under investigation

The program investigates a generalizable result rather than a tariff comparison: **the private value of large-load flexibility under any peak-based allocation rule is governed by the product of the rate and the concentration of the rule's temporal incentive density, given the information available to the load; the rule's grid value is governed by the overlap of that density with stress.** The ERCOT reform changes all three factors at once (rate via the denominator, concentration via the number and length of intervals and the minimum billing demand, overlap via the months covered), which makes it an informative natural setting.

The concrete contributions, each with its own evidence standard:

1. **Analytical.** A formal representation of CP, non-coincident-peak (NCP) and minimum-bill rules as incentive densities; propositions on dilution invariance, the non-binding 12CP term in the LLMBD, revenue-neutral rate effects, and the break-even compute value (`MATHEMATICAL_FRAMEWORK.md`, Propositions P1–P9).
2. **Empirical (historical replay).** A verified event catalog of official 4CP intervals and counterfactual 12CP intervals with peak-identification uncertainty, peak separation, month-specific forecastability and stress coincidence.
3. **Information attainability.** Chronological out-of-sample estimates of the share of incentive capturable with archived as-issued forecasts and pseudo-real-time models, by month and regime.
4. **Endogenous displacement.** Month-specific bounds and simulations of recomputed-peak reduction per unit of aggregate curtailment, including a load-duration-curve upper bound and decentralized policy populations.
5. **Alignment and incidence.** An incentive–stress alignment index and a revenue-reconciled incidence analysis that separates transfers from resource effects.
6. **Software.** Two citable packages with a rule-specification format that can encode other CP regimes without misrepresenting them.

### 1.5 Relationship to the project overview

The overview (*Data Center Transmission Charges After ERCOT's Switch from 4CP to 12CP*, A. Gupta, December 2026) supplies the motivating questions (charge, incentive, grid), the 100 MW archetype concept, the alert-rule representation of operators, and the proposed deliverables. All are retained. The clause-by-clause audit (`REGULATORY_REGISTER.md` §4) changes four elements:

- **The minimum bill.** The adopted formula (order p. 196) is the greatest of three terms, one of which is the customer's highest annual non-coincident peak. The overview's description ("85 % of contracted peak or 12CP demand") omits that term. With it, the 12CP term is dominated for new interconnections (Proposition P2), so the overview's H3 ("the floor caps savings at about $1.0 million a year") does not hold as stated. Coincident-peak curtailment by a covered new interconnection yields zero transmission savings for the term. The only avoidable component is the part of its own annual peak above 85 % of contracted demand, and avoiding it requires curtailment at every interval in which demand would exceed the cap, not at system peaks.
- **Rate effects for inflexible loads.** The overview's H1 holds only under a fixed rate. Under the adopted rate formula (§25.192(d)(1)), the network rate is transmission cost of service divided by the sum of DSP billing demands. The 12CP denominator is lower than the 4CP denominator because shoulder-month peaks are lower, so flat loads pay more under revenue recovery. H1 is split into a deterministic proposition and an estimated rate ratio.
- **Arithmetic versus economics of dilution.** The overview's H2 (one-third value per avoided interval) is a deterministic identity under a fixed rate. It becomes a unit test. The empirical question it stands for is restated as the attainable value per curtailment hour under forecast information (H3 in §4).
- **The Penn relationship.** The overview describes the work as extending a funded Kleinman Center project. That description is removed. The present program is independent and complementary (§1.6). It claims no collaboration, endorsement or data access.

### 1.6 Relationship to existing research and verified knowledge gap

The literature map and full novelty assessment are in `LITERATURE_AND_BENCHMARKS.md`. The positioning below rests on works whose existence and content were verified.

- **Empirical CP response in ERCOT.** Zarnikau and Thal (2013, *Utilities Policy* 26:1–6) find that large transmission-voltage industrial consumers reduce load by up to about 4 % in 4CP intervals, usually over two to three hours. ERCOT's 2026 strategic demand-response report documents summer 2024 reductions in 4CP-targeted programs of up to about 4,949 MW in hour ending 17, against net-load peaks mostly in hours ending 20–21. Average reduction was 3,509 MW in hour ending 17 and 1,331 MW in the net-peak hour. These works measure response under 4CP; none models 12CP or a minimum bill.
- **Data-center CP avoidance.** Liu, Wierman, Chen, Razon and Chen (2013, *Performance Evaluation* 70(10):770–791) develop workload-shifting and local-generation algorithms to avoid coincident peaks for a single data center under Fort Collins Utilities' CP tariff. They do not address revenue-neutral allocation, aggregate endogeneity, minimum bills or stress alignment.
- **Theory and games.** Baldick (2018, *Journal of Regulatory Economics* 54(2):165–194) analyzes incentive properties of CP pricing when investment is not sunk. Chen, Sethuraman and Xu (2025, arXiv:2501.02792) characterize equilibria of CP-shaving games. Shah and Marden (2025, arXiv:2511.10854) compare anytime-peak and coincident-peak pricing in equilibrium. Zhang, Zhao, Chen, Cansever, Xie, Diao and Byers (2026, arXiv:2605.16794) simulate behavioral learning dynamics on a single ERCOT peak day and report herding and secondary peaks; they leave welfare, 12CP, minimum bills and forecast uncertainty outside scope.
- **Forecasting.** Carmona, Yang and Zeng (2024, arXiv:2407.04081) predict CP days and hours with conditional Monte Carlo and backtest adaptive thresholds.
- **Flexible large loads.** Norris, Profeta, Patino-Echeverri and Cowie-Haskell (2025, Nicholas Institute NI R 25-01) estimate curtailment-enabled headroom for new large loads but do not model transmission allocation incentives.
- **Penn Kleinman Center.** The project *Data Centers and the Challenge of Peak Electricity Demand* (page dated 1 June 2026; Martin Navarrete, doctoral student, and Susanna Berkouwer, assistant professor, Business Economics and Public Policy, Wharton) estimates how data center demand changes around 4CP events and combines those estimates with generator bid and dispatch data to quantify peak-price effects. That is an observational estimation of realized response and price effects under 4CP. The present program is a mechanism and counterfactual analysis of the post-reform tariff, with no access to facility-level data. Published elasticity estimates from that project, if they become public, would be admissible external calibration targets (`LITERATURE_AND_BENCHMARKS.md` §3).

**Qualified knowledge gap.** No verified study (i) represents ERCOT's adopted 12CP rule and LLMBD as implemented clauses, (ii) quantifies information-constrained attainability of CP incentives by month, (iii) recomputes system peaks under aggregate response across a multi-year replay, and (iv) measures alignment of tariff-induced reductions with independently defined stress, together with revenue-reconciled incidence. The gap claim is limited to the combination; components (i)–(iv) each have antecedents. The gap is re-verified with a structured search before manuscript submission (`LITERATURE_AND_BENCHMARKS.md` §4).

---

## 2. Scientific case

### 2.1 Verified institutional setting

The adopted rule was read in the order itself (PUCT Project No. 58000, Item 89, filed 17 December 2026, 207 pages, three PDF parts). Clause-level citations and verbatim extracts are in `REGULATORY_REGISTER.md` §2. The elements that drive the model:

| Element | Adopted provision | Citation |
|---|---|---|
| Peak intervals | "The set of 12 30-minute intervals in which the highest ERCOT system demand, excluding the portion of demand attributable to the export of power out of the ERCOT region and wholesale storage load, occurs each month, as measured over each 30-minute period that starts at the beginning of each hour and at each 15-minute increment thereafter," for October 1 through September 30 | §25.192(b)(6), order p. 175 |
| DSP 12CP demand value | Average of the 12 DSP demand values coincident with the ERCOT 12CP intervals, including transmission-voltage load, excluding exports and wholesale storage load | §25.192(b)(3), p. 174 |
| DSP billing demand | DSP 12CP demand value plus the adjustment under §25.192(f) | §25.192(b)(4), p. 175 |
| Network rate | "commission-approved transmission cost of service divided by the sum of all the ERCOT DSP billing demands"; monthly charge = TSP monthly rate × DSP's previous year's DSP billing demand | §25.192(d)(1)–(2), p. 177 |
| LLMBD adjustment | ERCOT adds, for each large load customer, the difference between its LLMBD (highest value in the 12-month period) and its 12CP demand to the DSP 12CP demand value; discontinued 15 years after commencement or on termination of the interconnection agreement | §25.192(f)(2)(A),(C), p. 182–183 |
| LLMBD formula (new interconnection) | Greater of (i) 85 % of contracted peak demand as defined in §25.194; (ii) the highest NCP demand during the same 12-month period ending September 30 used for the most recent ERCOT 12CP intervals; (iii) the 12CP demand | §25.193(f)(2)(A), p. 196 |
| LLMBD (expanded interconnection) | 12CP demand plus 85 % of contracted peak demand, capped at total interconnection capacity but not below total 12CP demand | §25.193(f)(2)(B), p. 196 |
| Billing commencement | On energization of facilities needed to deliver capacity, irrespective of customer energization, for no less than 15 years | §25.193(f)(3), p. 196–197 |
| Applicability | Large load customers that must comply with §25.194: not energized as of 8 October 2026 and seeking a new single-site interconnection ≥ 75 MW, a first-time expansion to ≥ 75 MW, or an expansion of ≥ 75 MW at a site already above 75 MW | §25.192(b)(8); §25.252(a), p. 199; §25.194(b)(1) |
| First 12CP period | ERCOT files the initial report by 1 December 2027 using data from 1 October 2026 through 30 September 2027; initial billing demands take effect with the next docket approving DSP billing demands | §25.192 transition provisions, p. 191 |
| Retail transition | Each IOU DSP applies to update TCRF using 12CP class allocation factors and 12CP billing units by 1 June 2027 | §25.193(j), p. 197–198 |
| TCRF | Twice-yearly updates; class allocator based on class demands coincident with the ERCOT 12CP intervals, adjusted to include LLMBD | §25.193(c)–(d), p. 192–195 |

Related provisions: SB 6 (89th Legislature) Section 6 required the evaluation and amended rules by 31 December 2026. PURA §39.170(b) requires a competitively procured large-load demand reduction service with at least 24 hours' notice and excludes loads that curtail in response to wholesale prices. Its implementing rule (proposed 16 TAC §25.521, Project No. 58482, published in the *Texas Register* on 14 August 2026) was not adopted as of the vintage cutoff and is therefore modeled only as a labeled scenario.

### 2.2 Economics

Transmission cost of service in ERCOT is a regulated revenue requirement, largely sunk in the short run. Allocating it by CP demand creates a price-like signal of R per kW of determinant, R = $75.52727 per kW-year in 2026 and $68.547301 in 2025 (PUCT Dockets 59080 and 57491). The $66.76 figure in public commentary is the 2024 rate. Because the revenue requirement is fixed within a rate period, a load's charge avoidance is first a transfer to other customers. It is a resource saving only to the extent that reduced CP demand reduces future transmission investment or present scarcity costs. ERCOT transmission planning is not keyed to 4CP intervals, and ERCOT's own 2026 analysis finds 4CP reductions concentrated hours before net-load peaks. The welfare relevance of CP response is therefore an empirical alignment question, not a presumption. The program evaluates private incentives (charges, energy expenditure, computing opportunity cost), transfers (reallocated charges), and resource effects within an explicit boundary (energy-cost changes under a partial-equilibrium price-taking approximation, stress-coincident reductions, and investment effects reported as unidentified). The boundary is set out in `MATHEMATICAL_FRAMEWORK.md` §9.

Two mechanisms are central. **Dilution with coverage.** Spreading the determinant over N intervals reduces the reward per interval to R/N while leaving the total reward for capturing all intervals at R per kW under a fixed rate (Proposition P1). The economic effect of moving from 4 to 12 intervals therefore depends on how many curtailment hours are needed to capture each interval. That is a forecasting question. **Floors that sever the marginal signal.** A minimum billing demand that includes the customer's annual NCP converts a CP charge into an NCP demand charge with an 85 % floor (Proposition P2). The incentive moves from avoiding system peaks to capping one's own maximum demand at all hours. Its timing value to the grid is unrelated to system conditions.

### 2.3 Engineering

Large computing facilities draw facility power P_fac = PUE × P_IT. P_IT rises with server utilization between an idle floor and a rated maximum; cooling load rises with outdoor temperature. Curtailment options differ by workload. Latency-sensitive inference has little deferrability. Training jobs can checkpoint and pause with restart overhead. Batch analytics can be deferred within deadlines. Proof-of-work mining is interruptible within seconds, with lost revenue but no backlog. Deferred work returns as rebound demand with its own peak exposure. Lost work is a permanent opportunity cost. On the system side, ERCOT's gross-load peaks occur in the late afternoon in summer, but scarcity increasingly occurs at the evening net-load peak as solar output falls. Winter peaks occur in mornings and evenings during cold events. A tariff signal aligned with gross-load peaks can therefore be misaligned with stress, and the 12CP extension to all months changes which stress regimes are covered.

### 2.4 Why the question is unresolved, what would count as a field-shaping result, and claim boundaries

Prior work characterizes CP response empirically under 4CP, analyzes stylized CP games on a single day, or optimizes a single site against a known tariff. None combines a verified multi-year rule replay with information-constrained decisions, endogenous peak recomputation, stress alignment and revenue-reconciled incidence. A field-shaping result would be a general, empirically grounded statement of the form: *the attainable, stress-aligned demand reduction induced by a peak-based allocation rule is bounded by quantities computable from public system data (rate, interval count and length, month-specific peak separation and forecastability, stress overlap), and those bounds explain why a given reform strengthens, weakens or redirects flexibility*. The evidence needed: verified rule implementation; benchmarked peak reconstruction; chronological forecast evaluation; analytical bounds validated against exhaustive or LP solutions; aggregate simulations with convergence diagnostics; and robustness of conclusions across uncertainty in the inputs that cannot be observed.

**Claim boundaries.** Results are conditional on modeled archetypes and on public system data. They do not identify the behavior of any real facility, do not estimate a post-implementation treatment effect, do not establish nodal congestion relief or avoided transmission investment, and treat wholesale prices as exogenous except in explicitly labeled sensitivity runs. Generalization beyond ERCOT is claimed only for the analytical propositions and for the method. Empirical magnitudes are ERCOT-specific unless replicated on another system with verified rules (§21).

---

## 3. Theoretical framework

The full development, with proofs, is in `MATHEMATICAL_FRAMEWORK.md`. This section fixes the notation used throughout the manual and lists the propositions the program relies on.

### 3.1 Notation

| Symbol | Meaning | Unit |
|---|---|---|
| t ∈ T_y | 15-minute settlement intervals in billing year y (1 October to 30 September for 12CP; calendar summer months for 4CP), labeled by interval start in UTC with a local market-clock label | — |
| Δ | Interval length, 0.25 | h |
| w = (t, t+1) | 30-minute window starting at interval t, at every 15-minute boundary (§25.192(b)(6)) | — |
| L_t, L̄_w | ERCOT system demand excluding exports and wholesale storage load; window mean L̄_w = (L_t + L_{t+1})/2 | MW |
| l_{i,t}, l̄_{i,w} | Grid demand of load i; window mean | MW |
| τ_m | 4CP interval of month m ∈ {Jun, Jul, Aug, Sep}: argmax_t L_t | — |
| w_m | 12CP window of month m: argmax_w L̄_w | — |
| d⁴_i, d¹²_i | 4CP demand (1/4)Σ_m l_{i,τ_m}; 12CP demand (1/12)Σ_m l̄_{i,w_m} | MW |
| NCP_i | Highest non-coincident demand in the 12-month period, at metering resolution ρ (default 15 min) | MW |
| CPD_i | Contracted peak demand (§25.194) | MW |
| LLMBD_i | max(0.85·CPD_i, NCP_i, d¹²_i) for covered new interconnections | MW |
| b_i(r) | Billing determinant under rule r | kW |
| TCOS | Commission-approved transmission cost of service (sum over TSPs) | USD/yr |
| R_r | Network rate TCOS / Σ_j b_j(r) | USD/(kW·yr) |
| v | Value of computing forgone per MWh of curtailed facility energy (gross; avoided energy expenditure enters separately through p_t) | USD/MWh |
| p_t | Energy price faced by the load in interval t (contract-scenario dependent) | USD/MWh |
| s_t | Stress indicator in interval t (several definitions, §5 Component B) | varies |

### 3.2 Temporal incentive density

For a rule r and load i, the **incentive density** is the marginal charge per unit of energy withheld in interval t:

π_{i,t}(r) = (1/Δ) ∂C_i(r)/∂l_{i,t} [USD/MWh, after unit conversion]

holding all other loads fixed. Under 4CP at a fixed rate, π_t = (R/4)/Δ on the four 4CP intervals and zero elsewhere. Under 12CP, each window contributes (R/12)·(1/2) to each of its two intervals, so π_t = (R/12)/(2Δ) on each interval of each 12CP window. Under LLMBD with a binding NCP term, π_t = R/Δ at the single interval attaining the customer's NCP (if NCP > 0.85·CPD) and zero elsewhere. A load that does not know which interval will be a peak faces the **expected incentive density** given information F_s available at decision time s:

Π_{i,t}(r | F_s) = (R/(N·k·Δ)) · Pr(t ∈ peak set of rule r | F_s),

where N is the number of peaks per year and k the number of 15-minute intervals per peak window (k = 1 for 4CP, 2 for 12CP). Total expected incentive mass Σ_t Π_t Δ equals R per kW per year for every N, k and information set (Proposition P3). Information changes only how concentrated the mass is.

### 3.3 Break-even compute value

For a curtailment policy that withholds energy E_i (MWh per MW of capacity) and reduces the billing determinant by ΔB_i (MW per MW), the policy is privately worthwhile iff

v < v*_i = R·ΔB_i / E_i + p̄_i,

where p̄_i is the energy-weighted average price over curtailed intervals. The ratio E_i/ΔB_i (curtailed hours per MW of determinant removed) is the policy's **curtailment-hours-per-determinant**, H_i. Under perfect foresight and full-depth curtailment, H = 1 h for 4CP (four 15-minute intervals) and H = 6 h for 12CP (twelve 30-minute windows). With the 2024 rate used in the overview, R = $66,757 per MW-year, this gives v* − p̄ = $66,757/MWh and $11,126/MWh respectively; at the 2026 rate, R = $75,527 per MW-year, the values are $75,527/MWh and $12,588/MWh. For a covered load with a flat profile, lowering its NCP by x MW requires curtailing x MW at every interval of the year, H = 8,760 h, and v* − p̄ = $7.62/MWh (2024 rate) or $8.62/MWh (2026 rate). Information constraints raise H for CP rules. Workload deferral replaces lost-compute cost with rebound energy and its own price and peak exposure.

### 3.4 Propositions used by the program

| ID | Statement (informal) | Role |
|---|---|---|
| P1 | Under a fixed rate and no floor, the gross value of reducing demand by 1 kW in one billing interval is R/N; the value of reducing it in all N intervals is R, independent of N | Unit test; reframes overview H2 |
| P2 | If NCP is measured at 15-minute or rolling 30-minute resolution, d¹²_i ≤ NCP_i, so LLMBD_i = max(0.85·CPD_i, NCP_i); covered new interconnections have π_t = 0 at every interval except their own NCP interval | Central analytical result; replaces overview H3 |
| P2′ | For expanded interconnections the LLMBD is 12CP demand plus 85 % of contracted peak demand, capped at total interconnection capacity; the 12CP incentive is retained in full unless the cap binds | Limits the scope of P2 |
| P3 | Σ_t Π_t(r|F)·Δ = R for any information set | Separates information from rate effects |
| P4 | Under revenue recovery with no behavioral response, the charge ratio of a constant load between rules equals Σ_j b_j(r₀)/Σ_j b_j(r₁); for 12CP relative to 4CP it exceeds 1 whenever the mean of the twelve monthly window peaks is below the mean of the four summer interval peaks | Replaces overview H1 |
| P5 | LLMBD adjustments enter the rate denominator (§25.192(f)(2)); each additional kW of floor excess lowers R by TCOS/(Σb)² (USD/kW-yr per kW) and transfers charge from other customers to the covered load | Incidence identity |
| P6 | For a risk-neutral load without inter-temporal constraints, the optimal policy curtails interval t iff Π_t(r|F_s) + p_t ≥ v; expected net value is Σ_t (Π_t + p_t − v)⁺ Δ | Closed-form benchmark for optimizer validation |
| P7 | With aggregate curtailment capacity D and energy budget E, no feasible response lowers a month's maximum window below max{L̄* − D, θ_E}, where θ_E is the level at which the energy needed to bring every window in a non-overlapping partition down to θ equals E; the recomputed-peak reduction per MW curtailed, γ, is bounded accordingly | Load-duration-curve bound for displacement |
| P8 | The private and incidence effects of a minimum bill, relative to an unconstrained 12CP determinant, are piecewise-linear in load factor and contracted demand with kinks at NCP = 0.85·CPD | Regime map |
| P9 | Under equal revenue recovery, a reallocation that leaves Σ_t s_t·ΔL_t unchanged changes no resource cost inside the model boundary; all charge differences are transfers | Welfare discipline |

P2 is stated with its conditions. The NCP measurement resolution is not specified in §25.193(f)(2)(A)(ii). With 15-minute or rolling 30-minute NCP metering, P2 holds exactly. With clock-aligned 30-minute or hourly NCP metering, a rolling 30-minute coincident window can exceed every block mean, so the 12CP term can bind in principle. For blocks of k intervals the excess is at most (1 − 1/k) times the ramp between the window's highest interval and the lowest other interval in the blocks it touches: one half of that ramp for clock-aligned 30-minute metering and three quarters for hourly metering (`MATHEMATICAL_FRAMEWORK.md` §11, remark to P2). The register records this as interpretation I-03; experiment E05 quantifies its consequence. P2 applies to new interconnections. For expansions, P2′ shows the coincident-peak incentive survives unless the interconnection-capacity cap binds.

---

## 4. Hypotheses, estimands and falsifiability

The four overview hypotheses are re-evaluated (§1.5) and replaced by the set below. Each hypothesis is classified as a **proposition** (deterministic, verified by proof and exact tests, never by significance testing), a **descriptive estimate** (historical counterfactual without behavior), a **predictive evaluation**, or a **model-conditioned counterfactual**. No hypothesis is a causal estimand: post-implementation data do not exist within the confirmatory window. Operational definitions, partitions and computation details are in `EXPERIMENTS.md`.

### H1 — Determinants and revenue-neutral rates (Q1)

- **H1a (proposition).** For a constant load, d⁴ = d¹² exactly; under a fixed rate the charge ratio is 1. *Test:* exact arithmetic in `cpalloc` (tolerance 1e-12 relative). *Role:* unit test of the engine; retains overview H1 in its valid form.
- **H1b (descriptive estimate).** *Estimand:* ρ_R(y) = Σb(4CP, y)/Σb(12CP, y′), the revenue-neutral rate ratio for matched historical years (4CP summer y and the 12CP year ending 30 September y), with no behavioral change and no LLMBD. *Unit:* ERCOT total. *Prediction:* ρ_R > 1. *Rationale:* shoulder-month peaks lower the 12CP mean. *Null:* ρ_R ≤ 1.
  *Decision criterion:* supported if the lower bound of the 95 % proxy-uncertainty interval exceeds 1.05 in at least 6 of the 8 replay years (2019–2026). Contradicted if the upper bound is below 1.00 in at least 5 years. Otherwise inconclusive, reported with year-level intervals. *Minimum meaningful effect:* 5 % change in the charge of a flat load.
  *Non-identifiability:* the historical ERCOT totals contain past 4CP responses, so the 4CP denominator is response-depressed. The estimate is reported with and without a response add-back bound (Component F).

### H2 — The LLMBD severs the coincident-peak signal for covered loads (Q2, Q4)

- **H2a (proposition P2).** Under 15- or 30-minute NCP metering, coincident-peak conduct cannot change the billing determinant of a covered new interconnection while the LLMBD applies. *Test:* proof; property-based tests over 10⁵ random load paths, system paths and contracted demands; zero violations required.
- **H2b (model-conditioned counterfactual).** *Estimand:* the break-even compute value v*_NCP(x) for capping the facility's own peak at level x, by archetype and load factor, and the width W₂₅₀ of the economically capturable slice: the MW of NCP reduction for which v*_NCP − p̄ ≥ $250/MWh. *Rationale:* the first megawatts below the NCP can be cheap to shave when the facility's own peak is short (for example, cooling-driven peaks on hot afternoons), but every further megawatt requires curtailment over more of the year. *Prediction:* for archetypes with annual load factor ≥ 0.80, W₂₅₀ < 5 % of CPD. *Decision:* supported if this holds for all such archetypes across the full prior range of PUE, temperature sensitivity and utilization profiles. Contradicted if W₂₅₀ ≥ 15 % of CPD for any such archetype. Otherwise inconclusive. *Secondary output:* the timing of NCP-capping curtailment and its overlap with system stress, carried into H6.
- **H2c (model-conditioned counterfactual).** The overview's claimed residual savings of about $1.0 million per year for a 100 MW contracted site is attainable only through NCP capping, and its realization requires curtailed energy E ≥ 15 MW × (hours with uncapped demand above 85 MW). Reported as a deterministic consequence, not tested statistically.

### H3 — Information attainability (Q3)

- *Estimand:* α_r(v, a) = expected net private value of the best feasible forecast policy ÷ perfect-foresight net value under identical constraints, for archetype a and compute value v, for non-covered loads under rule r ∈ {4CP, 12CP}.
- *Prediction:* α_12 < α_4, with the shortfall concentrated in shoulder months (March, April, October, November), where the gap between the monthly peak and the k-th highest window is smallest and forecast skill lowest.
- *Comparison:* paired difference Δα = α_12 − α_4 on common forecast vintages, with a block bootstrap over billing months (blocks = calendar months within a year, resampled by year).
- *Decision:* supported if the 90 % bootstrap interval of Δα lies below −0.05 for at least two of the three prespecified compute values (v ∈ {$100, $1,000, $5,000}/MWh), evaluated with the interruptible operating constraints of archetype A4 and v treated as a free parameter. Contradicted if the interval lies above 0 for at least two. Otherwise inconclusive.
- *Non-identifiability:* forecast policies use public information only. Proprietary operator forecasts may be better, so α is a lower bound on attainability for sophisticated operators. That limitation is stated wherever α is reported.

### H4 — Redistribution of flexible curtailment across months (Q4, Q5)

- *Estimand:* for a non-covered flexible load with a fixed annual curtailment-hour budget H̄ and the optimal forecast policy, (a) the share of curtailment hours outside June–September, and (b) the ratio ψ = E[reduction at summer monthly peaks under 12CP] / E[reduction under 4CP].
- *Prediction:* the share in (a) exceeds 40 % and ψ < 0.8 (summer relief falls), consistent in direction with overview H4.
- *Decision:* supported if both hold in the median across budgets H̄ ∈ {20, 50, 100, 200} h and archetypes. Contradicted if ψ ≥ 1.0 for the median configuration. Otherwise inconclusive.

### H5 — Endogenous displacement of recomputed peaks (Q5)

- *Estimand:* γ_m(D) = (reduction in recomputed monthly window maximum) ÷ (aggregate MW curtailed in the originally identified peak window), for aggregate flexible capacity D ∈ {1, 2, 5, 10, 20} GW, under decentralized forecast policies, and the load-duration-curve bound γ*_m(D) from P7.
- *Prediction:* γ_m decreases in D; at D = 5 GW, mean γ over shoulder months is below the mean over summer months, and both are below 0.7.
- *Decision:* supported if the shoulder-minus-summer difference is negative with a 90 % interval excluding zero (block bootstrap over years) and the 0.7 bound holds. Contradicted if the difference is positive with an interval excluding zero.
- *Validation:* simulated γ must never exceed γ* (exact check). Any violation is a model error, not a finding.

### H6 — Alignment with grid stress (Q6)

- *Estimand:* the alignment index A_r(s) = (share of incentive-induced curtailed MWh falling in stress intervals defined by indicator s) ÷ (share of all intervals that are stress intervals), computed for each stress indicator separately (net-load top-percentile intervals, ORDC price-adder-positive intervals, real-time prices above $1,000/MWh, ERCOT emergency or Watch periods, gross-load top-percentile intervals).
- *H6a prediction:* for both 4CP and 12CP, A with respect to gross-load intervals exceeds A with respect to net-load and scarcity intervals.
- *H6b (two-sided, exploratory with prespecified reporting):* the sign of A_12 − A_4 with respect to scarcity indicators is not predicted. Adding winter months raises overlap with cold-weather stress; adding shoulder months adds intervals with little stress.
- *H6c (covered loads):* the alignment of NCP-capping curtailment by covered loads (E-NCP) is reported for each indicator. No direction is predicted: cooling-driven facility peaks may coincide with hot-afternoon gross-load peaks.
- *Decision (H6a):* supported if the paired difference is positive with a 90 % interval excluding zero for at least three of the four non-gross stress indicators (net load, reserve adder, price, emergency operations; temperature extremes are reported but not counted). *Reporting (H6b):* point estimate and interval for each indicator; no directional claim unless the interval excludes zero for every indicator.

### H7 — Incidence (Q7)

- *H7a (proposition P5 and P4 accounting).* Exact reconciliation: allocations sum to TCOS to within $1 per rate period. Checked as an identity.
- *H7b (descriptive estimate).* *Estimand:* the change in the share of TCOS borne by (i) a flat 100 MW load, (ii) aggregated summer-peaking load (proxy: ERCOT load minus large-load and transmission-voltage class estimates), (iii) covered large loads under LLMBD scenarios, from 4CP to 12CP with and without LLMBD, with no behavioral response, then with modeled response. *Prediction:* the share borne by high-load-factor load rises under 12CP, and LLMBD floors lower the rate for non-covered customers. *Decision:* magnitudes reported with partial-identification bounds where class-level determinants are unobserved. A directional claim is made only when the bounds exclude zero.

### H8 — Tariff design under equal revenue recovery (Q8)

- *Estimand:* for each design in the prespecified set (`EXPERIMENTS.md` E16: 4CP, 12CP, 12CP+LLMBD as adopted, 12CP with net-load peaks, stress-weighted allocation, LLMBD with a curtailable-capacity carve-out, LLMBD at 100 % of CPD), a vector of outcomes: attainable private value per MW of flexible capacity, stress-aligned recomputed-peak reduction, flat-load charge, and residual-class charge.
- *Prediction:* exploratory. *Prespecified criterion:* a design is reported as robustly dominating another only if it is weakly better on all outcomes and strictly better on at least one in at least 80 % of uncertainty draws. No single "optimal" design is declared. Pareto frontiers are reported conditional on stated normative weights.

### Interpretation rules

- A contradicted hypothesis is reported with the same prominence as a supported one.
- An inconclusive result is reported with the interval that prevented a conclusion and the data or model resolution that would be needed to resolve it.
- Exploratory analyses added after confirmatory results are labeled as such in all outputs (`EXPERIMENTS.md` §1 versioning rule).

---

## 5. Integrated research components

Eight components produce the evidence for H1–H8. Each is specified with the same fields. Equations are referenced by section of `MATHEMATICAL_FRAMEWORK.md` (MF §x); data products by identifier in `DATA_CONTRACTS.md` (DS-xx); experiments by `EXPERIMENTS.md` identifier (Exx).

### Component A — Regulatory tariff and billing engine (`cpalloc`)

**Purpose.** A versioned, clause-traceable implementation of peak selection, billing determinants, minimum billing demands, revenue-requirement allocation and retail pass-through, reusable for other CP systems.

**Inputs.** Rule specification (YAML validated against `RuleSpec` schema); system demand series (15-minute, UTC-indexed); customer or DSP demand series; TCOS; contracted demands and eligibility attributes.

**Outputs.** `PeakSet` (selected intervals or windows, with tie diagnostics); `Determinant` per customer (4CP, 12CP, NCP, LLMBD components and the binding term); `Allocation` (rate, charges, reconciliation residual); `IncentiveDensity` series; TCRF class charges.

**Methods and equations.** Peak selection with rule-defined interval alignment, rolling-window step, month scope and exclusions (MF §2.1). Determinants as means over selected windows (MF §2.2). LLMBD as a maximum over terms with applicability predicates (MF §2.3). Rate as TCOS over the sum of DSP billing demands including LLMBD adjustments (MF §2.4). TCRF per §25.193(d) (MF §2.5). Incentive density by automatic differentiation of the piecewise-linear charge function, cross-checked by finite differences (MF §3).

**Assumptions requiring explicit configuration.** (i) Month assignment of a window that straddles midnight on the last day of a month (default: month of window start; alternative: exclude straddling windows). (ii) NCP metering resolution ρ ∈ {15, 30, 60} min (default 15). (iii) Tie-breaking (default: earliest window; all tied windows reported). (iv) For 4CP, the pre-reform §25.192 definition (15-minute interval, June–September, average of four). Each choice carries a `source` or `interpretation` field in the rule specification.

**Data.** Rule texts (`REGULATORY_REGISTER.md` R-01 to R-12); official ERCOT 4CP reports and DSP 4CP calculations (DS-01, DS-02); PUCT wholesale transmission charge determinations (DS-03).

**Dependencies.** Python ≥ 3.11, NumPy, pandas, PyArrow, pydantic v2, PyYAML; Hypothesis for property tests.

**Validation.** (1) Rule-to-code crosswalk: every field of the rule specification is linked to a clause or flagged as an interpretation. (2) Arithmetic: ERCOT 4CP average reproduced from the four published interval values. DSP 4CP averages are reproduced from DSP interval values in DS-02. (3) Rate: for each published determination, the postage-stamp rate equals the sum of TSP access fees, and each TSP access fee equals that TSP's TCOS divided by the ERCOT 4CP of the vintage used in its own rate proceeding, within the fee's rounding. TCOS ÷ current ERCOT 4CP is reported with its residual against the postage-stamp rate and is not forced to match. (4) Property tests (≥ 10⁴ generated cases each): monotonicity of determinants in demand at selected intervals; conservation Σ charges = TCOS; floor dominance LLMBD ≥ each term; P2 under ρ ≤ 30 min; invariance to relabeling of customers; deterministic tie handling; DST-safe interval counts (92/100/96 intervals on transition days).

**Metrics.** Absolute and relative reproduction error; reconciliation residual; property-test violation count.

**Uncertainty.** Deterministic given inputs; interpretive uncertainty carried as alternative rule specifications (E05).

**Convergence.** Not applicable (closed form). Floating-point: all monetary sums in float64 with compensated summation; reconciliation tolerance $1 per rate period on TCOS of order 10¹⁰.

**Limiting cases.** Constant load (H1a); zero demand at all peaks; demand only at peaks; floor exactly equal to determinant; N = 1; single customer (pays TCOS).

**Interfaces.** `cpalloc.rules.load(path) -> RuleSpec`; `cpalloc.peaks.select(system: Series, rule) -> PeakSet`; `cpalloc.determinants.compute(load, peaks, rule, attrs) -> Determinant`; `cpalloc.allocate(determinants, tcos, rule) -> Allocation`; `cpalloc.incentive.density(load, peaks_or_probabilities, rule, rate) -> Series` (signatures in §11).

**Resources.** O(T) per series for peak selection (T ≈ 35,040 per year); memory < 50 MB for a 16-year system series.

**Failure modes and fallbacks.** An unverifiable clause is encoded as two or more alternative specifications and its consequence quantified. A published rate that cannot be reproduced is recorded as a discrepancy with the unexplained residual; the engine is not tuned to match.

**Acceptance criteria.** 100 % of rule fields traced; official 4CP averages reproduced exactly from published inputs (difference ≤ published rounding); published rates reproduced within ±$0.01/kW-yr or within the stated rounding of the source; zero property-test violations; reconciliation residual ≤ $1.

### Component B — Historical peak reconstruction and grid-event characterization

**Purpose.** An auditable catalog of official 4CP intervals and counterfactual 12CP windows over the longest comparable record, with explicit identification uncertainty, peak-separation statistics and independent stress indicators.

**Inputs.** Official 4CP intervals and loads (DS-01: ERCOT 1996–2020 archive and annual 4CP reports; DS-02: DSP 4CP calculations); hourly native load by weather zone (DS-04); 15-minute generation by fuel including storage and DC-tie entries (DS-05); wind and solar actuals (DS-06); real-time settlement point prices and price adders (DS-07, DS-08); ERCOT operating notices and emergency events (DS-09); ERCOT monthly operations reports giving the 15-minute monthly maximum and its interval (DS-10); NOAA hourly station observations (DS-11).

**Outputs.** `EventCatalog` records (one per rule-month) with the selected interval or window, MW value, identification probability, near-peak set, separation statistics and stress flags; `StressSeries` (each indicator separately); proxy-error model; discrepancy report.

**Methods.**

1. *Sub-hourly system demand proxy.* No public product with settlement-quality 15-minute ERCOT system demand over the full sample has been verified. Protocols §9.17.1 defines the official coincident-peak quantity as a generation-based balance (R-15), so the proxy is that balance computed from public data: L̂_t = G_t − X_t − S_t, where G_t is 15-minute generation from the fuel-mix report, S_t wholesale storage load from the same report and X_t net DC-tie exports from EIA-930 hourly interchange. It has no fitted parameters where X_t exists (July 2015 onward). For months without X_t, L̂_t = a_m + (1 − λ_m)(G_t − S_t), with (a_m, λ_m) calibrated so that hourly means match the settlement-based hourly native-load archive (MF §4.1); those months form a separate, flagged sample. If ERCOT publishes or archives a 15-minute system-demand product over the sample, it replaces the proxy after passing the same benchmarks. Acquisition verification enumerates candidate products first (`DATA_CONTRACTS.md` §2).
2. *Identification uncertainty.* Calibration residuals define a heteroskedastic AR(1) proxy-error model at 15-minute resolution. 2,000 Monte Carlo draws of L_t = L̂_t + ε_t give, for each month, the probability that each window is the maximum. A window is "identified" if its probability is ≥ 0.9.
3. *Separation and stability.* For each month: g_k = L̄*_m − L̄_(k) for the k-th highest window on a distinct day (k = 2, 3, 5, 10); the count of distinct days within 1 %, 2 % and 3 % of the peak; the minimal uniform perturbation δ_m that changes the argmax.
4. *Overlap.* For each summer month, whether the 12CP window contains the 4CP interval; the count of 12CP windows outside June–September by year.
5. *Stress indicators* (each reported separately; none combined into an index): S_gross (gross-load top 1 % intervals per year); S_net (net load L − wind − solar, top 1 %); S_adder (real-time reserve or reliability price adder > 0); S_price (hub-average real-time price ≥ $1,000/MWh); S_emerg (intervals within ERCOT EEA, Watch or conservation-appeal periods compiled from notices); S_temp (population-weighted temperature beyond the 2nd or 98th percentile of the month). Demand magnitude is never labeled a reliability outcome.
6. *Response contamination.* Historical demand already contains 4CP responses. ERCOT's published estimates of reductions on peak days (e.g., about 1,501 MW of 4CP reduction and 3,151 MW of crypto-mining reduction on 18 August 2025) define add-back bounds used by Components F and G.

**Validation.** Every official 4CP interval 2011–2026 is compared with the proxy-identified interval. Every unmatched case is listed with its proxy probability, the gap between the official and proxy maxima, and the candidate explanation (proxy error, settlement versus operational demand, tie, data gap). ERCOT monthly operations reports (15-minute basis) provide an independent benchmark for monthly maxima and their timing in all months. Reconstructed hourly sums are compared with the native-load archive on held-out months not used for λ calibration.

**Metrics.** Interval-match rate; MW error at official intervals; monthly-maximum timing error (intervals); calibration residual RMSE; fraction of months with identification probability ≥ 0.9.

**Uncertainty.** Proxy error (Monte Carlo); revisions (vintage recorded per file); missing intervals (months with > 0.5 % missing intervals, or any missing interval within 2 % of the running maximum, are flagged ineligible for peak identification).

**Convergence.** Monte Carlo identification probabilities: standard error < 0.01 at 2,000 draws, verified by doubling to 4,000 on a 10 % sample of months.

**Limiting cases.** With zero proxy error the identification probability is 1 for the argmax. Under a constant-offset error identification is unchanged (test).

**Interfaces.** `cpflex.events.build_catalog(system, rules, stress, config) -> EventCatalog`; Parquet outputs under `data/processed/events/`.

**Resources.** 16 years × 35,040 intervals ≈ 5.6 × 10⁵ rows per series; Monte Carlo 2,000 × 192 months × 2,976 windows ≈ 1.1 × 10⁹ comparisons, vectorized per month (≈ 2 min on two cores).

**Failure modes and fallbacks.** If the proxy matches fewer than 80 % of official 4CP intervals, confirmatory 12CP claims are restricted to months with identification probability ≥ 0.9 and to hourly-resolution analyses, and the restriction is stated in every output. If DC-tie or storage series are unavailable for early years, the sample starts where they exist (storage is negligible before 2020 and recorded as zero with a flag).

**Acceptance criteria.** Official 4CP interval match ≥ 90 % within ±1 interval and ≥ 75 % exact over the sample, with every miss explained or listed as unexplained; median absolute MW error at official intervals ≤ 0.5 % of peak; monthly-maximum timing agreement with DS-10 within ±1 interval in ≥ 85 % of months where DS-10 is available.

### Component C — Operational peak forecasting and information constraints

**Purpose.** A genuine ex ante decision environment that estimates, for each interval or window, the probability that it will determine the billing peak, using only information available at decision time.

**Inputs.** As-issued ERCOT day-ahead demand forecasts reported to EIA-930 (DS-12, hourly, from July 2015); ERCOT seven-day load forecast archives where accessible (DS-13); day-ahead market prices (DS-14, published day-ahead); observed demand up to the decision time; NOAA observations up to the decision time; calendar.

**Outputs.** `ForecastIssue` records (issue time, target interval, quantiles); `PeakProbability` records (issue time, window, Pr(final peak)); evaluation tables; reliability diagrams.

**Decision timing.** Decision time s for operating day D defaults to 09:00 Central Prevailing Time on D, at which point EIA-930's day-ahead forecast for D has been published (EIA states availability after 08:30 Eastern). Lead times to afternoon peaks are therefore ≥ 5 hours. A day-ahead decision variant (s = 15:00 CPT on D−1) uses only information available then: the ERCOT forecast archive if accessible, otherwise the pseudo-real-time models. Curtailment response time is an archetype parameter (§D).

**Models** (in order of complexity; the simplest model that is not significantly worse on economic value is preferred):

- M0 climatology: peak-window frequencies by month, hour and day type, conditioned on the running monthly maximum.
- M1 alert rule: curtail if the forecast exceeds a threshold relative to the running maximum (the overview's rule), with thresholds as policy parameters.
- M2 probabilistic forecast-error model: quantile regression of realized demand on forecast, hour, month and forecast level, giving conditional error distributions. Remaining-month scenarios come from a block bootstrap of historical daily forecast-error and load-shape trajectories from the same month and weather regime. The probability of being the final maximum is a Monte Carlo estimate over scenarios (MF §5).
- M3 gradient-boosted quantile model (LightGBM, CPU) of the daily peak using forecast, recent observed load and temperature features available at s, feeding M2's scenario machinery.

**Evaluation.** Rolling-origin by billing year: fit on years before y, test on year y, for y = 2018–2026. Hyperparameters are tuned only on years before the test year. Metrics: daily-peak MAPE; pinball loss and CRPS for quantiles; Brier and logarithmic scores for "this window is the monthly peak" and "this day contains the monthly peak", with reliability diagrams; recall of official peaks at fixed alert budgets; false alarms per captured peak; curtailment hours per captured peak; economic value via Component E. Uncertainty: block bootstrap with billing months as blocks resampled within years; the effective number of independent events is the number of billing months (≈ 36 for 4CP and ≈ 96 for 12CP over 2018–2026), not the number of intervals.

**Leakage controls.** Every feature carries `available_at`. A test asserts `available_at ≤ s` for every row used in a decision. Revised demand data are never used as features for decisions dated before the revision. Realized monthly maxima are never inputs.

**Limiting cases.** Perfect forecast (probability 1 at the true peak, attainability 1); uninformative forecast (uniform over candidate windows).

**Failure modes and fallbacks.** If EIA-930 forecast vintages contain revisions, the as-first-published values are reconstructed from the archived six-month files with the earliest retrieval and the residual uncertainty documented. If no model beats M0 on Brier score in out-of-sample years, that negative result is reported and Component E uses M0 and M1 only. If DS-13 is inaccessible, the day-ahead variant uses M2/M3 with weather observations only and is labeled pseudo-real-time.

**Acceptance criteria.** Zero leakage-test failures; reliability-diagram calibration slope within [0.8, 1.2] for M2/M3 peak probabilities in pooled out-of-sample data, or the miscalibration is reported and recalibrated by isotonic regression fitted only on prior years; Brier skill relative to M0 reported with a bootstrap interval for every month class.

### Component D — Data center demand, workload flexibility and operational economics

**Purpose.** Physically and operationally consistent archetypes spanning the space of large computing loads, parameterized continuously and bounded by public evidence.

**Facility model.** P_fac,t = PUE(T_t)·[P_idle + (P_max − P_idle)·u_t] + P_aux, with PUE(T) = PUE₀ + β·(T − T₀)⁺ (MF §6.1). Facility demand is capped by CPD. Units: MW; energy MWh.

**Archetypes** (each a point or region in parameter space θ = (CPD, load factor, flexible share φ, maximum depth δ, ramp limit, maximum episode h_max, deadline T_d, rebound factor κ, restart overhead, v, covered status)):

| ID | Archetype | Flexibility mechanism | Backlog | Indicative v range (scenario, USD/MWh) |
|---|---|---|---|---|
| A0 | Inflexible, load factor 0.95 (overview) | none | — | — |
| A1 | Latency-sensitive inference | geographic or quality-of-service degradation only; φ ≤ 0.10 | none | 1,000–20,000 |
| A2 | AI training | checkpoint-pause, restart overhead, φ ≤ 0.8 | yes (job deadlines) | 200–5,000 |
| A3 | Batch or HPC | deferral within T_d ∈ {6, 24, 72} h | yes | 100–2,000 |
| A4 | Interruptible proof-of-work mining | instant curtailment, φ ≤ 0.95 | none | 20–150 (ERCOT observes price-sensitive mining loads responding above roughly $70–88/MWh) |
| A5 | Partially flexible mixed site (overview) | fixed share shed on alert | optional | 200–2,000 |
| PF | Perfect-foresight benchmark of any archetype | as base archetype | as base | as base |

The value ranges are scenario inputs spanning orders of magnitude, not estimates of industry prices. Two public anchors bound them: ERCOT's observation of mining-load price response (DS-15) and the developer-reported median voluntary curtailment price of about $1,500/MWh in ERCOT's December 2026 survey (DS-18). They are swept in every experiment and never narrowed to produce a conclusion. Covered status (§2.1) is assigned per scenario: existing loads (energized before 8 October 2026) face 12CP; new or expanded loads ≥ 75 MW face the LLMBD.

**Workload model.** For deferrable archetypes, a time-indexed balance q_{t+1} = q_t + a_t − c_t with 0 ≤ c_t ≤ c_max, completion deadlines enforced by cumulative constraints Σ_{τ≤t} c_τ ≥ Σ_{τ≤t−T_d} a_τ, and energy per unit work e_w (MF §6.2). Training adds restart overhead energy and minimum pause duration. Rebound is the deferred work completed later, charged at its own interval prices and peak exposure.

**Use of public traces.** Google cluster-usage traces (2019), Alibaba GPU cluster traces (2020, 2023), Microsoft Azure public datasets (VM and LLM-inference traces) and the MIT Supercloud dataset are candidate sources (licenses and access verified at acquisition, `DATA_CONTRACTS.md` DS-20 to DS-23). They are used only for quantities they support: utilization variability, diurnal and weekly patterns, job-duration and arrival distributions, and (MIT Supercloud) GPU power-to-utilization relationships. No trace is treated as facility MW or as economic value.

**Validation.** Face and constraint validity: energy conservation in every schedule (Σ curtailed + Σ rebound − overhead accounted exactly); utilization and load-factor ranges compared with ERCOT's December 2026 data center report (about 45 % of large loads expecting ≥ 90 % utilization in 2032; energized large loads drawing 44–54 % of approved capacity) and with published facility studies registered in `LITERATURE_AND_BENCHMARKS.md`. This is constraint and literature consistency, not empirical identification of facility behavior, and it is labeled as such.

**Baseline accounting.** Existing flexible loads are already in historical system demand; their modeled response replaces, not adds to, the historical path (add-back bounds from Component B). New loads are added to the system path. Each scenario carries a `baseline_mode` field.

**Acceptance criteria.** Conservation residual ≤ 10⁻⁶ MWh per site-year; zero constraint violations in 10⁴ randomized schedules; all parameter ranges sourced or labeled as scenario.

### Component E — Joint tariff-aware operating decisions and value of flexibility

**Purpose.** Compute privately optimal or rule-based operating decisions under each tariff, contract and information set, and the resulting value of flexibility.

**Policies.** E-NR (no response, negative control); E-TH (threshold alert, overview-comparable); E-MY (myopic rule of P6); E-RH (receding-horizon scenario LP/MILP over the remaining billing month, re-solved at each decision time with Component C scenarios); E-PF (perfect foresight on the realized path, an unattainable benchmark); E-NCP (own-peak capping for covered loads).

**Objective** (MF §7). Minimize expected transmission charge + energy expenditure + computing opportunity cost + penalties − eligible program payments over the billing horizon, subject to workload, ramp, episode and capacity constraints. Transmission terms by rule: CP rules use scenario-weighted window means (linear); NCP uses an epigraph variable z ≥ l_t; LLMBD uses b ≥ 0.85·CPD, b ≥ z, b ≥ d¹². Net-benefit identity: gross transmission savings + avoided energy expenditure + incremental payments − computing and other incremental costs, with rebound energy charged at its own prices. Program payments and avoided costs are never double-counted (a test asserts each dollar flow appears once in the ledger).

**Energy-price exposure scenarios.** Full real-time exposure (load-zone settlement point price); day-ahead fixed-price hedge (no short-run exposure); partial indexation share φ_p ∈ {0.25, 0.5}. Decisions may use day-ahead prices (published before the operating day). Realized real-time prices are used only to evaluate outcomes ex post.

**Program scenarios.** The large-load demand management service (PURA §39.170(b)) is represented only as a labeled hypothetical with availability payment and 24-hour-notice deployments. Because the statute excludes loads that curtail in response to wholesale prices, participation is modeled as mutually exclusive with price-responsive curtailment.

**Solvers.** HiGHS (via `highspy`) for LP and MILP; primal and dual feasibility tolerance 10⁻⁷; MIP relative gap 10⁻⁴; every solve logs status, objective, bound, iterations and wall time. Infeasible or non-optimal solves are never silently accepted.

**Outputs.** Per site-year and scenario: billing determinant and binding term, charges, net cost, curtailed and deferred MWh, rebound, alerts, peaks captured, H (curtailment hours per determinant MW), v*, regret relative to E-PF, conditional value-at-risk at 95 % of annual net cost.

**Validation.** E-RH without inter-temporal constraints reproduces E-MY's closed form (P6) to 10⁻⁶ relative. Exhaustive enumeration over all curtailment subsets for problems with ≤ 20 intervals matches MILP optima exactly. Limiting cases: zero flexibility gives E-NR; v → ∞ gives no curtailment; v → 0 with full exposure gives curtailment at every positive-incentive interval; known peaks give E-PF; constant price; flat load; floor binding and nonbinding; deferral versus loss.

**Acceptance criteria.** 100 % of solves optimal within tolerance or explicitly reported; P6 and enumeration benchmarks pass; ledger tests pass; every reported v* accompanied by H and ΔB.

### Component F — Aggregation, endogenous peak displacement and grid alignment

**Purpose.** Determine how aggregate flexible response changes the system path, the recomputed billing peaks, and the coincidence of reductions with stress.

**Regimes.** (1) Price-taking: a single facility cannot move the peak (validated by checking argmax invariance to its response). (2) Large participation: aggregate response D ∈ {1, 2, 5, 10, 20} GW of flexible capacity, mixes of archetypes, and a share of covered loads that do not respond to CP but add demand.

**Baselines.** B0: historical proxy path unchanged. B1: historical path plus add-back of ERCOT-reported peak-day reductions with an assumed temporal shape. B2: upper add-back bound. New-load scenarios add archetype demand. All three baselines are reported; no conclusion depends on B1 alone.

**Methods.** (i) Decentralized open-loop: agents act on the public forecast ignoring others; peaks recomputed after response. (ii) Response-aware fixed point: forecasts include the expected aggregate response, iterated with damping λ ∈ (0, 1] until the sup-norm change in expected response is < 1 MW, up to 200 iterations, from five initializations; non-convergence, cycles and multiple fixed points are reported as outcomes (MF §8). (iii) Centralized benchmark: a monthly min–max LP with the same aggregate flexibility, giving the attainable upper bound and the P7 load-duration-curve bound γ*. (iv) Revenue-neutral rate feedback: R recomputed from response-adjusted determinants and iterated.

**Outputs.** γ_m(D); timing and size of rebound peaks; share of reduction in each stress indicator; alignment index A_r(s); rate feedback.

**Limitations stated with every output.** Wholesale prices are held at historical values (partial equilibrium). For large D this is an approximation; E12 bounds it with a supply-curve sensitivity using an empirically fitted price–net-load relation, labeled as a sensitivity, not a market model. No output is interpreted as avoided unserved energy, nodal congestion relief or avoided transmission investment.

**Validation.** Energy conservation at the aggregate level; γ ≤ γ* exactly; recomputed peaks verified by brute-force argmax; convergence diagnostics logged.

**Acceptance criteria.** Zero γ > γ* violations; fixed-point status reported for 100 % of runs; results reported for all three baselines.

### Component G — Revenue reconciliation, cost incidence and welfare accounting

**Purpose.** Determine who pays under each rule and scenario, and which changes are transfers.

**Levels.** ERCOT-wide (exact); DSPs (exact for 4CP from DS-02; for 12CP, DSP demand at 12CP windows is unobserved, so DSP shares are bounded by apportioning weather-zone demand with 4CP DSP shares and by alternative apportionments, giving a partial-identification interval); IOU rate classes (TCRF class allocators from public tariffs; 12CP class allocators are scenario inputs until IOU filings under §25.193(j) exist); archetype customers (exact within the model).

**Accounting identities** (MF §9). Σ allocations = TCOS; LLMBD adjustments enter the denominator; credits under §25.193(e) and §25.192(k) applied where modeled. A test fails if any identity is violated by more than $1.

**Classification.** Private charge changes; changes in other customers' allocations; energy expenditure changes (transfers between buyers and sellers); computing opportunity cost (private resource cost); energy resource cost under the partial-equilibrium approximation; stress-coincident reductions (reported in MWh by indicator, not monetized unless a stated valuation is applied in a labeled sensitivity); investment effects (not identified). A total welfare number is reported only within the stated boundary and never adds transfers to resource effects.

**Acceptance criteria.** Identities hold; every incidence number carries its level and identification status (exact, bounded or scenario).

### Component H — Mechanism analysis and tariff design experiments

**Purpose.** Convert the ERCOT results into general relationships and evaluate alternative designs under equal revenue recovery.

**Methods.** (i) Regime maps over load factor, CPD/NCP ratio, flexible share, information quality and v for private incentive and alignment, using the propositions as analytical scaffolding (MF §10). (ii) An attainability relation: α regressed on month-level peak-separation statistics (g₂, g₅, near-peak day counts) and forecast skill, with leave-one-year-out cross-validation; this is a predictive description, not a structural law. (iii) Synthetic rule variation on ERCOT data: N ∈ {1, 4, 5, 12, 24}, interval lengths 15/30/60 min, net-load peaks, stress-weighted allocation, LLMBD variants (100 % and 85 % of CPD; with a curtailable-capacity carve-out of the kind requested in comments and rejected in the order; ratcheted floors). All labeled hypothetical. (iv) Pareto frontiers across the outcome vector of H8 with the dominance criterion stated there.

**Acceptance criteria.** Every design held to equal revenue (residual ≤ $1); every frontier reported with its uncertainty draws; no design described as recommended without the normative weights that select it.

---

## 6. Scientific dependency graph and integration

```mermaid
flowchart TD
  R[Regulatory register and rule specs] --> A[Component A: cpalloc]
  D1[Official 4CP reports, DSP 4CP] --> A
  D2[System demand, generation, prices, weather, notices] --> B[Component B: event catalog and stress]
  A --> B
  D3[As-issued forecasts, DA prices] --> C[Component C: peak probabilities]
  B --> C
  D4[Literature bounds, public traces] --> Dm[Component D: archetypes and workloads]
  A --> E[Component E: decisions]
  C --> E
  Dm --> E
  E --> F[Component F: aggregation and displacement]
  B --> F
  A --> F
  F --> G[Component G: incidence and welfare]
  A --> G
  E --> G
  B --> H[Component H: mechanisms and designs]
  C --> H
  E --> H
  F --> H
  G --> H
  H --> M[Manuscripts, technical note, policy materials]
```

```mermaid
flowchart LR
  raw[(raw: immutable downloads + manifest)] --> interim[(interim: parsed, typed, UTC)]
  interim --> processed[(processed: harmonized series, event catalog, stress)]
  processed --> model[(model-ready: scenario panels, forecast issues)]
  model --> results[(results: per-experiment Parquet + JSON metadata)]
  results --> figs[figures and tables]
```

**Interfaces and units.** All time series are indexed by interval start in UTC (`timestamp_utc`, ns precision) with a derived local market-clock label (`America/Chicago`, with explicit `is_dst` and repeated-hour flag). Power in MW (float64), energy in MWh, money in nominal USD of the stated year with a `usd_year` field, rates in USD/(kW·yr). Every record carries `scenario_id`, `rule_id`, `source_id` and `data_vintage` (DATA_CONTRACTS §3).

**Paired counterfactual discipline.** A scenario is the tuple (rule, archetype parameters, contract, information set, baseline, aggregate mix, random seed). Changing the rule changes only the rule component. System paths, prices, weather, forecasts and random streams are shared across rules through common random numbers (seeded per (year, month, replicate)). A configuration test fails if any non-rule input hash differs between paired runs.

**What integration adds.** A static calculator gives charges under fixed behavior. A forecasting benchmark gives skill without value. A policy essay gives arguments without magnitudes. The integrated design links the rule (A) to the information that determines attainable value (C), to the workloads that determine cost (D, E), to the recomputed system outcome (F), and to who pays (G). That chain is what allows the program to distinguish a rule that reduces charges from one that reduces stress.

---

## 7. Data architecture, legal provenance and data contracts

The complete registry and schemas are in `DATA_CONTRACTS.md` and `specs/schemas/records.yaml`. The governing rules:

- **Layers.** `data/raw/` (immutable downloads, never edited, each with SHA-256, retrieval timestamp, source URL and HTTP metadata in `data/raw/MANIFEST.jsonl`); `data/interim/` (parsed and typed, native timestamps preserved alongside UTC); `data/processed/` (harmonized series, event catalog, stress series); `data/model/` (scenario panels, forecast issues); `results/` (experiment outputs with JSON sidecars recording configuration hash, code version, input hashes, seeds and solver settings).
- **Provenance classes.** Every record carries `provenance_class` ∈ {`official_observation`, `official_revised`, `official_publication`, `published_estimate`, `literature_bound`, `scenario_input`, `simulated_outcome`, `derived_estimate`}. Figures and tables display the class in captions or legends; a test fails if a `simulated_outcome` series is plotted without a "modeled" label.
- **Time.** UTC storage; local labels computed with `zoneinfo`; interval-ending source conventions (ERCOT "hour ending", "interval ending") converted to interval-start with the conversion recorded; the repeated autumn hour and the missing spring hour handled by explicit flags and tested (92, 100 and 96 intervals on transition days in local time).
- **Money.** Nominal USD with `usd_year`. Real comparisons use the BLS CPI-U (series CUUR0000SA0) with the base year stated in each table. Rates are never inflation-adjusted silently.
- **Missingness.** No imputation of candidate peak intervals. Months failing the completeness rule (Component B) are ineligible for peak identification and reported. Forecast issues missing at decision time are treated as unavailable (the policy falls back to M0), never back-filled.
- **Licensing.** ERCOT data are used under ERCOT's website terms of use. EIA and NOAA data are U.S. federal works. PUCT filings are public records. Raw files are redistributed only where terms permit. Otherwise the release contains acquisition scripts with checksums of expected files and permitted derived data (event catalog, aggregated statistics).
- **Regeneration.** `make data` (or `snakemake data`) re-acquires all sources, verifies checksums, and halts with a diff report if an upstream file changed. Changed vintages produce a new `data_vintage` rather than overwriting.

---

## 8. Validation, benchmarking and independent evidence

Named benchmarks, identifiers and acceptance thresholds are registered in `LITERATURE_AND_BENCHMARKS.md` §3. Validation is layered; passing a lower layer never counts as validating a higher one.

| Level | What is validated | Independent evidence | Metric and threshold | Status label in outputs |
|---|---|---|---|---|
| 1 | Rule-to-code correspondence | Adopted order text (Item 89); pre-reform §25.192; §25.194 | 100 % of rule fields traced or flagged | verified rule |
| 2 | Algebra and units | Dimensional analysis; exact identities | Exact (≤ 1e-12 relative) | verified arithmetic |
| 3 | Historical peak extraction | ERCOT annual 4CP reports; 1996–2020 4CP archive; DSP 4CP calculations | Component B criteria | benchmarked reconstruction |
| 4 | Cross-product reconciliation | Hourly native-load archive vs 15-minute proxy; EIA-930 hourly demand; ERCOT monthly operations reports | Hourly RMSE ≤ 1 % of mean load on held-out months; monthly-max timing ± 1 interval in ≥ 85 % of months | reconciled data |
| 5 | Forecast performance | Realized demand in held-out years | Component C criteria | out-of-sample evaluation |
| 6 | Workload and facility credibility | Public traces, ERCOT data center report, published facility studies | Constraint satisfaction; ranges within sourced bounds | constraint-valid scenario |
| 7 | Decision correctness | Closed form P6; exhaustive enumeration | Exact match within solver tolerance | verified optimizer |
| 8 | Solver stability | Re-solves with perturbed tolerances and alternative formulations | Objective change ≤ 10⁻⁵ relative | verified numerics |
| 9 | Aggregate consistency | Brute-force recomputed peaks; P7 bound | Zero violations | verified aggregation |
| 10 | Revenue and incidence | Accounting identities; published TCOS and rate determinations | Residual ≤ $1; rate reproduction per Component A | verified accounting |
| 11 | Robustness | Years, seasons, weather extremes, archetypes, structural alternatives | Conclusions stated only if invariant in sign across the prespecified robustness set (E15) | robust / not robust |
| 12 | Integrated counterfactual | Historical CP-response magnitudes: ERCOT DR reports (e.g., up to ≈ 4,949 MW of 4CP-targeted reduction in summer 2024), Zarnikau and Thal (2013) response shares and durations | Modeled 4CP response of the calibrated existing-flexible-load fleet under E-TH reproduces the order of magnitude and timing (hour ending 16–18) of published reductions; reported as a plausibility check, not identification | plausibility-checked counterfactual |

Level 12 is the strongest evidence available without facility data. It constrains the scale and timing of modeled 4CP behavior. It cannot validate 12CP or LLMBD behavior, which have not been observed. Every counterfactual output is labeled accordingly.

---

## 9. Statistical methodology, econometrics and uncertainty quantification

### 9.1 Methods and their purposes

| Method | Purpose | Unit of analysis | Key assumptions and diagnostics |
|---|---|---|---|
| Rolling-origin evaluation | Forecast and policy skill | Billing year | Stationarity within training windows; report skill by year to expose drift |
| Moving-block and year-cluster bootstrap | Intervals for event-based metrics (α, γ, A, Brier) | Billing month blocks resampled by year | Dependence within months; block length chosen by the Politis–White rule on daily peak series, checked by sensitivity to ±50 % block length |
| Quantile regression (statsmodels) and LightGBM quantile models | Forecast-error distributions | Interval or day | Crossing quantiles repaired by rearrangement; calibration checked by PIT histograms |
| Isotonic recalibration | Calibrate peak probabilities | Window-level probabilities | Fitted only on prior years |
| Monte Carlo with common random numbers | Proxy error, forecast scenarios, parameter uncertainty | Scenario replicate | Seed hierarchy (year, month, replicate); Monte Carlo standard error reported for each estimate |
| Quasi-Monte Carlo (Sobol sequences, `scipy.stats.qmc`) | Parameter-space exploration | Parameter draw | Scrambled sequences; convergence by doubling |
| Morris elementary effects (SALib) | Screening of parameters | Parameter | Applied to the independent-input subset |
| Sobol indices (SALib) | Variance decomposition where inputs are independent | Parameter | Not used for correlated inputs |
| Shapley effects with dependent inputs | Importance under correlated inputs (weather–load–price, v–φ) | Parameter group | Estimated by the Song–Nelson–Staum Monte Carlo algorithm, implemented and tested against analytical linear-Gaussian cases |
| Partial identification | Unobserved DSP-level and class-level 12CP shares; add-back bounds | Allocation share | Worst-case bounds under stated apportionment sets; no point estimate claimed |
| Scenario envelopes | Private parameters (v, φ, deadlines) with no defensible distribution | Archetype | Reported as envelopes over the full prior range; no probability statements |

Event-study or difference-in-differences designs are not used in the confirmatory program. The first 12CP period began on 1 October 2026 and post-implementation data within the confirmatory window do not exist. A future post-implementation study is specified as an extension (§21, X1) with its own identification requirements.

### 9.2 Uncertainty taxonomy and treatment

| Source | Treatment |
|---|---|
| Future load and weather variability | Historical replay across years; block-bootstrap of daily trajectories within months |
| Forecast error | Out-of-sample error distributions by month and lead time |
| Observational error and proxy mismatch | Proxy-error Monte Carlo (Component B); identification probabilities |
| Data revisions | Vintage-specific reruns where vintages exist |
| Site heterogeneity and unobserved preferences | Archetype envelopes; no fitted distribution |
| Market prices and contract exposure | Contract scenarios; realized historical prices; partial-equilibrium sensitivity |
| Model structure and behavior | Alternative policies (E-TH, E-MY, E-RH), naive vs response-aware aggregation, structural alternatives in E15 |
| Regulatory interpretation | Alternative rule specifications (E05) |
| Sampling error | Bootstrap intervals with effective-event counting |
| Numerical approximation | Monte Carlo standard errors; solver tolerance sweeps |

Correlated inputs (temperature, load, price) are never sampled independently. They are drawn jointly from historical days. Rare extremes are not assigned precision from the number of 15-minute observations. Statements about winter-storm months are reported as case analyses with the number of independent events stated.

---

## 10. Computational experiments

The full preregistration is in `EXPERIMENTS.md`. Summary:

| ID | Question | Primary outputs | Hypothesis |
|---|---|---|---|
| E01 | Reproduce official 4CP intervals and loads; characterize proxy error | Match table, discrepancy report | — (validation) |
| E02 | Counterfactual 12CP catalog 2019–2026: timing, months, overlap, separation, stability | Event catalog, Fig. 2 | H1b, H3, H5 inputs |
| E03 | Stress coincidence of 4CP intervals and 12CP windows | Coincidence tables by indicator | H6 inputs |
| E04 | Overview arithmetic (100 MW, $66.76) and rate-ratio estimates | Table 1 | H1a, H1b |
| E05 | LLMBD regime analysis, P2 verification, NCP-resolution interpretation | Regime map, v*_NCP curves | H2a–c |
| E06 | Forecast skill, calibration and alert trade-offs by month | Skill tables, reliability diagrams | H3 inputs |
| E07 | Information attainability α by rule, month, archetype | α estimates with intervals | H3 |
| E08 | Archetype comparison under identical tariffs and information | Value and outcome tables | Q4 |
| E09 | Interactions: forecast error × deferral × floor × load factor × exposure × v | Response surfaces | Q2–Q4 |
| E10 | Curtailment without recovery vs deferral with rebound | Paired outcomes | Q4 |
| E11 | Break-even compute values and frontiers | v* frontiers | Q2 |
| E12 | Demand-management-service scenario with stacking rules | Paired outcomes (labeled hypothetical) | Q4 |
| E13 | Aggregate displacement, rebound and fixed-point behavior | γ_m(D), convergence report | H4, H5 |
| E14 | Alignment of induced reductions with stress | A_r(s) with intervals | H6 |
| E15 | Robustness and ablations (information, weighting, floors, exposure, recovery, endogeneity, pass-through, baseline) | Ablation table | all |
| E16 | Revenue-equivalent design comparison and Pareto frontiers | Frontier figures | H8 |
| E17 | Incidence under exact, bounded and scenario identification | Incidence tables | H7 |
| E18 | Analytical limits and negative controls | Test report | P1–P9 |

---

## 11. Scientific software architecture

### 11.1 Package boundaries

`cpalloc` is separable because rule-specified peak selection and allocation is needed by researchers studying PJM, ISO-NE, Ontario and utility CP tariffs, and it carries no optimization or forecasting dependencies. `cpflex` contains capabilities that require forecasting, optimization and simulation, and depends on `cpalloc`. The ERCOT study is a versioned workflow in the same repository, not a package, so that research code can change without destabilizing public APIs. Two DOIs are justified by two independently installable, independently useful packages. The study workflow is archived as a reproduction bundle linked to both.

### 11.2 Repository tree

```
cp-alignment/
├── RESEARCH_MANUAL.md
├── README.md
├── LICENSE                      # BSD-3-Clause (code); CC-BY-4.0 for documentation and derived data (LICENSE-docs)
├── CITATION.cff
├── CHANGELOG.md
├── pyproject.toml               # workspace metadata, tool configuration
├── environment.lock.yml         # conda-lock pinned environment (linux-64, osx-arm64, win-64)
├── Snakefile                    # top-level workflow
├── config/
│   ├── reduced.yaml             # verification configuration (small, synthetic + one year)
│   └── full.yaml                # claim-supporting configuration
├── specs/
│   ├── rules/                   # ercot_4cp.yaml, ercot_12cp_2026.yaml, ercot_llmbd_2026.yaml, hypothetical/*.yaml
│   └── schemas/records.yaml
├── packages/
│   ├── cpalloc/
│   │   ├── pyproject.toml
│   │   ├── src/cpalloc/{__init__,rules,peaks,determinants,floors,allocate,tcrf,incentive,units,timeclock,errors}.py
│   │   └── tests/
│   └── cpflex/
│       ├── pyproject.toml
│       ├── src/cpflex/
│       │   ├── data/{registry,acquire,parse,harmonize,manifest}.py
│       │   ├── events/{proxy,catalog,stress,separation}.py
│       │   ├── forecast/{features,models,scenarios,peakprob,evaluate}.py
│       │   ├── load/{facility,archetypes,workload,traces}.py
│       │   ├── decide/{policies,formulations,solve,ledger}.py
│       │   ├── aggregate/{population,fixedpoint,minmax,ldc}.py
│       │   ├── incidence/{levels,identities,bounds,welfare}.py
│       │   ├── mechanism/{regimes,attainability,designs,pareto}.py
│       │   ├── uq/{sampling,bootstrap,sensitivity,shapley}.py
│       │   └── cli.py
│       └── tests/
├── studies/ercot12cp/
│   ├── experiments/E01_*.py … E18_*.py   # thin drivers calling package APIs
│   ├── figures/ fig*.py
│   └── tables/ tab*.py
├── data/ {raw,interim,processed,model}/   # git-ignored; manifests tracked
├── results/                               # git-ignored except validation/ and run summaries
├── docs/
│   ├── specs/ (linked specifications)
│   └── site/  (Sphinx sources: theory, user guide, API, data, validation, reproduction)
├── paper/ {main,si,technical_note,policy}/  # LaTeX sources, bib, generated figure includes
└── .github/workflows/ {ci.yml, release.yml}
```

### 11.3 Core data objects and interface signatures

```python
# cpalloc
class RuleSpec(BaseModel):            # pydantic v2, frozen
    rule_id: str; status: Literal["adopted", "superseded", "proposed", "hypothetical"]
    jurisdiction: str; citations: list[Citation]
    billing_period: BillingPeriod      # start month/day, local timezone
    interval: IntervalSpec             # length_min, rolling_step_min, alignment
    peak_selection: PeakSelection      # months, peaks_per_month, exclusions, tie_rule, straddle_rule
    determinant: DeterminantSpec       # aggregation="mean", weights
    floors: list[FloorTerm]            # coefficient, basis in {"contracted_peak","ncp","cp"}, applicability
    rate: RateSpec                     # numerator="tcos", denominator="sum_billing_demand"
    duration: DurationSpec | None
    interpretations: list[Interpretation]

def select_peaks(system: pd.Series, rule: RuleSpec, *, period: BillingPeriodId) -> PeakSet: ...
def compute_determinant(load: pd.Series, peaks: PeakSet, rule: RuleSpec,
                        attrs: CustomerAttrs | None = None) -> Determinant: ...
def allocate(determinants: Mapping[str, Determinant], tcos_usd: float,
             rule: RuleSpec) -> Allocation: ...       # Allocation.rate_usd_per_kw_yr, .charges, .residual_usd
def incentive_density(load: pd.Series, peak_prob: pd.Series | PeakSet, rule: RuleSpec,
                      rate_usd_per_kw_yr: float) -> pd.Series: ...   # USD/MWh by interval
def tcrf_class_charges(inputs: TCRFInputs, rule: RuleSpec) -> pd.DataFrame: ...

# cpflex
def build_event_catalog(system: SystemPanel, rules: Sequence[RuleSpec], stress: StressPanel,
                        cfg: CatalogConfig) -> EventCatalog: ...
def peak_probabilities(issue_time: pd.Timestamp, info: InformationSet, model: PeakModel,
                       rule: RuleSpec, n_scenarios: int, rng: np.random.Generator) -> PeakProbability: ...
def simulate_facility(arch: ArchetypeParams, weather: pd.Series, workload: WorkloadPath) -> pd.Series: ...
def decide(policy: Policy, site: SiteModel, tariff: TariffContext, info: InformationSet,
           solver: SolverConfig) -> DecisionResult: ...        # schedule, ledger, diagnostics
def aggregate_response(population: Population, system: SystemPanel, mode: Literal["open_loop",
           "fixed_point", "centralized"], cfg: AggregationConfig) -> AggregateResult: ...
def incidence(allocations: AllocationSet, levels: IncidenceLevels) -> IncidenceResult: ...
def alignment_index(reductions: pd.Series, stress: pd.Series) -> AlignmentResult: ...
```

### 11.4 Command-line interface

`cpflex data acquire|verify`, `cpflex events build`, `cpflex forecast evaluate`, `cpflex run <experiment-id> --config config/full.yaml`, `cpflex report figures|tables`. All commands are non-interactive, idempotent, and write JSON run records.

### 11.5 Extension interfaces

Tariff rules via new YAML specifications validated by `RuleSpec`. Forecast models via the `PeakModel` protocol (`fit(train) -> self`, `scenarios(issue_time, info, n, rng)`). Archetypes via `ArchetypeParams` subclasses with a `constraints(model)` hook. Solver backends via `SolverConfig.backend` (HiGHS default; any CVXPY- or Pyomo-supported open-source solver accepted only after the E18 benchmark suite passes with it).

### 11.6 Errors, logging, precision

Typed exceptions (`RuleSpecError`, `DataCompletenessError`, `LeakageError`, `InfeasibleScheduleError`, `ReconciliationError`). Structured logging with `logging` and JSON formatter; scientific warnings (e.g., identification probability < 0.9) are logged and recorded in result metadata. float64 throughout; monetary accumulation with `math.fsum`.

### 11.7 Resource management

Columnar Parquet partitioned by year and month; DuckDB for joins across products; lazy loading by period; per-experiment caching keyed by input and configuration hashes; checkpointing of long Monte Carlo runs per (year, month) partition so that interrupted runs resume without recomputation; process-level parallelism with `concurrent.futures` and independent `numpy.random.SeedSequence` children per task.

---

## 12. Software engineering standards

- PEP 621 metadata in `pyproject.toml` for each package; supported Python 3.11–3.13; dependency lower and upper bounds; a pinned `conda-lock` environment for reproduction.
- `ruff` (lint and format), `mypy --strict` on public modules, numpy-style docstrings with units in every parameter description.
- Tests with `pytest` and `hypothesis`: unit, property, integration, numerical-regression (golden Parquet outputs with tolerances), economic-consistency (ledger, identities), end-to-end on the reduced configuration. Tests that only check that a file exists or that code runs without error are not counted toward coverage targets.
- Required scientific tests: exact 4CP, 12CP and LLMBD formulas and edge cases; unit conversions (MW, kW, MWh, USD/MWh, USD/(kW·yr), usd_year); peak selection with ties, gaps, straddling windows and DST transitions; leakage prevention; constraint feasibility and objective evaluation; workload and energy conservation; zero-response, perfect-information and other limits; recomputed peaks after response; revenue identities; reproducibility of outputs under fixed seeds; benchmark reproduction.
- Continuous integration on Linux, macOS and Windows for both packages: lint, type check, tests, build of sdist and wheel, clean-environment install test, documentation build.
- Coverage target ≥ 90 % of lines in `cpalloc` and ≥ 85 % in `cpflex`, measured only over library code.

---

## 13. Documentation and reproducibility

Documentation (Sphinx with MyST): scientific overview and theory; installation and computing requirements; quick start with the reduced configuration (synthetic system path and one historical year, clearly labeled as not supporting published findings); user guides; API reference generated from docstrings; rule crosswalk and source register; data schemas, units and temporal conventions; methods for forecasting, optimization, aggregation and incidence; validation and benchmark reports generated from results; interpretation of uncertainty; extension and contribution guides; citation and license.

Top-level workflow (Snakemake) targets, in dependency order: `data` (acquire and verify), `processed` (harmonize, event catalog, stress), `verify` (E18 analytical tests, Component A benchmarks), `experiments` (E01–E17), `uq` (sensitivity and bootstrap), `figures`, `tables`, `papers` (LaTeX build with `latexmk`), `release` (packages, manifests, checksums). `config/reduced.yaml` runs end to end on a laptop. `config/full.yaml` produces every reported number. Every figure and table is a target whose inputs are result files only. No coefficient is copied by hand, and no machine-specific path appears in the repository.

---

## 14. Scientific figures and tables

Every figure and table is generated by a script under `studies/ercot12cp/figures|tables/` from result files only, exported as vector PDF and SVG (PNG at 600 dpi only where raster content is unavoidable), with colorblind-safe palettes (Okabe–Ito for categories, cividis for sequential), units on every axis, and provenance class indicated. Candidate main-paper set; final selection follows the results and the manuscript argument, and diagnostics move to the SI.

| ID | Scientific question and role | Content and computed quantities | Uncertainty representation | Source experiments |
|---|---|---|---|---|
| Fig. 1 | What does each rule measure, average and charge? | Schematic of 4CP, 12CP and LLMBD on one year of system and archetype demand; incentive density π_t panels for each rule (USD/MWh, log scale). Labeled schematic for the rule diagram; computed densities from a real replay year | none (deterministic) | E04, E05 |
| Fig. 2 | When do billing peaks occur, how separated are they, and when is the grid stressed? | Month × year grid of 12CP windows (hour of day, identification probability), official 4CP intervals overlaid, separation g₂ and near-peak day counts, stress-indicator coincidence | identification probability shading; bootstrap intervals for separation medians | E01–E03 |
| Fig. 3 | How much of the incentive can be captured with available information? | Out-of-sample capture–burden curves (peaks captured vs curtailment hours) by rule and month class; α by month with intervals | 90 % block-bootstrap bands | E06, E07 |
| Fig. 4 | What compute values make curtailment worthwhile? | v* frontiers (USD/MWh, log) versus curtailment hours for 4CP, 12CP, LLMBD-covered loads, against archetype v ranges; regime map over load factor and CPD/NCP | envelopes across archetype parameters | E05, E11 |
| Fig. 5 | How do archetypes differ under identical tariffs? | Net value, curtailed MWh, deferred work and rebound by archetype × rule × contract | interquartile range over years; scenario envelopes | E08–E10 |
| Fig. 6 | Does aggregate curtailment reduce the recomputed peak? | γ_m(D) curves with the P7 bound, by month class; examples of rebound peaks | bootstrap bands; fixed-point status markers | E13 |
| Fig. 7 | Are induced reductions aligned with stress? | Alignment index by stress indicator, rule and season | 90 % intervals | E14 |
| Fig. 8 | Who pays? | Allocation shares under each rule with and without LLMBD and modeled response; bounds where class shares are unidentified | bounds displayed as ranges, not error bars | E17 |
| Fig. 9 | Which designs dominate under equal revenue recovery? | Pareto frontier projections with dominance frequencies | share of draws | E16 |
| Table 1 | Verified rule comparison and overview arithmetic | Clause-cited rule features; 100 MW examples at the scenario rate; revenue-neutral rate ratios by year | proxy-uncertainty intervals | E04 |
| Table 2 | Data sources and validation status | Source, coverage, provenance class, benchmark result | — | E01 |
| Table 3 | Hypothesis outcomes | Each H with estimate, interval, decision | as prespecified | all |

---

## 15. Scientific manuscripts and publication strategy

### 15.1 Manuscript 1 (principal interdisciplinary paper)

- **Working title.** *When the coincident peak stops paying: transmission allocation, minimum billing demand, and the alignment of large computing-load flexibility with grid stress.*
- **Central question and contribution.** The central research question of §1.3; contributions 1–5 of §1.4.
- **Venue category.** Interdisciplinary energy journals (e.g., *Joule*, *Nature Energy* Analysis format) or field journals in energy economics and policy (*Energy Economics*, *The Energy Journal*, *Energy Policy*). The choice follows the results: a strong generalizable attainability and alignment result supports the former; an ERCOT-focused incidence and incentive result fits the latter. Venue requirements (length, data and code policies, declarations, permitted assistance) are verified from the venue's current author guidelines before formatting.
- **Structure.** Abstract (context, gap, approach, three quantitative findings with uncertainty, implication, scope). Introduction. Institutional background (verified clauses). Theory (incentive density, propositions). Data and methods (replay, proxy, forecasting, decisions, aggregation, incidence). Validation. Results (in the order of Figs. 1–9). Discussion (comparison with Zarnikau and Thal, Liu et al., Baldick, Chen et al., Zhang et al., ERCOT DR analyses; limitations; generalization). Methods and SI.
- **SI.** Full rule crosswalk; proxy construction and benchmark tables; forecast evaluation; optimization formulations and verification; aggregation diagnostics; incidence identities; robustness and ablations; complete hypothesis outcome table.

### 15.2 Manuscript 2 (software paper), conditional

A software paper for `cpalloc` and `cpflex` (e.g., *Journal of Open Source Software*) is prepared only if both packages meet the venue's substantial-scholarly-effort and documentation requirements, verified at preparation. It describes capabilities, design, validation and example use; it contains no scientific claims beyond Manuscript 1.

### 15.3 Claim–evidence matrix (anticipated major claims)

| Claim type | Example claim (to be confirmed or rejected) | Required evidence | Cannot be supported by |
|---|---|---|---|
| Proposition | Covered new interconnections face no marginal CP incentive under 15-minute or rolling 30-minute NCP metering | Proof (MF P2); property tests; rule clauses | — |
| Descriptive | The revenue-neutral 12CP rate exceeds the 4CP rate by x % on average | E04 with proxy intervals, all years | single-year arithmetic |
| Predictive | Public-information policies capture α of the perfect-foresight value, lower in shoulder months | E06–E07 out-of-sample, bootstrap | in-sample fits |
| Counterfactual | Summer peak relief from non-covered flexible loads falls by ψ under 12CP | E09, E13 across baselines and archetype envelopes | a single archetype; B1 baseline alone |
| Counterfactual | Aggregate curtailment reduces recomputed peaks by γ_m(D) | E13 with fixed-point diagnostics and P7 bound | gross MW curtailed |
| Alignment | Induced reductions overlap scarcity indicators less than gross-load peaks | E14 for each indicator separately | demand magnitude as a reliability proxy |
| Incidence | 12CP shifts cost shares toward high-load-factor load; LLMBD lowers rates for others | E17 identities and bounds | DSP-level point estimates for 12CP |
| Design | Design X robustly dominates Y on stated outcomes | E16 dominance frequencies ≥ 80 % | normative weights alone |
| Not claimed | Behavioral effect of the reform; avoided unserved energy; avoided transmission investment; nodal relief | — | any scenario result |

### 15.4 Completion requirements

LaTeX sources (`paper/main`, `paper/si`) with BibTeX entries whose DOIs or stable URLs resolve; every number in the text generated from results via a macro file written by the workflow (`paper/main/generated/values.tex`); compiled PDFs; a citation check that resolves each DOI; and a numerical-claim audit listing every number with its source artifact.

---

## 16. Technical note, policy materials and scholarly outreach

All applied materials are produced only after the corresponding results and limitations exist, and each reuses figures and numbers from the same result files.

- **Technical note** (`paper/technical_note`, about 6–10 pages). Verified rule comparison, model, validation, central results with uncertainty, sensitivity and implications, written for market analysts, utilities, policy researchers and data-center energy practitioners.
- **Policy brief** (2 pages). What 12CP and the LLMBD change for curtailment incentives, stress alignment and cost allocation; modeled outcomes separated from observed effects; trade-offs stated without advocating a position.
- **Written testimony draft** (about 2 pages). Prepared for a relevant Texas legislative or PUCT proceeding only after the venue, docket or committee, residency and submission rules, and agenda relevance are verified at preparation. It is written in the first person for the researcher to review, edit and decide whether to submit. It states that the researcher speaks for himself, not for any utility, institution, research group or ERCOT. It is never filed or signed on his behalf.
- **Research outreach summary** (1 page). Contribution, reproducibility, validated findings, limitations, and relationship to publicly documented work (including the Kleinman Center project as described on its public page). Researchers named in targeted versions are included only after their public research interests are verified. No affiliation or collaboration is implied and no correspondence is sent.
- **Other venues.** The overview lists the Stanford Law & Policy Review undergraduate essay contest, the USAEE best student paper award, and an APPA DEED utility project as leads. None of their current terms (deadlines, eligibility, membership, permitted assistance, publication restrictions) has been verified as of the vintage cutoff. Each is verified before any adaptation is prepared; ineligible or incompatible venues are dropped. A utility-specific project requiring utility records is an optional extension (§21, X6), never a dependency of core findings.
- **Declarations.** Authorship, funding, competing-interest and venue-mandated methodology declarations are prepared from each venue's current rules and the researcher's actual circumstances, as items for the researcher's confirmation; none is attested on his behalf.

---

## 17. Software publication and DOI-ready releases

For each package: clean versioned source tree; sdist and wheel built by `python -m build`; README, installation, usage, methods, validation and limitations documentation; `LICENSE` (BSD-3-Clause) and third-party notices; `CITATION.cff` (CFF 1.2.0) listing only verified author information; `.zenodo.json` with title, description, keywords, license, related identifiers (added only once they exist); `CHANGELOG.md` in Keep-a-Changelog format; SHA-256 checksums; environment and reproduction manifests. A separate reproduction bundle (study workflow, configurations, permitted derived data, result manifests) is archived with a related-identifier link to both packages. Releases use semantic versioning; public APIs are frozen at 1.0.0. Repository deposit, DOI registration, ORCID linkage and authorship confirmation are actions for the researcher's accounts (§22); no artifact claims a DOI before registration.

---

## 18. Resource architecture and numerical performance

| Item | Size or cost | Basis |
|---|---|---|
| System and generation series | ≈ 5.6 × 10⁵ intervals × ≈ 25 columns ≈ 110 MB in memory, ≈ 30 MB Parquet | 16 years of 15-minute data |
| Settlement point prices | ≈ 15 settlement points × 5.6 × 10⁵ ≈ 8.4 × 10⁶ rows ≈ 70 MB Parquet | hubs and load zones |
| Forecast archive | EIA-930 hourly day-ahead forecasts since July 2015 ≈ 10⁵ rows | — |
| Peak-identification Monte Carlo | ≈ 1.1 × 10⁹ comparisons, ≈ 2 min on two cores | vectorized per month |
| Decision LPs | One billing-month LP ≈ 3 × 10³ intervals × ≤ 6 variables; HiGHS ≈ 0.02–0.2 s | E-RH reduces to a deterministic LP with expected incentive densities as cost coefficients when charges are linear and the load is risk-neutral (MF §7.3) |
| Full decision grid | ≈ 6 × 10⁵ daily re-solves for 6 archetypes × 3 rules × 3 contracts × 4 information sets × 8 years × 12 months × ≈ 30 days ≈ 2–17 h on two cores, depending on measured solve time; the verified myopic surrogate (P6) replaces LP re-solves wherever E18 shows equivalence | v enters only the objective; three v levels solved, others interpolated and spot-checked |
| Aggregation | Open loop for all months; fixed point for all months at D ≤ 5 GW and for representative months at larger D; populations use the vectorized myopic policy (P6) with LP verification on a subsample | — |
| Sensitivity | Morris (r = 50 trajectories) on ≈ 20 parameters; Shapley effects on ≈ 6 grouped inputs with ≈ 10⁴ model evaluations using the myopic surrogate, verified against LP results on 2 % of draws | — |
| Storage budget | < 10 GB including raw files | — |
| Memory peak | < 8 GB | — |

Scientifically justified approximations: the myopic surrogate is used only where E18 shows it matches the LP within 1 % of annual net value. Temporal aggregation is never applied before peak identification. Checkpointing per (year, month, scenario) partition allows restart. If HiGHS fails on a MILP class, an LP relaxation with rounding plus a verified enumeration bound replaces it, and the replacement is recorded.

---

## 19. Failure modes and scientific contingencies

| Failure | Detection | Scientific response |
|---|---|---|
| A clause in the order or a later correction is ambiguous (straddling windows, NCP resolution, expansion basis) | Crosswalk review | Encode alternatives; quantify consequences (E05); label conclusions by interpretation |
| Final rule text is amended, stayed or appealed after the cutoff | Register monitoring before each release | Version the rule spec; rerun affected experiments; keep prior results with their vintage |
| End-user tariffs or contracts unobservable | Expected | Representative public tariffs and contract scenarios; incidence bounds |
| Proxy demand fails to reproduce official 4CP intervals | E01 criteria | Restrict claims to identified months and hourly analyses (Component B fallback) |
| Archived forecasts unavailable or revised | Acquisition verification | Pseudo-real-time models labeled as such |
| Extreme events outside data coverage | Catalog | Case analyses with event counts; no extrapolated precision |
| Behavioral change not identifiable | By design | No causal claims; extension X1 specifies the future design |
| Public traces do not support facility energy inference | Trace audit | Use traces only for temporal patterns; parametric envelopes |
| Forecast model no better than climatology | E06 | Report; use M0/M1 |
| Optimization infeasible, slow or fragile | Solver diagnostics | Reformulate; relax with verified bounds; report sensitivity |
| Fixed point fails to converge or is not unique | Diagnostics | Report the set of outcomes and their frequencies |
| Fixed historical prices inadequate at large D | E12 sensitivity | Bound the effect; restrict claims to small D where the bound is tight |
| Class-level determinants insufficient | Expected for 12CP | Partial identification |
| Aggregate scenarios cannot identify reliability or investment effects | By design | Report stress-coincident MWh and bounds only |
| Hypotheses contradicted or intervals too wide | Decision rules | Report as prespecified; no threshold changes after results |
| Design ranking sensitive to weights | E16 | Present frontiers, not recommendations |
| Source or dependency becomes inaccessible | Checksums, CI | Archived copies where licensed; alternative sources with re-benchmarking |
| Venue or licensing rules preclude a dissemination route | Verification | Choose a compatible route; never circumvent |

---

## 20. Objective acceptance criteria

### 20.1 Component level

The acceptance criteria stated in each component (§5) apply. A component is complete only when its code has been executed on the full configuration, its validation outputs exist in `results/validation/`, and its criteria are met or the failure is documented with the claims it restricts.

### 20.2 Project level

| Area | Criterion |
|---|---|
| Regulatory | Every implemented rule field traced to a clause in a register entry with status `verified-primary`, or flagged as an interpretation with alternatives evaluated |
| Data | Every essential input acquired by script with checksum and retrieval timestamp; provenance class present on 100 % of processed records |
| Time and units | All DST, tie, straddle and unit tests pass |
| Correctness | All exact identities and P1–P9 tests pass with zero violations |
| Benchmarks | Component A and B benchmark thresholds met, or failures fully listed with consequences |
| Forecasting | Zero leakage failures; out-of-sample skill and calibration reported for every month class |
| Feasibility | 100 % of schedules satisfy constraints; conservation residuals ≤ 10⁻⁶ MWh per site-year |
| Numerics | All solves optimal within tolerance or reported; Monte Carlo standard errors ≤ 10 % of reported effect sizes or stated |
| Accounting | Reconciliation residual ≤ $1 per rate period in every scenario |
| UQ | Every headline estimate reported with an interval or envelope and its uncertainty sources |
| Falsifiability | Every hypothesis reported with its prespecified decision |
| Software | Clean-environment install and full test suite pass on three operating systems; coverage targets met |
| Runtime | Full configuration completes within the §18 budget on a two-core, 8 GB machine, or measured runtime reported |
| Documentation | Every public function documented with units; documentation build has zero warnings |
| Figures and tables | Every figure and table regenerated from results by the workflow; hash of each output recorded |
| References | Every reference resolves; no unverifiable citation |
| Manuscripts | Complete sections, SI, compiled PDFs; numerical-claim audit complete |
| Applied materials | Each claim traceable to a result; limitations visible |
| Release | Metadata complete and internally consistent; checksums verified |
| Extensibility | At least one non-ERCOT CP rule encoded and tested in `cpalloc` (PJM or Ontario, with verified clauses) to demonstrate rule portability |

---

## 21. Extension landscape

| ID | Independent question | Gap and relation to core | New capability and methods | Public data to verify | Feasibility and dependencies | Possible outputs |
|---|---|---|---|---|---|---|
| X1 | What behavioral change did the reform cause? | Core is counterfactual; post-period data begin October 2026 | Event-study around 12CP-candidate windows versus matched high-load non-peak windows; synthetic-control on zonal demand; DSP-level 12CP values from ERCOT's first report (due 1 December 2027) | ERCOT 12CP report; zonal demand; DR reports | Requires post-implementation data; not executable now | Empirical paper |
| X2 | Do the propositions and attainability relations transfer to other CP regimes? | Core is ERCOT-specific empirically | `cpalloc` rule specs for PJM capacity and transmission peak load contributions, Ontario ICI, utility CP tariffs; replay with each system's data | PJM, IESO public load data and rules | Executable with public data after rule verification | Comparative paper |
| X3 | How does multi-region workload routing interact with heterogeneous allocation rules? | Core treats sites independently | Multi-site LP with latency and capacity constraints; routing across ERCOT and non-ERCOT sites | Public latency and price data | Executable with modeled sites | Methods paper |
| X4 | What are the locational effects of CP-induced curtailment? | Core is system-level | Coupling to a public synthetic Texas network (e.g., the Texas A&M ACTIVSg synthetic grids) with DC-OPF; validation limited to synthetic system | Synthetic grid files | Executable; claims limited to synthetic network | Engineering paper |
| X5 | How should a large load choose contracted peak demand under the LLMBD? | Core treats CPD as given | Real-option model of CPD choice under load-growth and utilization uncertainty, financial security (60 × monthly rate × LLMBD) and termination terms | Order provisions; ERCOT queue statistics | Executable | Contract-design paper |
| X6 | What does the reform mean for a specific utility's customers? | Core uses ERCOT-wide and bounded class incidence | Utility-level TCRF and class determinants | Requires utility records | Collaboration-dependent; optional | Applied report |
| X7 | How should the large-load demand management service be designed alongside 12CP? | Core includes only a hypothetical | Procurement auction model with availability, notice and exclusivity rules once §25.521 is adopted | Adopted rule; ERCOT protocols | Depends on adoption | Market-design paper |
| X8 | How robust are incentives and alignment to climate and load growth? | Core uses historical weather | Stochastic weather generators conditioned on downscaled climate projections; load-growth scenarios from ERCOT forecasts | Public climate projections; ERCOT long-term forecasts | Executable | Resilience paper |
| X9 | Can allocation be designed to reward verified stress-aligned flexibility while recovering costs equitably? | Core evaluates a finite design set | Mechanism-design formulation with incentive-compatibility and budget-balance constraints; computational search | Core outputs | Executable | Theory paper |
| X10 | How do measured GPU-cluster power dynamics constrain AI-workload flexibility? | Core uses parametric archetypes bounded by literature | Workload-to-power models from public GPU telemetry; ramp and restart dynamics | MIT Supercloud and other public telemetry (license verification) | Executable if telemetry is accessible | Computing-systems paper |
| X11 | What is the value of on-site storage and generation as flexibility under 12CP and LLMBD? | ERCOT reports ≈ 185 GW of planned on-site generation among surveyed facilities | Joint sizing–dispatch optimization with emissions and permitting constraints as parameters | ERCOT data center report; public cost data | Executable | Techno-economic paper |

---

## 22. Execution prerequisites and actions reserved to the researcher

**Network access.** The acquisition layer requires outbound HTTPS to `www.ercot.com`, `interchange.puc.texas.gov`, `ftp.puc.texas.gov`, `www.sos.state.tx.us`, `www.eia.gov`, `www.ncei.noaa.gov` and `www.bls.gov`. Package registries (`pypi.org`, `files.pythonhosted.org`, `conda.anaconda.org`) and `github.com` are required for the environment. Execution environments that block these hosts cannot run the `data` target; all other targets run on previously acquired, checksummed raw files.

**Optional authenticated source.** The ERCOT Public API requires account registration, a subscription key and per-hour ID tokens. The core design does not depend on it. If the researcher registers, DS-13 (seven-day forecast archives) becomes available for the day-ahead information variant.

**Actions that require the researcher's identity or authority.** Repository deposits and DOI registration; ORCID linkage; preprint and journal submissions; competition entries; testimony submission; venue declarations and authorship confirmation. All technical and editorial preparation for these actions is part of the program; the actions themselves are not taken on the researcher's behalf.

---

## Appendix A. Verified numerical anchors used as scenario inputs

| Quantity | Value | Source and status |
|---|---|---|
| ERCOT postage-stamp rate | $67.298032 (2023), $66.756998 (2024), $68.547301 (2025), $75.52727 (2026) per kW-year | PUCT Dockets 54507, 56050, 57491, 59080, final matrices (DS-03); equal to the sum of TSP access fees in each matrix. The $66.76 figure cited in February 2025 commentary is the 2024 rate |
| Full postage-stamp rate cited for Oncor TCRF (January 2026) | $68,550 per MW-year | Comments citing Oncor TCRF rider; secondary, to be verified against the tariff |
| 2024 4CP dates | 30 June, 1 July, 20 August, 20 September 2024 | ERCOT report on the 2024 4CP coincident peak load (PUCT Project No. 55999, Item 84); primary |
| Summer 2024 4CP-targeted demand-response reductions | up to ≈ 4,949 MW in hour ending 17; average 3,509 MW in HE17 vs 1,331 MW in the net-peak hour | ERCOT Board, *Strategic Discussion on Resource Adequacy and the Role of Demand Response*, April 2026; primary |
| 18 August 2025 peak | 83,878 MW in HE17; ≈ 1,501 MW 4CP reduction; ≈ 3,151 MW crypto-mining reduction; estimated 88,530 MW without reductions | ERCOT Board, *Summer 2025 Operational and Market Review*, September 2025; primary |
| Surveyed not-yet-energized facilities ≥ 25 MW | 429 facilities, 177.4 GW requested; 47 planning DR enrollment (≈ 6 GW); median voluntary curtailment price ≈ $1,500/MWh | ERCOT, *Data Center State and Community Impact Report*, 10 December 2026; developer-reported, unverified by ERCOT |
| 15-minute monthly maximum example | 78,008 MW, 29 May 2026, interval ending 16:45 | ERCOT May 2026 Monthly Operations Report; primary (benchmark type DS-10) |

## Appendix B. Glossary

4CP: four coincident peak (pre-reform ERCOT allocation). 12CP: twelve monthly 30-minute coincident peaks (adopted). CPD: contracted peak demand (§25.194). DSP: distribution service provider. LLMBD: large load minimum billing demand (§25.193(f)). NCP: non-coincident peak. NOIE: non-opt-in entity (municipal utility or cooperative). SLLIA: standard large load interconnection agreement. TCOS: transmission cost of service. TCRF: transmission cost recovery factor. TSP: transmission service provider.
