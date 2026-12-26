# Regulatory Source Register and Rule Crosswalk

Companion to `RESEARCH_MANUAL.md`. Vintage cutoff: documents filed or published on or before 21 December 2026. The machine-readable rule specifications in `specs/rules/` cite the register identifiers below field by field.

## 1. Conventions

**Status values.**

- `verified-primary`: the cited clause or figure was read in the issuing authority's document.
- `verified-primary-copy`: the clause was read in a verbatim third-party copy of the authority's text; to be re-read at the authority's site before release.
- `verified-extract`: the authority's document was read through an automated extraction that paraphrases; clause wording must be re-read before it is quoted.
- `secondary`: reported by press, law-firm commentary, or a party's filing; not used for implementation.
- `located`: the document's identity and location are confirmed but its content has not been read.
- `lead`: named in the overview or a secondary source; identity not yet confirmed.

**Monitoring.** Before each release the workflow re-checks the PUCT interchange listings for Project Nos. 58000, 58481, 58482 and 58484 and the *Texas Register* for adopted text, rehearing motions, corrections or appeals, and records the result in `results/validation/register_check.json`.

## 2. Source register

| ID | Document | Issuer | Identifier and location | Date | Status | Clauses relied on |
|---|---|---|---|---|---|---|
| R-01 | Order Adopting Amendments to 16 TAC §25.192 and §25.193; and New §25.252 | PUCT | Project No. 58000, Item 89; `interchange.puc.texas.gov/Documents/58000_89_1711275.PDF` (pp. 1–100), `…_1711276.PDF` (pp. 101–200), `…_1711277.PDF` (pp. 201–208), `…_1711274.ZIP` | Filed 17 Dec 2026, 3:39 pm | verified-primary for the clauses listed | Preamble pp. 1–3; commission response p. 164 (financial security = DSP monthly retail transmission rate × LLMBD × 60; 15-year term; termination balance due within 90 days); §25.192(b)(3)–(9) pp. 174–176; (d)(1)–(3) p. 177; (f)(1)–(4) pp. 181–185; transition paragraphs (2)–(3) p. 191; §25.193(b)(1)–(2) p. 192, (c) pp. 192–194, (d) pp. 194–195, (e) p. 195, (f)(1)–(3) pp. 195–197, (j) pp. 197–198; §25.252(a) p. 199 |
| R-02 | Proposal for Publication, Project No. 58000 | PUCT | Item 10 and ERCOT copy `ercot.com/files/docs/2026/07/23/PUCT-Project-58000-pfp_adopted-9-July-2026.pdf`; 51 TexReg 4778, 4785 (24 Jul 2026) | 9 Jul 2026 | verified-extract; superseded by R-01 | 20-year term; greater-of formula at 100 % of contracted peak demand; commission questions on ratchets and weighted averages |
| R-03 | Texas Register acknowledgment, Project No. 58000 | PUCT | Item 90, `58000_90_1711369.PDF` | 17 Dec 2026 | verified-primary | Effective date of the amended §§25.192, 25.193 and new §25.252: 6 January 2027 |
| R-04 | Staff memorandum and redline; Chairman's memorandum | PUCT | Items 87 (`58000_87_1710772.PDF`) and 88 (`58000_88_1710828.PDF`) | 16 Dec 2026 | located | Reasons for 85 % and 180 payments (not relied on for implementation) |
| R-05 | 16 TAC §25.194, Large Load Interconnection Standards | PUCT | Project No. 58481, order of 18 Sep 2026; rule text effective 8 Oct 2026 (third-party copy hosted by Reed Smith) | 18 Sep 2026 | verified-primary-copy | (b)(1) applicability: large load customer not energized as of the effective date seeking a new single-site interconnection ≥ 75 MW, a first-time expansion to ≥ 75 MW, or an expansion of ≥ 75 MW at a site exceeding 75 MW; definition of contracted peak demand ("total non-coincident peak demand that a large load customer requests … and is ultimately allocated by ERCOT, as stated in the SLLIA") |
| R-06 | 16 TAC §25.192 as in force before the amendment (4CP) | PUCT | `ftp.puc.texas.gov` rule text, "effective 12/20/22" | 20 Dec 2022 | verified-primary | (b)(1): TSP rate = TCOS ÷ average ERCOT June–September coincident peak excluding WSL; monthly charge = TSP monthly rate × DSP previous-year average 4CP. (d): ERCOT files DSP average 4CP by 1 December; ERCOT average 4CP = sum of DSP coincident peaks at the four intervals ÷ 4; measurement per ERCOT protocols. The rule does not state the interval length, which comes from R-15 |
| R-07 | Senate Bill 6, enrolled, 89th Legislature (R.S.) | Texas Legislature | `capitol.texas.gov/tlodocs/89R/billtext/html/SB00006F.htm` | 2025 | verified-extract | Section 6 (evaluation of 4CP; amend rules by 31 Dec 2026); PURA §39.170(a) (curtailment for loads interconnected after 31 Dec 2025), §39.170(b) (competitively procured large-load demand reductions; ≥ 75 MW; ≥ 24-hour notice; excludes loads curtailing in response to wholesale price); §37.0561(c) (75 MW threshold unless lowered); effective-date sections |
| R-08 | Proposed 16 TAC §25.521, Large Load Demand Management Service | PUCT | Project No. 58482; *Texas Register*, Proposed Rules, 14 Aug 2026 | 2026 | verified-extract (existence and scope); status proposed | Only as a labeled hypothetical scenario |
| R-09 | ERCOT report on the 2024 4CP coincident peak load | ERCOT | PUCT Project No. 55999, Item 84 (`55999_84_1445376.PDF`) | Nov 2024 | verified-primary (dates) | 2024 4CP dates: 30 Jun, 1 Jul, 20 Aug, 20 Sep; filed under 16 TAC §25.192(d) and ERCOT Protocols §9.17.1 |
| R-10 | Four Coincident Peak Calculations | ERCOT | `ercot.com/mktinfo/data_agg/4cp`; data product NP9-83-M; archive `1996-2020_FourCoincidentPeakCalculations.zip` | ongoing | verified-primary (existence and location) | Official intervals and DSP 4CP values (benchmarks) |
| R-11 | Evaluation of transmission cost recovery under SB 6 §6 | PUCT | Project No. 58484 (cited by ERCOT, April 2026) | 2025–2026 | lead | Context only |
| R-12 | NRG, *Transmission in ERCOT: Are Residential Customers Paying Too Much?* (remarks of T. Kavulla) | NRG Energy | `nrg.com/assets/documents/energy-policy/ercot-transmission-costs-and-rate-design-remarks-on-feb-25-2025.pdf` | 25 Feb 2025 | secondary | $66.76 per kW-year ("currently"); 116 % increase since 2013 |
| R-13 | PUCT wholesale transmission service charge determinations | PUCT | Dockets 54507 (2023 rates; final matrix item 51, order item 59), 56050 (2024; amended final matrix item 56, order item 60), 57491 (2025; final matrix item 51, order item 58), 59080 (2026; final matrices A and B item 50, order item 88) | 2023–2026 | verified-primary | Postage-stamp rate = sum of TSP access fees: $67.298032 (2023), $66.756998 (2024), $68.547301 (2025), $75.52727 (2026) per kW-yr. Each TSP fee is its TCOS divided by the ERCOT 4CP in effect in that TSP's own rate proceeding, so TCOS ÷ current 4CP differs from the postage-stamp rate (results/validation/component_a.json) |
| R-14 | Oncor TCRF rider | Oncor | Oncor tariff for retail delivery service | Jan 2026 | lead (secondary: $68,550 per MW-year postage-stamp basis) | Retail pass-through example |
| R-15 | ERCOT Nodal Protocols §9.17.1 (4CP determination) | ERCOT | Nodal Protocols Section 9, `09-120126_Nodal.docx` | 1 Dec 2026 | verified-primary | Coincident peak determined from settlement data at 15-minute settlement intervals; the official ERCOT peak quantity is generation-based (net output of Generation Resources, ESRs, settlement-only generators and block load transfers, plus DC-tie imports, less DC-tie exports and WSL) |
| R-16 | Staff response to the IMM 2024 State of the Market Report | PUCT | Project No. 34677, `34677_25_1530801.PDF` | 2025 | verified-extract | Open IMM recommendation 2015-1, "Modify TCOS away from 4CP method" |
| R-17 | T&D World, "PUCT Enacts New ERCOT Large-Load Transmission Cost Rules …" | press | `tdworld.com/policy/news/55426106/…` | 18 Dec 2026 | secondary | Context; quoted criticism (R. Thornton, IDEA) |
| R-18 | Draft report recommending certification of large computational loads ≥ 25 MW | PUCT | Project No. 58847 (as reported) | 2026 | secondary | Context only |
| R-19 | PJM Manual 19: Load Forecasting and Analysis, revision 39 | PJM | `www.pjm.com/-/media/DotCom/documents/manuals/m19.ashx` (`data/raw/pjm/m19.pdf`, DS-51) | effective 30 Jun 2026 | verified-primary | §4.3 Peak Load Allocation (5CP): hourly metered load and load drop estimates for 1 June to 30 September; unrestricted load = metered load plus load drop estimates; the five highest non-holiday weekday RTO unrestricted daily peaks are the 5CP; EDC methods typically use customers' shares of RTO actual peaks |
| R-20 | Questions on 5CPs and Peak Shaving (Summer-Only Capacity Resources Task Force, 6 May 2016) | PJM | `data/raw/pjm/faqs_5cps_2016.pdf` (DS-51) | 2016 | verified-primary | Items 1–4: 5CPs are the five highest daily unrestricted RTO peaks from 1 June to 30 September, published around mid-October and used by EDCs to produce peak load contributions |
| R-21 | Summer 2022–2026 Peaks and 5CPs | PJM | `data/raw/pjm/summer_<year>_peaks_and_5cps.pdf` (DS-51) | posted after each summer, some revised | verified-primary | RTO coincident peak dates, hour ending EPT and unrestricted MW |

