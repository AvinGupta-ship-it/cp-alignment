# Literature Map, Novelty Assessment and Benchmark Register

Companion to `RESEARCH_MANUAL.md` §1.6 and §8. Bibliographic status: **verified** means the work's existence, authors, venue and the specific content cited were confirmed from an authoritative listing (publisher, repository or index); **lead** means named in a verified work or by a reliable secondary source but not yet confirmed. Leads are never cited in manuscripts until verified.

## 1. Literature map

### 1.1 Coincident-peak charges: empirical response

| Work | Status | Relevance | Limits relative to this program |
|---|---|---|---|
| Zarnikau, J. & Thal, D. (2013). The response of large industrial energy consumers to four coincident peak (4CP) transmission charges in the Texas (ERCOT) market. *Utilities Policy* 26:1–6. doi:10.1016/j.jup.2013.04.004 | verified | Transmission-voltage industrial loads reduce consumption up to ≈ 4 % in 4CP intervals; response typically lasts 2–3 hours because the CP interval is uncertain | Pre-dates large flexible computing loads; 4CP only |
| Zarnikau, J., Landreth, G., Hallett, I. & Kumbhakar, S. C. (2007). Industrial customer response to wholesale prices in the restructured Texas electricity market. *Energy* 32(9):1715–1723 | verified | Muted wholesale-price response of large industrials | Price response, not CP |
| ERCOT (2026). *Strategic Discussion on Resource Adequacy and the Role of Demand Response*, Board item 11.1, April 2026 | verified | 4CP-targeted DR up to ≈ 4,949 MW in HE17 (summer 2024); net-load peaks mostly HE20–21; average reduction 3,509 MW in HE17 vs 1,331 MW in the net-peak hour; 4CP reductions do not address non-summer tightness | Descriptive; no tariff counterfactual |
| ERCOT (2025). *Summer 2025 Operational and Market Review*, Board item 12, September 2025 | verified | 18 Aug 2025: ≈ 1,501 MW 4CP reduction, ≈ 3,151 MW crypto-mining reduction | Single event |
| Penn Kleinman Center project page, *Data Centers and the Challenge of Peak Electricity Demand* (dated 1 June 2026; M. Navarrete and S. Berkouwer) | verified (page) | Estimating data-center demand changes around 4CP events and peak-price effects | Project description only; no published results located at the vintage cutoff |

### 1.2 Theory and strategic behavior

| Work | Status | Relevance | Limits |
|---|---|---|---|
| Baldick, R. (2018). Incentive properties of coincident peak pricing. *Journal of Regulatory Economics* 54(2):165–194. doi:10.1007/s11149-018-9367-9 | verified | Incentives of CP pricing when investment is not sunk | General theory; no minimum bills or information constraints |
| Chen, L., Sethuraman, J. & Xu, B. (2025). Gaming on coincident peak shaving: Equilibrium and strategic behavior. arXiv:2501.02792 | verified | Concavity and discontinuity of CP-shaving games; efficiency loss | Two-period stylized; no billing-year structure |
| Shah, V. & Marden, J. R. (2025). Playing with peaks: A game-theoretic comparison of electricity pricing mechanisms. arXiv:2511.10854 | verified | Anytime-peak vs coincident-peak equilibrium peaks | Stylized |
| Zhang, Q., Zhao, S., Chen, Y., Cansever, D., Xie, L., Diao, L. & Byers, C. (2026). Modeling coincident peak pricing in electricity markets: Challenges and peak shaving effectiveness. arXiv:2605.16794 (code: `github.com/qian-harvard/Coincident-Peak-Game`) | verified | Behavioral learning dynamics on an ERCOT peak day; herding and secondary peaks; peak as endogenous outcome | One day; identical agents; no 12CP, minimum bills, forecast model or welfare analysis |
| Hogan & Pope (2017); Du, Lu & Zhong (2019); Jiang, Levman, Golab & Nathwani (2014, 2016) | lead (cited in Zhang et al. 2026) | ERCOT market priorities; ERCOT DR; Ontario 5CP prediction and impact | To verify |

### 1.3 Forecasting and operational mitigation

| Work | Status | Relevance | Limits |
|---|---|---|---|
| Carmona, R., Yang, X. & Zeng, C. (2024). Coincident peak prediction for capacity and transmission charge reduction. arXiv:2407.04081 (peer-reviewed version listed by Princeton; venue to identify) | verified (preprint) | Conditional Monte Carlo for CP-day and CP-hour prediction; adaptive thresholds | No tariff counterfactual or aggregate endogeneity |
| *Mitigation of Coincident Peak Charges via Approximate Dynamic Programming*, arXiv:1908.00685 | verified (existence); authors to record | Probabilistic small-customer CP mitigation | Single customer |

### 1.4 Data centers and flexible large loads

| Work | Status | Relevance | Limits |
|---|---|---|---|
| Liu, Z., Wierman, A., Chen, Y., Razon, B. & Chen, N. (2013). Data center demand response: Avoiding the coincident peak via workload shifting and local generation. *Performance Evaluation* 70(10):770–791 | verified | Single-site CP avoidance with workload shifting and local generation; 20 years of Fort Collins CP data | No revenue-neutral allocation, aggregate effects, minimum bills or stress alignment |
| Norris, T. H., Profeta, T., Patino-Echeverri, D. & Cowie-Haskell, A. (2025). *Rethinking Load Growth: Assessing the Potential for Integration of Large Flexible Loads in US Power Systems*. NI R 25-01, Nicholas Institute, Duke University | verified | Curtailment-enabled headroom for new large loads | Not about transmission allocation incentives |
| ERCOT (2026). *Data Center State and Community Impact Report* (10 Dec 2026) | verified | Survey of 429 not-yet-energized facilities; DR intentions; median voluntary curtailment price ≈ $1,500/MWh | Developer-reported |
| Shehabi et al. (2024), U.S. data center energy use report (LBNL); Radovanović et al. (2022), carbon-aware computing | lead | Facility energy and workload-shifting evidence | To verify |

