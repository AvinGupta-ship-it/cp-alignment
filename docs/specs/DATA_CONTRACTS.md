# Data Contracts

Companion to `RESEARCH_MANUAL.md` §7. Machine-readable schemas are in `specs/schemas/records.yaml`; this document defines the source registry, acquisition verification, storage layers, conventions and the meaning of each record type.

## 1. Source registry

`Use` indicates calibration (C), validation (V), both with disjoint partitions (C/V), or input only (I). `Access` records whether authentication, registration or fees apply. A source is admitted to the full configuration only after its acquisition script has run, its checksum has been recorded, and its fields match the expected layout; the registry status is updated by the acquisition step (`results/validation/source_status.json`).

| ID | Product | Responsible organization | Location | Access | Granularity, coverage, time convention | Units and meaning | Use | Registry status at specification |
|---|---|---|---|---|---|---|---|---|
| DS-01 | Official 4CP intervals and ERCOT 4CP load (1996–2020 archive; annual 4CP reports thereafter) | ERCOT | `ercot.com/files/docs/2022/01/13/1996-2020_FourCoincidentPeakCalculations.zip`; annual reports filed at PUCT (e.g., Project No. 55999, Item 84 for 2024) | public, no registration | one 15-minute interval per summer month; interval-ending local time (to confirm in files) | MW, settlement basis | V | location verified |
| DS-02 | DSP 4CP calculations | ERCOT | data product NP9-83-M | public | per DSP per summer month | MW | V (Component A), I (Component G) | location verified |
| DS-03 | Wholesale transmission service charges (TCOS by TSP, source docket, access fee, DSP 4CP) | PUCT | final matrices and orders, Dockets 54507, 56050, 57491, 59080 (R-13) | public records | annual | USD/yr, kW, USD/(kW·yr) | V | acquired; Parameters sheets parsed |
| DS-04 | Hourly Load Data Archives (native load by weather zone) | ERCOT | `ercot.com/gridinfo/load/load_hist` | public | hourly; hour-ending local time; previous month posted after settlement | MW (hourly average) | C/V (proxy calibration on alternating months); I (E05 temperature weighting, E17 weather-zone load shapes) | acquired |
| DS-05 | Fuel Mix Report (generation by fuel, including storage and DC-tie entries where present) | ERCOT | `ercot.com/gridinfo/generation` (annual workbooks) | public | 15-minute; local interval-ending (to confirm) | MW or MWh per interval (to confirm; converted to MW) | I (proxy construction) | to verify columns and coverage |
| DS-06 | Wind and solar actual generation | ERCOT | Fuel Mix (DS-05), `Wind` and `Solar` rows (`Sun` in some 2011–2012 sheets, combined) | public | 15-minute | MW | I (net load) | acquired with DS-05 |
| DS-07 | Historical RTM Load Zone and Hub Prices | ERCOT | data product NP6-785-ER (annual archives) | public | 15-minute settlement intervals; delivery date, hour ending, interval and repeated-hour flag | USD/MWh | I, V | acquired 2010–2026; HB_HUBAVG, HB_NORTH and HB_HOUSTON harmonized |
| DS-08 | Real-time price adders (reserve and reliability) | ERCOT | NP6-793-ER (report type 13240), annual files June 2014 onward | public | 15-minute settlement intervals | USD/MWh | I (stress indicator) | acquired 2014–2026: ORDC on-line and off-line reserve adders (RTRSVPOR, RTRSVPOFF) and reliability deployment adder (RTRDP) until the December 2025 real-time co-optimization launch, then reliability deployment adders by product (RTRDPA for energy) |
| DS-09 | Operating notices, EEA and Watch events, conservation appeals | ERCOT | conservation fact sheet (*Use of Energy Conservation*, January 2024) and news release titles 2019–2026 | public | event dates; hours where stated | categorical | I (stress indicator) | compiled for 2018–2026 in `specs/events/ercot_conservation_emergency.csv` (32 days; default windows where hours are not stated; Weather Watches excluded) |
| DS-10 | Monthly Operations Reports (15-minute monthly maximum demand and interval) | ERCOT (ROS) | `ercot.com/files/docs/…/Monthly-Operations-Report` (e.g., May 2026) | public | monthly | MW, interval ending | V | example verified |
| DS-11 | GHCN-hourly station observations (successor to Global Hourly/ISD, whose output ends in August 2025) | NOAA NCEI | `ncei.noaa.gov/oa/global-historical-climatology-network/hourly/access/by-year/<year>/parquet/` | public | sub-hourly reports; UTC | °C, dew point, with quality codes | I | acquired for 10 first-order stations (KABI, KAUS, KBRO, KCRP, KDFW, KIAH, KMAF, KSAT, KSPS, KTYR), 2010–2026; identifiers `USW000<WBAN>` with WBAN from `isd-history.csv`, checked against the GHCN-hourly station list |
| DS-12 | EIA-930 balancing authority data for ERCO: demand, day-ahead demand forecast, net generation, interchange | U.S. EIA | six-month CSV files from the Hourly Electric Grid Monitor download page | public, no key for files | hourly since 1 Jul 2015; UTC and local columns | MWh per hour | I (forecast information), V (hourly demand) | acquired 2015–2026; demand, demand forecast, net generation and total interchange harmonized |
| DS-13 | Seven-Day Load Forecast by Model and Weather Zone | ERCOT | Public API report NP3-565-CD, archive endpoints; downloaded by the repository's manually triggered CI job (`.github/workflows/ercot-forecast-archive.yml`) with API credentials held as repository secrets | free registration, subscription key, ID token | hourly postings of hourly forecasts; the API archive begins 11 December 2023 | MW | I (day-ahead decision variant) | acquired: 2,214 postings, 11 Dec 2023 to 22 Dec 2026, the latest at or before 08:45 and 14:45 Central each day; harmonized to the in-use model's system total (`InUseFlag`) by forecast hour |
| DS-14 | Day-Ahead Market settlement point prices | ERCOT | data product NP4-180-ER (annual archives) | public | hourly; published before the operating day | USD/MWh | I | acquired 2010–2026; harmonized for HB_HUBAVG, HB_NORTH and HB_HOUSTON by UTC hour start (`dam_prices` build target), complete hourly series |
| DS-15 | Demand response reports and board analyses | ERCOT | e.g., *Strategic Discussion on Resource Adequacy and the Role of Demand Response* (April 2026) | public | annual or event | MW reductions | V (Level 12) | verified |
| DS-16 | Peak-day reduction estimates in operational reviews | ERCOT | e.g., *Summer 2025 Operational and Market Review* | public | event | MW | I (add-back bounds), V | verified |
| DS-17 | CPI-U, all items (CUUR0000SA0) | BLS | `bls.gov` | public | monthly | index | I | standard |
| DS-18 | Data Center State and Community Impact Report | ERCOT | `ercot.com/files/docs/2026/12/10/ERCOT-Data-Center-State-and-Community-Impact-Report-2026-.pdf` | public | survey snapshot (October 2026) | GW, counts, prices | I (scenario bounds) | verified |
| DS-19 | Large load interconnection status updates | ERCOT | Large Load Working Group materials | public | monthly | MW | I (scenario bounds) | to verify |
| DS-20 | Google cluster-usage traces (2019) | Google | published with documentation; storage access path to verify | license to verify | 5-minute task usage | normalized CPU and memory | I (temporal patterns only) | to verify |
| DS-21 | Alibaba GPU cluster traces (2020, 2023) | Alibaba | `github.com/alibaba/clusterdata` | license to verify | job and instance records | GPU requests and usage | I (temporal patterns only) | to verify |
| DS-22 | Azure public datasets (VM traces; LLM inference traces) | Microsoft | `github.com/Azure/AzurePublicDataset` | license to verify | request and VM records | counts, tokens | I (temporal patterns only) | to verify |
| DS-23 | MIT Supercloud dataset | MIT Lincoln Laboratory | published dataset; access path to verify | license to verify | time series including GPU telemetry | utilization, power (W) | I (power–utilization relation) | to verify |