## 3. Rule-to-equation crosswalk

| Clause (R-01 unless noted) | Text element | Equation (MF) | Rule-spec field |
|---|---|---|---|
| §25.192(b)(6) | "12 30-minute intervals … highest ERCOT system demand, excluding … export … and wholesale storage load … each month … measured over each 30-minute period that starts at the beginning of each hour and at each 15-minute increment thereafter … October 1 … through September 30" | MF §2.1 (12CP) | `ercot_12cp_2026.peak_selection`, `interval.length_min=30`, `interval.rolling_step_min=15`, `billing_period.start=10-01` |
| §25.192(b)(3) | DSP 12CP demand value = average of 12 coincident demand values; includes transmission-voltage load; excludes exports and wholesale storage load | MF §2.2 | `determinant.aggregation=mean`, `peak_selection.exclusions` |
| §25.192(b)(4), (f)(2)(A)(i) | DSP billing demand = DSP 12CP value + Σ(LLMBD − 12CP demand); highest LLMBD in the period | MF §2.4 | `adjustments.llmbd_to_dsp` |
| §25.192(d)(1)–(2) | Rate = TCOS ÷ Σ DSP billing demands; monthly charge = monthly rate × previous year's DSP billing demand | MF §2.4 | `rate.numerator=tcos`, `rate.denominator=sum_billing_demand`, `rate.lag_years=1` |
| §25.192(f)(1) | 12-month period ending the last day of the preceding September; settlement-quality meter data for large loads of non-IOU DSPs | MF §2.1, §4.1 | `billing_period`, `measurement.basis=settlement` |
| §25.192(f)(2)(B)–(C) | Adjustment commences on facility energization; discontinued after 15 years or on termination | MF §2.3 | `ercot_llmbd_2026.duration` |
| §25.192 transition (2)–(3), p. 191 | Initial report by 1 Dec 2027 from 1 Oct 2026–30 Sep 2027 data; effective with next docket | — | `vintage.first_measurement_period`, `vintage.first_billing` |
| §25.193(f)(1) | DSP charges REP of a §25.194 large load customer based on LLMBD | MF §2.3 | `ercot_llmbd_2026.applicability` |
| §25.193(f)(2)(A) | Greater of 85 % CPD; highest NCP in the 12-month period ending 30 Sep; 12CP demand | MF §2.3 | `floors[0..2]` |
| §25.193(f)(2)(B) | Expansion: 12CP demand + 85 % CPD, capped at total interconnection capacity, not below total 12CP demand | MF §2.3 | `floors_expansion` |
| §25.193(f)(3) | Billing from energization of delivery facilities, irrespective of customer energization; no less than 15 years; back-billing permitted | MF §2.3 | `duration.min_years=15`, `commencement` |
| §25.193(c)–(d) | TCRF updates 1 Mar and 1 Sep; class allocator coincident with 12CP intervals, adjusted for LLMBD | MF §2.5 | `tcrf` |
| §25.193(j) | IOU DSPs apply for 12CP class allocators and billing units by 1 Jun 2027 | — | `vintage.retail_transition` |
| §25.252(a); §25.194(b)(1) (R-05) | Applicability to large load customers subject to §25.194 | MF §2.3 | `applicability.threshold_mw=75`, `applicability.not_energized_before=2026-10-08` |

