# Regenerate data, experiments, documents and release artifacts.
# Each target reads only the outputs of the targets before it.

PY ?= python
ROOT := .

.PHONY: data experiments experiments-ercot12cp experiments-txdc paper docs test check hashes check-hashes release

data:
	$(PY) -m cpflex.data.acquire R-01 R-03 R-04 R-06 R-15 DS-01 DS-02 DS-03 DS-04 DS-05 \
		DS-07 DS-08 DS-11 DS-12 DS-14 --root $(ROOT)
	$(PY) -m cpflex.data.build --root $(ROOT)
	$(PY) studies/txdc/acquire_tabs.py
	$(PY) studies/txdc/acquire_cyrusone.py
	$(PY) studies/txdc/acquire_psei.py
	$(PY) studies/txdc/acquire_icis_air.py
	$(PY) studies/txdc/acquire_tceq_fop.py 36500 41200
	$(PY) studies/txdc/acquire_reserves.py
	$(PY) studies/txdc/acquire_events.py
	$(PY) studies/txdc/acquire_damages.py
	$(PY) studies/txdc/acquire_aermod.py
	bash studies/txdc/build_aermod.sh
	$(PY) studies/txdc/acquire_met.py
	$(PY) studies/txdc/acquire_pjm.py

experiments: experiments-ercot12cp experiments-txdc

experiments-ercot12cp:
	$(PY) studies/ercot12cp/checks/component_a_reproduction.py --root $(ROOT)
	for e in e01_official_4cp_reproduction e02_event_catalog e03_stress_coincidence \
		e04_rate_ratios e05_llmbd_regimes e06_forecast_skill e07_attainability e08_archetypes \
		e09_interactions e10_deferral_rebound e11_break_even e12_demand_management_service \
		e13_aggregate_displacement e14_stress_alignment e15_robustness e16_design_comparison \
		e17_incidence e18_limits_controls; do \
		$(PY) studies/ercot12cp/experiments/$$e.py --root $(ROOT) || exit 1; done

experiments-txdc:
	$(PY) studies/txdc/build_census.py
	$(PY) studies/txdc/e22_backup_ratios.py
	$(PY) studies/txdc/e21_h9.py
	$(PY) studies/txdc/e24_flex_envelopes.py
	$(PY) studies/txdc/e25_event_catalog.py
	$(PY) studies/txdc/e27_site_damages.py
	$(PY) studies/txdc/e27_h12.py
	$(PY) studies/txdc/e26_e31_replay.py
	$(PY) studies/txdc/e28_aermod_validation.py
	$(PY) studies/txdc/e28_aermod.py
	$(PY) studies/txdc/e28_aermod_rings.py
	$(PY) studies/txdc/e23_implied_runtime.py
	$(PY) studies/txdc/e29_host_output.py
	$(PY) studies/txdc/e29_reconcile.py
	$(PY) studies/txdc/e29_decision.py
	$(PY) studies/txdc/e30_cost_shift.py
	$(PY) studies/txdc/e32_selfgen_value.py
	$(PY) studies/txdc/e33_substitutes.py
	$(PY) studies/txdc/e34_ablations.py
	$(PY) studies/txdc/e36_portability.py
	$(PY) studies/txdc/release_census.py

paper:
	$(PY) studies/ercot12cp/tables/make_all.py --root $(ROOT)
	$(PY) studies/ercot12cp/figures/make_all.py --root $(ROOT)
	$(PY) studies/txdc/tables/values.py
	$(PY) studies/txdc/tables/hypotheses.py
	$(PY) studies/txdc/tables/si_tables.py
	cd studies/txdc/figures && for f in figx*.py; do $(PY) $$f || exit 1; done
	cd paper/main && latexmk -pdf main.tex
	cd paper/si && latexmk -pdf si.tex
	cd paper/m3 && latexmk -pdf main.tex si.tex
	cd paper/m4 && latexmk -pdf main.tex
	cd paper/m5 && latexmk -pdf main.tex
	for d in technical_note technical_note_x; do (cd paper/$$d && latexmk -pdf technical_note.tex) || exit 1; done
	for d in policy_brief policy_brief_x; do (cd paper/$$d && latexmk -pdf policy_brief.tex) || exit 1; done
	for d in outreach outreach_x; do (cd paper/$$d && latexmk -pdf outreach_summary.tex) || exit 1; done
	cd paper/oped_x && latexmk -pdf oped.tex && pdftotext oped.pdf oped.txt

docs:
	$(PY) tools/docs_assets.py
	$(PY) -m mkdocs build --strict -f docs/site/mkdocs.yml

test:
	$(PY) -m pytest -q packages

check:
	$(PY) -m ruff check packages studies tools docs/site/examples
	$(PY) -m ruff format --check packages studies tools docs/site/examples
	$(PY) -m mypy packages/cpalloc/src
	$(PY) -m mypy packages/cpflex/src
	$(PY) -m mypy packages/dcatlas/src
	$(PY) -m mypy studies/txdc
	$(PY) tools/public_api.py

hashes:
	$(PY) tools/result_hashes.py --write

check-hashes:
	$(PY) tools/result_hashes.py

release:
	$(PY) tools/build_release.py --root $(ROOT) --out dist