## 2. Acquisition verification

Before any experiment uses a source, the acquisition step verifies and records: final URL after redirects; HTTP status and content type; file size and SHA-256; the earliest and latest timestamps in the file; the column set against the expected layout; time convention (interval-ending vs interval-start; local vs UTC; DST handling); and units. For sub-hourly system demand, the step enumerates the ERCOT products whose documentation describes 15-minute or finer system demand or load, checks their historical coverage, and selects in this order: (1) a settlement-based 15-minute system demand product covering the sample; (2) an operational 15-minute product covering the sample; (3) the generation-based proxy of `MATHEMATICAL_FRAMEWORK.md` §4.1. The selection and the reasons are written to `results/validation/demand_source_selection.json`.

Historical forecasts: an archived forecast is admitted only if its issue time is recorded or derivable. EIA-930 day-ahead forecasts are treated as available at 08:30 Eastern on the operating day, EIA's documented publication time. Any vintage ambiguity is resolved conservatively (later availability).

## 3. Conventions

- **Timestamps.** `timestamp_utc` (interval start, ns precision, timezone-aware UTC) is the primary key for all interval data. `local_start` (America/Chicago) and flags `is_dst`, `repeated_hour` (the second 01:00–02:00 hour in November) and `day_intervals` (92, 96 or 100) are derived. Source conventions are preserved in `source_label` columns in `data/interim`.
- **Billing periods.** `billing_year_12cp` = year of the September in which the 12-month period ends; `billing_year_4cp` = calendar year of the summer.
- **Units.** Power MW (float64); energy MWh; prices USD/MWh; rates USD/(kW·yr) with internal MW conversion explicit; temperatures °C. A unit registry in `cpalloc.units` performs all conversions; raw numeric literals for conversion factors are prohibited outside it (lint rule).
- **Money.** Nominal USD with `usd_year`. Real values computed only in reporting functions with an explicit base year.
- **Identifiers.** `source_id` (DS-xx), `rule_id` (from `specs/rules/`), `scenario_id` (hash of the scenario tuple), `run_id` (UUID per execution), `data_vintage` (retrieval date of the newest raw file used).
- **Provenance class.** One of `official_observation`, `official_revised`, `official_publication`, `published_estimate`, `literature_bound`, `scenario_input`, `simulated_outcome`, `derived_estimate`.