## 4. Interpretations requiring alternatives

| ID | Question | Default | Alternatives | Consequence measured in |
|---|---|---|---|---|
| I-01 | Month of a window starting at 23:45 on a month's last day | month of window start | exclude straddling windows | E02 (count of affected months) |
| I-02 | Ties in window demand | earliest window; tie set recorded | latest; average over tie set | E02 |
| I-03 | NCP metering resolution for §25.193(f)(2)(A)(ii) | 15-minute | rolling 30-minute; clock-aligned 30-minute; hourly | E05 (ω and binding frequency of the 12CP term) |
| I-04 | Contracted peak demand basis in the expansion formula | incremental contracted demand | total contracted demand | E05 |
| I-05 | LLMBD used in each month's wholesale adjustment | highest LLMBD in the 12-month period (clause text) | — | — |
| I-06 | ERCOT system demand measurement for 12CP | settlement-based demand (by analogy to 4CP and §25.192(f)(1)) | operational demand | E01 (proxy benchmarks) |
| I-07 | First year in which 12CP determinants set charges | docket approving DSP billing demands after the 1 Dec 2027 report | — | Reported as inference, not as a verified date |
| I-08 | Effective date of the amended sections | 6 Jan 2027 | resolved: verified from R-03 | — |
| I-09 | Holidays excluded from PJM 5CP candidate days ("non-holiday weekday", R-19) | prespecified: NERC holidays with Sunday-to-Monday observance; bundled rule since E36: observed federal holidays | the other calendar | E36: PJM's 2026 5CP passes over Friday 3 July 2026 (federal observance of a Saturday Independence Day, not a NERC holiday) although proxy load that day exceeded the published fifth peak by 2.5 GW; the E36 decision is reported under the prespecified NERC default |
| I-10 | Public proxy for PJM RTO unrestricted hourly load | EIA-930 hourly demand of the PJM balancing authority (restricted: excludes load drop estimates) | PJM metered load (account-gated feed) | E36 (selected days and hours; MW differences reported) |

