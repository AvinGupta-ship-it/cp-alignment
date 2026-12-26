# cp-alignment

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25623599.svg)](https://doi.org/10.5281/zenodo.25623599)

Coincident-peak transmission cost allocation and large-load flexibility in ERCOT after the
change from four to twelve coincident peaks (PUCT Project No. 58000).

The repository contains two Python packages and one study workflow:

- `packages/cpalloc`: clause-traceable peak selection, billing determinants, large load
  minimum billing demand, revenue allocation, retail pass-through and incentive density.
- `packages/cpflex`: data acquisition and parsing, peak reconstruction, forecasting,
  facility decisions, aggregation and incidence.
- `studies/ercot12cp`: experiment drivers, validation checks, figures and tables.

The research design is in `RESEARCH_MANUAL.md`; rule texts and interpretations are indexed
in `docs/specs/REGULATORY_REGISTER.md`, and data sources in `docs/specs/DATA_CONTRACTS.md`.
Rule specifications are under `specs/rules/`.

`EXTENSION_MANUAL.md` specifies the program's extension to facility-side flexibility, emergency
curtailment and air-quality effects of colocation data centers in Texas. Its instrument register
is `docs/specs/LARGE_LOAD_REGISTER.md` and its public-record register is
`docs/specs/PUBLIC_RECORD_REGISTER.md`.

## Setup

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e packages/cpalloc -e packages/cpflex -e packages/dcatlas
pip install pytest hypothesis ruff mypy
pip install matplotlib pyshp tabulate   # figures, census bundle
pip install mkdocs mkdocs-material "mkdocstrings[python]"   # documentation site
```

## Data

All inputs are public. Files are downloaded to `data/raw/<source>/` and recorded with
SHA-256 digests in `data/raw/MANIFEST.jsonl`:

```bash
python -m cpflex.data.acquire R-01 R-03 R-04 R-06 R-15 DS-01 DS-02 DS-03 DS-04 DS-05 \
    DS-07 DS-08 DS-11 DS-12 DS-14 --root .
```

ERCOT's seven-day load forecast archive (DS-13) is served by the ERCOT Public API, which needs
a registered account. It is downloaded by the manually triggered workflow
`.github/workflows/ercot-forecast-archive.yml`, which reads the credentials from the repository
secrets `ERCOT_API_USERNAME`, `ERCOT_API_PASSWORD` and `ERCOT_API_KEY` and publishes the files as a
workflow artifact. The artifact's contents go in `data/raw/ercot/seven_day_load_forecast_np3_565/`
after their digests are checked against the artifact's `manifest.jsonl`; the `seven_day_forecast`
build target reads them.

Harmonized tables (UTC interval starts, average MW) are then built under `data/interim/`:

```bash
python -m cpflex.data.build --root .
```

## Checks

```bash
pytest packages/cpalloc/tests                       # 200 examples per property
HYPOTHESIS_PROFILE=full pytest packages/cpalloc/tests   # 10,000 examples per property
pytest packages/cpflex/tests
python studies/ercot12cp/checks/component_a_reproduction.py --root .
python studies/ercot12cp/experiments/e01_official_4cp_reproduction.py --root .
python studies/ercot12cp/experiments/e02_event_catalog.py --root .
python studies/ercot12cp/experiments/e03_stress_coincidence.py --root .
python studies/ercot12cp/experiments/e04_rate_ratios.py --root .
python studies/ercot12cp/experiments/e05_llmbd_regimes.py --root .
python studies/ercot12cp/experiments/e06_forecast_skill.py --root .
python studies/ercot12cp/experiments/e07_attainability.py --root .
python studies/ercot12cp/experiments/e08_archetypes.py --root .
python studies/ercot12cp/experiments/e09_interactions.py --root .
python studies/ercot12cp/experiments/e10_deferral_rebound.py --root .
python studies/ercot12cp/experiments/e11_break_even.py --root .
python studies/ercot12cp/experiments/e12_demand_management_service.py --root .
python studies/ercot12cp/experiments/e13_aggregate_displacement.py --root .
python studies/ercot12cp/experiments/e14_stress_alignment.py --root .
python studies/ercot12cp/experiments/e15_robustness.py --root .
python studies/ercot12cp/experiments/e16_design_comparison.py --root .
python studies/ercot12cp/experiments/e17_incidence.py --root .
python studies/ercot12cp/experiments/e18_limits_controls.py --root .
```

## Figures

```bash
python studies/ercot12cp/figures/make_all.py --root .
```

Each figure script reads result files only and writes vector PDF and SVG to `paper/figures/`.

Validation outputs are written to `results/validation/`; each experiment writes its tables and a `summary.json` run record (configuration, code version, input and output digests) to `results/<experiment>/`.

## Manuscripts

```bash
python studies/ercot12cp/tables/make_all.py --root .   # values, Tables 1-3, Tables S1-S19
cd paper/main && latexmk -pdf main.tex                 # article
cd paper/si && latexmk -pdf si.tex                     # Supplementary Information
cd paper/technical_note && latexmk -pdf technical_note.tex
cd paper/policy_brief && latexmk -pdf policy_brief.tex
cd paper/outreach && latexmk -pdf outreach_summary.tex
```

Every number in the documents is a `\V{key}` macro defined in `paper/generated/values.tex`, which
is written from result files; `paper/generated/value_sources.csv` lists the source file and field
of each value, and an undefined key stops the build. `paper/CITATION_CHECK.md` records how each
reference was confirmed.

## Documentation

The documentation site is published at <https://avingupta-ship-it.github.io/cp-alignment/> and built from `docs/site` (`make docs`, or
`mkdocs build -f docs/site/mkdocs.yml`): installation, guides with executed examples, methods and
validation, the census atlas, the API reference and the API stability policy.

`make data`, `make experiments` and `make paper` regenerate the inputs, results and documents in
order; `make check-hashes` compares rerun results with `results/RESULT_HASHES.txt`.

## Extension pipeline

The extension studies live in `studies/txdc/`. With the packages installed, they run in this
order; acquisition scripts write to the raw store and its manifest, and every later script reads
only the raw store, interim files and earlier results.

```bash
python studies/txdc/acquire_tabs.py            # building registrations (census source)
python studies/txdc/acquire_cyrusone.py        # known population
python studies/txdc/acquire_psei.py            # emissions inventory
python studies/txdc/acquire_icis_air.py        # ICIS-Air
python studies/txdc/acquire_tceq_fop.py 36500 41200   # Title V statements of basis
python studies/txdc/build_census.py            # census version 0
python studies/txdc/e22_backup_ratios.py       # Title V permits, linkage, H10
python studies/txdc/e21_h9.py                  # census version 1, recall, coverage, H9
python studies/txdc/e24_flex_envelopes.py      # campus twins, H11
python studies/txdc/acquire_reserves.py && python studies/txdc/acquire_events.py
python studies/txdc/e25_event_catalog.py       # event catalog
python studies/txdc/acquire_damages.py
python studies/txdc/e27_site_damages.py && python studies/txdc/e27_h12.py   # H12
python studies/txdc/e26_e31_replay.py          # replay and deployment rules, H15
python studies/txdc/acquire_aermod.py && bash studies/txdc/build_aermod.sh
python studies/txdc/acquire_met.py
python studies/txdc/e28_aermod_validation.py   # AERMOD and BPIP-PRIME against EPA test cases
python studies/txdc/e28_aermod.py && python studies/txdc/e28_aermod_rings.py   # H13
python studies/txdc/e23_implied_runtime.py     # reported emissions, implied output
python studies/txdc/e29_host_output.py && python studies/txdc/e29_reconcile.py # H14
python studies/txdc/e30_cost_shift.py && python studies/txdc/e32_selfgen_value.py   # H16
python studies/txdc/e33_substitutes.py         # storage substitutes
python studies/txdc/e34_ablations.py           # robustness of H12 and H15
python studies/txdc/acquire_pjm.py && python studies/txdc/e36_portability.py   # PJM 5CP
python studies/txdc/release_census.py --bundle dist/texas-dc-inventory
python studies/txdc/tables/values.py && python studies/txdc/tables/hypotheses.py
python studies/txdc/tables/si_tables.py
for f in studies/txdc/figures/figx*.py; do python "$f"; done
cd paper/m3 && latexmk -pdf main.tex si.tex    # also paper/m4, paper/m5 and the notes
```

AERMOD, AERMET and BPIP-PRIME are compiled from EPA's Fortran sources with gfortran.

## Release

```bash
pip install build
python tools/build_release.py --root . --out dist
```

builds the sdists and wheels of the three packages and the census bundle
(`dist/texas-dc-inventory.zip`) and writes `dist/SHA256SUMS` (artifacts and compiled documents)
and `dist/environment.txt`. Citation metadata are in `CITATION.cff` and
`.zenodo.json`.

## Citation

The software and study workflow are archived on Zenodo. To cite all versions, use
doi:[10.5281/zenodo.25623599](https://doi.org/10.5281/zenodo.25623599), which resolves to the
latest version. Version 1.0.0 is
doi:[10.5281/zenodo.25650294](https://doi.org/10.5281/zenodo.25650294) and version 0.1.0 is
doi:[10.5281/zenodo.25623600](https://doi.org/10.5281/zenodo.25623600). `CITATION.cff` holds the
same metadata in machine-readable form.

## License

Code: BSD-3-Clause (`LICENSE`). Documentation, manuscripts, figures and derived result tables:
CC BY 4.0 (`LICENSE-docs`). Third-party software and data: `THIRD_PARTY_NOTICES.md`.