## 4. Storage layers

| Layer | Content | Mutability | Format |
|---|---|---|---|
| `data/raw/` | Downloaded files exactly as served | immutable; new vintage → new folder | original |
| `data/interim/` | Parsed, typed tables with native labels and UTC keys | regenerated | Parquet (zstd), partitioned by source and year |
| `data/processed/` | Harmonized system panel, proxy series, event catalog, stress series, forecast issues | regenerated | Parquet partitioned by year/month |
| `data/model/` | Scenario panels, archetype paths, peak probabilities | regenerated | Parquet |
| `results/` | Experiment outputs with JSON sidecars | append-only by `run_id` | Parquet + JSON |

## 5. Missingness and eligibility

- A month is **eligible for peak identification** if ≤ 0.5 % of intervals are missing and no missing interval lies within 2 % of the running maximum at the time of the gap; otherwise its peak is reported as unidentified.
- A day is **eligible for forecast evaluation** if the forecast issue for that day exists at decision time and realized demand is complete over the target hours.
- Missing values are never interpolated in candidate peak windows. Interpolation is permitted only for non-candidate intervals in plotting, and is flagged.

## 6. Record types

Each record type in `specs/schemas/records.yaml` defines fields, types, units, allowed values, validation constraints and schema version. Summary:

| Record | Key | Principal fields | Constraints |
|---|---|---|---|
| `RuleSpec` | `rule_id` | status, citations, billing period, interval, peak selection, determinant, floors, rate, duration, applicability, interpretations | every field has `citation` or `interpretation` |
| `SystemInterval` | `timestamp_utc` | demand (official or proxy), generation, DC-tie export, storage charging, wind, solar, net load | net load = demand − wind − solar (tolerance 1e-6 MW) |
| `NativeLoadHour` | `timestamp_utc` (hour start) | weather-zone and ERCOT native load | ERCOT = Σ zones within 1 MW |
| `PriceInterval` | `timestamp_utc`, `settlement_point` | real-time price, adders, day-ahead price | finite; adders ≥ 0 |
| `WeatherHour` | `timestamp_utc`, `station_id` | temperature, dew point | physical range checks |
| `ForecastIssue` | `issue_time_utc`, `target_time_utc`, `product` | point forecast, quantiles, `available_at` | `available_at` ≤ decision time when used |
| `PeakProbability` | `issue_time_utc`, `rule_id`, `window_start_utc` | probability, model, scenarios, MC standard error | probabilities in a month sum to 1 ± 1e-9 |
| `EventCatalogRecord` | `rule_id`, `billing_year`, `month` | selected interval/window, MW, identification probability, near-peak set, g₂…g₁₀, δ, stress flags, official match | probability ∈ [0, 1] |
| `StressFlag` | `timestamp_utc`, `indicator` | flag, value, threshold | indicator in enumerated set |
| `ArchetypeParams` | `archetype_id` | CPD, load factor, φ, δ, ramp, h_max, T_d, κ, restart energy, v, covered status, baseline mode | sourced or `scenario_input` |
| `DecisionResult` | `scenario_id`, `site_id`, `billing_year` | schedule reference, determinant and binding term, charges, ledger totals, curtailed and deferred MWh, H, v*, regret, solver diagnostics | ledger balances; solver status optimal or reported |
| `LedgerEntry` | `scenario_id`, `site_id`, `flow_id` | category (transmission, energy, compute, program, penalty), amount USD, usd_year | each flow appears once |
| `AggregateResult` | `scenario_id`, `month` | D, mix, baseline mode, recomputed peak, γ, γ*, fixed-point status, rebound peak | γ ≤ γ* |
| `Determinant` | `rule_id`, `customer_id`, `billing_year` | d⁴, d¹², NCP (by ρ), LLMBD, binding term | LLMBD ≥ each term |
| `Allocation` | `rule_id`, `scenario_id`, `billing_year` | TCOS, Σ billing demand, rate, charges by entity, residual | residual ≤ $1 |
| `IncidenceRecord` | `scenario_id`, `level`, `entity` | share, charge, change, identification status (exact, bounded, scenario), bounds | lower ≤ upper |
| `RunRecord` | `run_id` | code version, configuration hash, input hashes, seeds, solver settings, start and end time, host resources | complete before results are accepted |