### 1.5 Network cost recovery and tariff design

| Work | Status | Relevance |
|---|---|---|
| Potomac Economics, *State of the Market Report for the ERCOT Electricity Markets* (2024 edition, May 2025; 2025 edition, May 2026) | verified (existence) | IMM recommendation 2015-1 to modify TCOS allocation away from 4CP remains open (PUCT Project No. 34677 staff response) |
| Borenstein (2016) on fixed-cost recovery; Schittekatte, Momber & Meeus (2018) on network tariff design | lead | Theory of non-marginal cost recovery and tariff-induced cost shifting |

## 2. Novelty assessment

| Dimension | Prior coverage | This program |
|---|---|---|
| Adopted 12CP rule and LLMBD as implemented clauses | none located | Clause-traced implementation (`cpalloc`) |
| Non-binding 12CP term in an NCP-inclusive minimum bill | none located | Proposition P2 with conditions; regime map |
| Information attainability by month and rule | CP prediction (Carmona et al. 2024); 4CP response duration (Zarnikau and Thal 2013) | α estimated out of sample with economic value |
| Endogenous recomputation of peaks over a multi-year replay | single-day learning dynamics (Zhang et al. 2026); stylized games | Year-scale replay with open-loop, fixed-point and centralized bounds |
| Alignment of tariff-induced reductions with stress | ERCOT 2026 descriptive comparison of HE17 vs net-peak reductions | Indicator-specific alignment index under counterfactual rules |
| Revenue-reconciled incidence with minimum bills in the denominator | qualitative stakeholder filings | Exact identities plus partial identification |

The novelty claim is limited to the combination of these elements and to Proposition P2 as applied to the adopted rule. It is re-checked by the protocol of §4 before submission.

## 3. Benchmark register

| ID | Source | Quantity and units | Use | Metric and threshold | Independence |
|---|---|---|---|---|---|
| B-01 | ERCOT 4CP reports and 1996–2020 archive (DS-01) | Official 4CP interval and ERCOT 4CP load (MW) | Validate Component B | Match ≥ 90 % within ±1 interval, ≥ 75 % exact; median |MW error| ≤ 0.5 % | Not used for calibration |
| B-02 | ERCOT DSP 4CP calculations (DS-02) | DSP 4CP values (MW) | Validate Component A arithmetic | Exact reproduction of averages | Not used for calibration |
| B-03 | PUCT wholesale transmission charge determinations (DS-03) | TCOS, ERCOT 4CP, rate | Validate rate formula | Within published rounding | Not used for calibration |
| B-04 | ERCOT Monthly Operations Reports (DS-10) | Monthly 15-minute maximum and interval | Validate monthly peaks in all months | Timing ±1 interval in ≥ 85 % of months | Not used for calibration |
| B-05 | Hourly native-load archive (DS-04) holdout months | Hourly MW | Validate proxy | Hourly RMSE ≤ 1 % of mean load | Disjoint months from calibration |
| B-06 | EIA-930 hourly demand (DS-12) | Hourly MWh | Cross-check DS-04 | Report differences; no threshold | Independent publication path |
| B-07 | ERCOT DR analyses (DS-15, DS-16) | MW reductions at HE17 on peak days | Level-12 plausibility of modeled 4CP response | Order of magnitude and timing | Not used for calibration in confirmatory runs |
| B-08 | Zarnikau and Thal (2013) | ≈ 4 % reduction; 2–3 h duration | Level-12 plausibility | Duration within 1–4 h for E-TH policies with comparable alert rules | External |
| B-09 | Analytical closed forms (P1–P9) | Exact | Component A, E, F verification | Exact within tolerance | Independent derivation |
| B-10 | Exhaustive enumeration (≤ 20 intervals) | Optimal schedules | Component E | Exact match | Independent algorithm |
| B-11 | Zhang et al. (2026) open code | Single-day peak-shaving outcomes | Cross-implementation check of single-day aggregate dynamics on their published case | Qualitative agreement on herding and secondary-peak phenomena under matched assumptions | External code |
| B-12 | Kleinman Center results, if published | Data-center response around 4CP events | External calibration target for existing-load behavior | Reported as comparison; not used if unpublished | External |

## 4. Structured search protocol (re-run before submission)

- **Sources.** Google Scholar, SSRN, arXiv (econ.GN, eess.SY, cs.DC), RePEc/IDEAS, IEEE Xplore, ScienceDirect, PUCT interchange (Projects 58000, 58481, 58482, 58484), ERCOT committee materials.
- **Queries.** "coincident peak" AND (transmission OR capacity) AND (data center OR flexible load OR demand response); "4CP" OR "12CP" AND ERCOT; "minimum billing demand" AND "large load"; "coincident peak" AND (forecast OR prediction); "peak load contribution" AND (strategic OR endogenous).
- **Inclusion.** Works that model or measure CP-based allocation incentives, CP forecasting, flexible computing loads' grid interaction, or large-load tariff design.
- **Record.** Query, date, database, hits, screened, included, with reasons, stored in `docs/literature/search_log.csv`; included works enter the reference database only after verification.
