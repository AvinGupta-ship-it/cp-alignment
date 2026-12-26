# Changelog

Release notes follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and versions
follow semantic versioning. From 1.0.0 the public APIs of `cpalloc`, `cpflex` and `dcatlas` are
the names in `docs/public_api.txt` (see the documentation's API stability page).
The "Methods" section records changes to the prespecified experiments.

## [Unreleased]

### Added

- Version 1.0.0 DOI (10.5281/zenodo.25650294) in `CITATION.cff`, the README and the
  documentation site.
- Documentation site address (https://avingupta-ship-it.github.io/cp-alignment/) in the README, `CITATION.cff`, the MkDocs
  configuration and each package's project URLs.

## [1.0.0] - 2026-12-26

First stable release. Adds the `dcatlas` census package, the Texas data center extension
(instrument register, campus response attribution, emergency event catalog and deployment
replay, three-model damage ensemble, AERMOD near-field study, co-location netting, census
version 1) with experiments E19-E36 and manuscripts M3-M5, freezes the public API, and adds the
documentation site.

### Added

- Zenodo DOIs (concept 10.5281/zenodo.25623599; version 0.1.0 10.5281/zenodo.25623600) in
  `CITATION.cff`, the README and the manuscripts.
- Author ORCID iD in `CITATION.cff`, `.zenodo.json` and the manuscripts.
- `EXTENSION_MANUAL.md`: specification of the extension to facility-side flexibility,
  emergency curtailment and air-quality effects of colocation data centers in Texas
  (Components I–P, hypotheses H9–H16, experiments E19–E36, release 1.0.0).
- `docs/specs/LARGE_LOAD_REGISTER.md` (instrument register LL-01 to LL-38) and
  `docs/specs/PUBLIC_RECORD_REGISTER.md` (public facts PR-01 to PR-15, including EIA-860
  generator data for Thad Hill Energy Center).
- `cpflex.facility`: operator-controlled resources (UPS and battery storage, thermal coast,
  engine fleets with Tier 2 emission ceilings), response attribution with the substitution
  share σ, and Proposition P10, verified by property tests and a time-indexed linear program.
- `paper/comments/tceq_2026_021_113`: comment on TCEQ Rule Project No. 2026-021-113-AI.
- `dcatlas` (new package): raw store with manifest; TABS source (search API, code tables, detail
  pages parsed to entity-level fields only, keyword classifier), with tests on a synthetic
  fixture.
- `dcatlas.sources.cyrusone` and `studies/txdc/acquire_cyrusone.py`: the census known population
  from CyrusOne's public Texas facility pages, with published capacity, generator, UPS and
  cooling specifications.
- `dcatlas.sources.tceq_psei` and `dcatlas.sources.icis_air`: TCEQ point source emissions
  inventory site summaries (2010–2023) and EPA ICIS-Air facilities with engine-rule subparts,
  with Texas data center candidate selection (7 and 12 sites).
- `studies/txdc/known_population.py`: preliminary place-level coverage of the known population
  by source (`results/e21/known_population_place_level.csv`).
- `dcatlas.geocode` and `dcatlas.link`, and `studies/txdc/build_census.py`: census version 0
  (502 records, 283 facility clusters, 203 located).
- `cpflex.data.sced60` and `studies/txdc/e29_host_output.py`: host-generator output at 33
  reconstructed 12CP windows from ERCOT 60-day SCED disclosures (E29, H14).
- `cpflex.externality`: Gaussian plume screening with Briggs dispersion and buoyant rise,
  damage tables; `studies/txdc/e28_nearfield_screening.py` (E28, H13 screening).
- `cpflex.facility.selfgen`: transmission value of self-generation under the LLMBD with
  Proposition P11 property tests against the bundled rule.
- `dcatlas.estimate` and `studies/txdc/e21_mse.py`: log-linear capture-recapture with bootstrap
  intervals; diagnostic estimates on census version 0.
- `studies/txdc/e24_flex_envelopes.py`: operator-only flexibility envelopes and substitution
  share for nine public-record campus twins (E24, H11).
- `studies/txdc/acquire_tabs.py`: TABS acquisition for the census (483 project registrations,
  including 84 registered to CyrusOne).
- `dcatlas.sources.tceq_fop` and `studies/txdc/acquire_tceq_fop.py`: TCEQ Title V statements of
  basis and draft permits for data centers, with site, permit, NAICS and emergency generator
  counts.
- `cpflex.emergency`: deployment allocation across sites by damage-weighted ordering, pro rata and
  linear programming, with Proposition P14 tests.
- `studies/txdc/e29_reconcile.py`: reconciliation of host-generator SCED output against EIA-923
  net generation (within 1 % in the two months tested).
- `cpflex.externality.models`: regional damage ensemble (EASIUR county values by season, InMAP
  source-receptor matrix marginal values by grid cell, EPA benefit-per-ton values for engines in
  Texas with ozone pathways), Tier 2 and AP-42 emission scenarios, CPI conversion and a common-VSL
  variant; `studies/txdc/acquire_damages.py`.
- `cpflex.emergency.catalog` and `studies/txdc/e25_event_catalog.py`: event catalog from ERCOT
  physical responsive capability by SCED run (2015 to December 2025) with the EEA trigger schedule,
  validated against declared events (E25); `studies/txdc/acquire_reserves.py` and
  `acquire_events.py`.
- `studies/txdc/e27_site_damages.py` and `e27_h12.py`: damages per MWh of backup generation at
  203 census sites by model, and the H12 decision (E27).
- `dcatlas.geocode.county_url` and `parse_county`: county lookup for coordinates.
- Registers: LL-40 (EEA trigger schedule), LL-41 (declared events), PR-17 (InMAP grid check),
  PR-18 (EPA engine benefit-per-ton values).
- `cpflex.emergency.replay`: cost curves for pro rata, damage-weighted and cleanest-technology
  rules and a fuel-limited stepper, tested against the allocation module.
- `studies/txdc/e22_backup_ratios.py`: 13 Title V data center permits with generator counts and
  rating floors, geocoded and linked to the census (E22, H10 undetermined); register PR-19.
- `studies/txdc/e26_e31_replay.py`: deployment replay over 639 catalog episodes and February
  2021, and the deployment-rule comparison (E26, E31, H15).
- `studies/txdc/e30_cost_shift.py` (E30) and `studies/txdc/e32_selfgen_value.py` (E32, H16).
- `dcatlas.sources.tceq_fop.rating_floor_kw`.
- `cpflex.instruments` and `specs/instruments/*.yaml`: eight large-load instruments encoded with
  a validated schema tied to the register (E19).
- `cpflex.externality.aermod` and `studies/txdc/build_aermod.sh`: AERMOD 26135, AERMET and
  BPIP-PRIME compiled from EPA's sources; control-file writers and output readers;
  `e28_aermod_validation.py` reproduces EPA's test-case outputs; `e28_aermod.py` and
  `e28_aermod_rings.py` model 1-hour NO2 for an archetype campus in shortage hours (H13).
- `studies/txdc/acquire_met.py` (ISD surface and IGRA upper-air data) and
  `acquire_aermod.py`.
- `studies/txdc/e21_h9.py`: census version 1 with Title V permits as a fourth source, recall on
  the known population and multiple-systems estimates (H9 refuted: documented partial
  inventory); `release_census.py` writes the public facility table.
- `studies/txdc/figures/`: Figs. X1-X4 and X6-X10; `studies/txdc/tables/`: value macros and the
  hypothesis table for the extension manuscripts.
- Manuscripts: `paper/m3` (flagship), `paper/m4` (data descriptor), `paper/m5` (co-location
  and allocation); `paper/technical_note_x` and `paper/policy_brief_x`.
- `.github/workflows/ci.yml`: lint, type checks and tests on Linux, macOS and Windows.
- `docs/specs/EXTENSION_FRAMEWORK.md` (notation, attribution, instrument map, damage-adjusted
  value, netting algebra, Propositions P10-P14 with proofs and their tests) and
  `docs/specs/EXTENSION_EXPERIMENTS.md` (E19-E36 with variables, criteria and outputs).
- `cpflex.facility.netting`: Proposition P13 quantities (shifted determinant, bound, rate
  factor); `packages/cpflex/tests/test_limits.py`: P12 and P13 property tests and negative
  controls for P10-P14 (E35).
- `cpalloc`: season-scoped peak selection (`scope: period`, `peaks_per_period`,
  `one_per_local_day`), weekday and holiday day filters, NERC and federal holiday calendars, and
  an optional rate block; bundled rule `pjm_5cp_summer`.
- `studies/txdc/acquire_pjm.py` and `e36_portability.py`: PJM's summer five coincident peaks
  2022-2026 reproduced from EIA-930 demand (E36; 25 of 25 days and 24 of 25 day-hours with
  federal holidays, 24 and 23 with the prespecified NERC calendar, so the criterion is recorded
  as not met). Register R-19 to R-21, interpretations I-09 and I-10; sources DS-51 and DS-52.
- `studies/txdc/e23_implied_runtime.py` (E23), `e33_substitutes.py` (E33, battery substitution
  and gross cost) and `e34_ablations.py` (E34, H12 and H15 under seven alternatives; every
  decision unchanged).
- `e28_aermod_rings.py` reports calm and missing hours and shares among modelable hours.
- `paper/m3/si.tex` (supplement) and `studies/txdc/tables/si_tables.py`; `paper/outreach_x`
  (one-page research summary); `paper/oped_x` (op-ed draft for the researcher's decision);
  extension entries in `paper/CITATION_CHECK.md`.
- `release_census.py --bundle` writes the deposit bundle (CSV, Parquet, GeoJSON, permit table,
  data dictionary, coverage report).
- Register PR-20 (AERMOD validation); source DS-50 (EPA SCRAM models; the raw manifest's model
  files are relabeled from DS-42).

- Documentation site (`docs/site`, MkDocs with API reference from docstrings, executed examples,
  methods and validation, the census atlas and this changelog), built with warnings as errors in
  CI and published by the manually triggered `pages.yml` workflow.
- Public API declared in every module's `__all__`, recorded in `docs/public_api.txt` and
  checked by `tools/public_api.py` and a test; policy in the documentation's API stability page.
- `Makefile` targets `data`, `experiments`, `paper`, `docs`, `test`, `check`, `hashes`,
  `check-hashes` and `release`; `tools/result_hashes.py` records the digests of all result tables
  in `results/RESULT_HASHES.txt`.
- `.github/workflows/release.yml` builds the artifacts, tags the commit and publishes the
  GitHub release for a given version, with notes from `.github/release-notes/`.
- `tools/build_release.py` builds `dcatlas` and the census deposit bundle and digests the
  extension documents; CI builds wheels, installs them into a clean environment and runs the
  documentation examples.
- Tests raising coverage to 97 % (`cpalloc`), 98 % (`dcatlas`) and 86 % (`cpflex`), including an
  end-to-end run of the decision pipeline on synthetic data.

### Changed

- E25 annual summary: `implied_eea` (a count) renamed `episodes_reaching_eea`, with
  `deepest_implied_eea` added.
- Census version 1: the four geocoded facilities without a county code from the geocoder receive
  one by point-in-polygon lookup in the 2023 county boundaries.
- `cpflex.data.official` records corrupt workbooks as parse failures.

### Migration from 0.1.0

- New package `dcatlas`; install it alongside `cpalloc` and `cpflex`. `cpflex` 1.0.0 requires
  `cpalloc` 1.0.0 or later.
- `cpalloc.CoincidentPeakRule.rate` may be `None`; code that read rate fields unconditionally
  should check for it. Existing rule files load unchanged.
- `cpalloc` rule specifications accept `peak_selection.scope`, `peaks_per_period`,
  `one_per_local_day` and `day_filter`; their defaults reproduce the 0.1.0 behavior.
- New `cpflex` subpackages and modules (`facility`, `emergency`, `externality.models`,
  `externality.aermod`, `instruments`) add names without changing existing ones.

## [0.1.0] - 2026-12-25

### Added

- `cpalloc`: rule specifications for ERCOT 4CP, 12CP (PUCT Project No. 58000) and the large
  load minimum billing demand, shipped with the package (`cpalloc.bundled`); peak selection with
  ties; coincident and non-coincident determinants at four metering resolutions; minimum billing
  demands for new and expanded interconnections; revenue allocation with reconciliation;
  incentive densities.
- `cpflex`: public data acquisition with digests; system demand proxy; peak catalog with
  identification probabilities; stress indicators; forecast models and metrics; staged
  information sets; myopic, receding-horizon and mixed-integer decision models; facility and
  minimum-bill models; aggregate response with the load-duration bound, centralized benchmark and
  response-aware fixed point; run records.
- Study workflow: experiments E01-E18 with result tables, figures 1-9, main manuscript,
  Supplementary Information, technical note, policy brief and research summary, all numbers
  generated from result files.

## Methods

### EXPERIMENTS.md 1.7.0

**E09.** The first full-configuration run estimated Shapley effects from 150 random permutations, which left Monte Carlo errors large enough to produce negative effects. The estimator now uses 600 permutations and reports a standard error for each effect. The Shapley effects are exploratory; the Sobol and Morris statistics and the surrogate verification are unchanged.

### EXPERIMENTS.md 1.6.0

**E17.** The first full-configuration run compared each covered archetype's LLMBD charge with its charge as an ordinary 12CP load at the rate of the scenario without new covered loads, which mixes two rates. The comparison now bills the profile as an ordinary 12CP load in the same 10 GW scenario, at that scenario's rate. The covered-archetype comparison is exploratory; all other E17 results are unchanged.

### EXPERIMENTS.md 1.5.0

**E05, E11, E14.** The E18 check of P8 found that the capturable depth of a covered load's NCP cap stopped at the larger of 0.85 CPD and the load's 12CP demand. A cap applies to every interval, so it lowers the 12CP demand with the NCP and the LLMBD keeps falling until 0.85 CPD (framework §10). The depth is now NCP − 0.85 CPD. Rerun: E05 (W250 metrics of H2b; the H2b verdict cannot change because its worst case already sat at the 0.15 CPD maximum), E11 (covered-load results) and E14 (H6c). Those analyses are exploratory; all other results are unchanged.

### EXPERIMENTS.md 1.4.0

**E12.** After the first full-configuration run: the non-participating alternatives of existing loads now include no response, which the first run listed only for covered loads (it changes only the mixed site, A5, whose alert rule loses money); break-even payments are also reported by billing year, because February 2021 dominates the averages; and the price relation uses the mean price per net-load bin with finer bins in the top percentile, because the median relation missed scarcity pricing. Where coincident-peak response is allowed, the participant now keeps the better of responding or only following deployments (this too changes only A5). A break-even against the best alternative available under a fixed-price contract (coincident-peak response or none) was added for loads that cannot respond to prices. A5 rows, the by-year values, the fixed-price comparison and the price sensitivity are exploratory.

### EXPERIMENTS.md 1.3.0

**E11.** The first full-configuration run defined the break-even value of computing as the largest v at which the P6 policy earned non-negative net value. That picked isolated profitable pockets at high v where the policy curtailed about one MWh a year and caught a peak by chance. The break-even is now where the policy first stops paying. The break-even table is exploratory; the curves and the covered-load results are unchanged.

### EXPERIMENTS.md 1.2.0

**E08.** After the first full-configuration run, the mixed site (A5) was added with alert budgets of 20 and 40 hours per month, because at the prespecified 10 hours the overview's alert rule caught few peaks. The variants are exploratory; all other E08 results are unchanged.

### EXPERIMENTS.md 1.1.0

**E06.** After the first full-configuration run:

- The scenario model's hour distribution relative to the forecast peak hour is fitted only on days with a forecast. Days before July 2015 had carried a placeholder forecast hour. Correction; it changes alert recall, not probability scores.
- Alert thresholds for M1 and M2 are set on training days with a forecast, and the M1 rule stays a day-of rule. Correction; it changes alert recall.
- Two configurations sharing a scenario-model training window from 12 December 2023 and test years 2025–2026 were added: one with EIA-930 forecasts and one with ERCOT's archived seven-day forecasts (DS-13), compared on common days. Added once DS-13 was acquired.
- Status: Table S6 for the full EIA-930 configuration remains confirmatory; the matched configurations, the paired comparison and the alert tables (Table S7) are exploratory.

**E07.** After the first full-configuration run:

- Under 4CP, months outside June–September are evaluated (with no peak) so that both rules cover the same calendar months. Correction; it changes only the exposed contract, where energy arbitrage in those months exists under both rules.
- A variant spreading hour probabilities over the hour's intervals by the start minutes of month peaks in the training years was added, after the peak-timing distribution was examined.
- A matched EIA-930 configuration (training from 12 December 2023, test years 2025–2026) was added for comparison with the ERCOT-forecast configuration.
- Status: the confirmatory H3 analysis (full EIA-930 configuration, common rate, even within-hour spread, fixed-price hedge) is unchanged; the learned-weight variant, the matched EIA-930 configuration and all exposed-contract results are exploratory.