### Acquisition record

Every acquired file is recorded as one JSON line in `data/raw/MANIFEST.jsonl` with source identifier, requested and final URL, repository-relative path, byte count, SHA-256 digest, content type, HTTP status and UTC retrieval time. Files live under `data/raw/<source key>/` as listed in `packages/cpflex/src/cpflex/data/registry.py`. Re-acquisition is idempotent; a refreshed file whose digest changed is stored under a `__vintage_<timestamp>` name rather than overwritten.

DS-13 needs account credentials and is retrieved by the `ercot-forecast-archive` workflow, which holds them as repository secrets. Its records carry a `via` field naming the workflow run; their retrieval time is that run's completion time, and the SHA-256 of each file is checked against the run's own `manifest.jsonl` before the file is stored.

## 7. Extension sources acquired for Component M

| ID | Source | Retrieved file(s) | Units and resolution | Use |
|---|---|---|---|---|
| DS-38 | EASIUR county marginal social costs (Heo, Adams and Gao 2016), as distributed by the authors and redistributed in EPA ScienceHub dataset doi:10.23719/1503444 | `EASIUR-input.zip` (member `Marginal-Social-Cost.xlsx`, version 20160122) | 2010 USD per metric ton; county; annual and four seasons; area, 150 m and 300 m releases; VSL $8.8 million (2010 USD), 2005 population and income | Regional damages, H12, H15 |
| DS-39 | InMAP source-receptor matrix marginal values (Goodkind et al. 2019), Zenodo record 3590127, CC BY 4.0 | `marginal_values_updated_110819.zip` | 2011 USD per metric ton; variable-resolution grid (1 to 48 km); ground, low-stack and high-stack layers | Regional damages, H12, H15 |
| DS-49 | EPA sector-based benefit-per-ton estimates, 2024 release | `2025_BPT_PM_results_newHIF.xlsx`, `2025_BPT_O3_results_newHIF.xlsx`, technical support document | 2019 USD per short ton of inventoried emissions, converted to metric tons; state level for internal combustion engines; 2%, 3% and 7% discount rates | Regional damages with ozone pathways, H12 |
| DS-40 | EPA AP-42 section 3.4 (large stationary diesel engines) | `c03s04.pdf` | lb/hp-hr and lb/MMBtu | Emission factor splits |
| DS-17 | CPI-U (CUUR0000SA0) via FRED series CPIAUCNS | `fred_cpiaucns.csv` | monthly index; annual averages of complete years | Dollar-year conversion |
| DS-42 | NOAA Integrated Surface Database hourly observations (stations 722590-03927 Dallas/Fort Worth and 722530-12921 San Antonio, 2015–2024) and IGRA version 2 soundings (USM00072249 Fort Worth, USM00072261 Del Rio, period of record), with the station histories | `noaa/isd/…`, `noaa/igra2/…`, `isd-history.csv`, `igra2-station-list.txt` | hourly surface; twice-daily soundings | AERMET input for E28 |
| DS-50 | EPA SCRAM regulatory models: AERMOD 26135, AERMET, BPIP-PRIME (source, user guides, release memorandum, test cases) | `aermod_source.zip`, `aermod_test_cases.zip`, `aermet_source.zip`, `aermet_test_cases.zip`, `bpipprime.zip` and documentation | Fortran sources compiled with gfortran; test-case outputs compared to EPA's | E28 dispersion modeling |
| DS-51 | PJM summer coincident peaks (5CP) tables 2022–2026, Manual 19 (revision 39) and the 2016 5CP question-and-answer document | `pjm/summer_<year>_peaks_and_5cps.pdf`, `pjm/m19.pdf`, `pjm/faqs_5cps_2016.pdf` | dates, hour ending EPT, unrestricted MW | E36 portability test (register R-19 to R-21) |
| DS-52 | NREL, Cost Projections for Utility-Scale Battery Storage: 2025 Update (NREL/TP-6A40-93281), Table 2 | read at docs.nrel.gov through an extraction service (the host was unreachable for direct download); value used: $334/kWh for a 4-hour system in the 2024 base year, 2024 dollars | USD per kWh of storage | E33 battery cost (status verified-extract) |
| DS-08 | Historical real-time price adders and reserves by SCED interval (NP6-792-ER, report type 13231) | annual workbooks 2015 to 2025 | MW and $/MWh per SCED run; PRC present through 4 December 2025 | Event catalog (E25) |
| DS-36 | ERCOT event records: February 2021 available generation, estimated load and load shed by minute; EEA overviews; conservation history; DOE 202(c) order of September 2023; Winter Storm Fern report | files under `data/raw/ercot/events/` | MW by minute; documents | Event catalog validation and load-shed hours |