## 5. Clause-by-clause audit of the project overview

| # | Overview statement | Status | Evidence and correction |
|---|---|---|---|
| 1 | PUCT replaced 4CP with 12CP in December 2026 (Project No. 58000) | Verified | Order adopted and filed 17 Dec 2026 (R-01). First 12CP measurement period 1 Oct 2026–30 Sep 2027; first charges follow the docket after ERCOT's 1 Dec 2027 report |
| 2 | 12CP uses ERCOT's monthly system peak in all 12 months, October through September | Verified, refined | Peaks are the highest 30-minute periods starting at every 15-minute increment, excluding exports and wholesale storage load (§25.192(b)(6)) |
| 3 | Interval length 15 minutes (4CP) vs 30 minutes (12CP) | Verified | 12CP: §25.192(b)(6) as adopted. 4CP: §25.192(d) defers measurement to the protocols, and Protocols §9.17.1 uses 15-minute settlement intervals (R-06, R-15). The order rejected 15-minute 12CP intervals as weakening protection against cost avoidance |
| 4 | Billing demand is the customer's average in the intervals and sets the next year's charge | Partially verified | Wholesale: DSP billing demand of the previous year sets monthly charges (§25.192(d)(2)). Customer-level rate design follows DSP tariffs |
| 5 | 15-year take-or-pay minimum bill for loads ≥ 75 MW, "85 % of contracted peak or 12CP demand" | Corrected | Greater of 85 % of CPD, the customer's highest annual NCP, and 12CP demand (§25.193(f)(2)(A)); applies to customers subject to §25.194 (not energized as of 8 Oct 2026; new ≥ 75 MW or qualifying expansions); expansions use an additive formula (§25.193(f)(2)(B)); no less than 15 years (§25.193(f)(3)) |
| 6 | Legal basis: SB 6 §6; amends §§25.192–25.193; adds §25.252 | Verified | R-01, R-07 |
| 7 | Effective with the next annual transmission-rate order; first 12CP billing year unconfirmed | Refined | See row 1 and I-07, I-08 |
| 8 | July 2026 proposal: 20-year minimum; greater-of contracted peak, highest NCP, 12CP | Verified (extract) | R-02 |
| 9 | $66.76 per kW-year in 2025 | Corrected | $66.756998 is the 2024 postage-stamp rate (Docket 56050), still in effect in February 2025 before the 2025 matrix was approved. The 2025 rate is $68.547301 and the 2026 rate $75.52727 (R-13) |
| 10 | A 100 MW site avoiding every peak saves about $6.7 million per year | Arithmetic verified at a fixed rate | $66.76 × 100,000 kW = $6.676 million. It is a gross transmission-charge reduction, not a net benefit or a system saving, and does not apply to covered new interconnections (P2) |
| 11 | Each avoided peak worth ¼ (4CP) vs 1⁄12 (12CP) | Verified as identity (P1) | Fixed rate and no floor; becomes a unit test |
| 12 | Critics warn that retiring 4CP and adding minimum bills weakens curtailment incentives | Verified as reported | R-17 quotes R. Thornton (IDEA) that the shift could weaken the reward for curtailing at summer peaks; other critics unnamed |
| 13 | The work extends a funded Penn Kleinman Center project | Corrected | The program is independent. The Kleinman project page (dated 1 Jun 2026) describes estimation of data-center demand changes around 4CP events and price effects using bid and dispatch data |
| 14 | The rule change turns that question into a before-and-after comparison | Corrected | No post-implementation data exist in the confirmatory window; before-and-after analysis is extension X1 |
| 15 | 90th Legislature convenes 12 January 2027 | Consistent with the constitutional schedule (second Tuesday of January of odd-numbered years); not independently confirmed | To verify before testimony preparation |
| 16 | Project No. 58847 draft report recommends certification for large computational loads ≥ 25 MW | Secondary (R-18) | Not relied on |
| 17 | ERCOT Data Center State and Community Impact Report supports capacity scenarios | Verified with scope limit | Covers not-yet-energized facilities ≥ 25 MW from an October 2026 RFI; developer-reported; not operating capacity |
| 18 | gridstatus as a data source | Clarified | A client library, not the authoritative origin; acquisition uses ERCOT and EIA files directly |
| 19 | 4CP uses settlement meter data | Verified | Protocols §9.17.1 determines the coincident peak from settlement data (R-15); 12CP additionally requires settlement-quality meter data for large loads of non-IOU DSPs (§25.192(f)(1)(A)–(B)) |
| 20 | SB 6 creates a competitively procured demand-reduction service for loads ≥ 75 MW with 24-hour notice | Verified, extended | PURA §39.170(b) also excludes loads that curtail in response to wholesale prices; implementing rule proposed (R-08), not adopted at cutoff |
| 21 | Testimony procedures (House online comments; Senate written testimony) | Unverified | Verify at preparation |
| 22 | Reuse venues (Stanford Law & Policy Review contest, USAEE award, APPA DEED) | Unverified | Verify at preparation |
| 23 | H1–H4 | Re-evaluated | Manual §4 |
