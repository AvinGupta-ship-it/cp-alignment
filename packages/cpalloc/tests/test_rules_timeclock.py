from __future__ import annotations

from datetime import date

import pandas as pd
import pytest

from cpalloc import rules
from cpalloc.errors import DataCompletenessError, RuleSpecError
from cpalloc.timeclock import (
    intervals_in_local_day,
    local_ending_to_utc_start,
    utc_start_to_local_ending,
    validate_index,
)


def test_adopted_rules_load(rule_12cp, rule_4cp, rule_llmbd):
    assert rule_12cp.interval.intervals_per_window == 2
    assert rule_12cp.interval.step_intervals == 1
    assert rule_12cp.n_peaks == 12
    assert rule_4cp.interval.intervals_per_window == 1
    assert rule_4cp.n_peaks == 4
    assert rule_llmbd.term("contracted_peak_demand").coefficient == pytest.approx(0.85)
    assert rule_llmbd.term("ncp").coefficient == 1.0
    assert rule_llmbd.term("cp12").coefficient == 1.0
    assert rule_llmbd.floors.expansion.cpd_coefficient == pytest.approx(0.85)


def test_every_citation_or_interpretation_present(rule_12cp, rule_4cp):
    for rule in (rule_12cp, rule_4cp):
        for field in (rule.peak_selection.tie_rule, rule.peak_selection.measurement_basis):
            assert field.citation or field.interpretation
        assert rule.interval.citation
        assert rule.rate.citation


def test_unknown_key_rejected(rule_12cp):
    doc = rule_12cp.model_dump()
    doc["peak_selection"]["tie_rul"] = "earliest"
    with pytest.raises(RuleSpecError):
        rules.parse(doc)


@pytest.mark.parametrize(
    ("path", "value"),
    [(("interval", "length_min"), 20), (("peak_selection", "months"), [13])],
)
def test_invalid_values_rejected(rule_12cp, path, value):
    doc = rule_12cp.model_dump()
    doc[path[0]][path[1]] = value
    with pytest.raises(RuleSpecError):
        rules.parse(doc)


@pytest.mark.parametrize(
    ("day", "n"), [(date(2024, 3, 10), 92), (date(2024, 11, 3), 100), (date(2024, 7, 1), 96)]
)
def test_dst_interval_counts(day, n):
    assert intervals_in_local_day(day, "America/Chicago") == n


def test_interval_ending_conversion():
    ts = local_ending_to_utc_start(date(2024, 6, 30), "17:45", "America/Chicago")
    assert ts == pd.Timestamp("2024-06-30 22:30", tz="UTC")
    assert utc_start_to_local_ending(ts, "America/Chicago") == "2024-06-30 17:45"
    midnight = local_ending_to_utc_start(date(2024, 1, 1), "24:00", "America/Chicago")
    assert midnight == pd.Timestamp("2024-01-02 05:45", tz="UTC")


def test_repeated_hour_requires_resolution():
    with pytest.raises(DataCompletenessError):
        local_ending_to_utc_start(date(2024, 11, 3), "01:15", "America/Chicago")
    first = local_ending_to_utc_start(
        date(2024, 11, 3), "01:15", "America/Chicago", dst_repeated_hour_is_second=False
    )
    second = local_ending_to_utc_start(
        date(2024, 11, 3), "01:15", "America/Chicago", dst_repeated_hour_is_second=True
    )
    assert second - first == pd.Timedelta(hours=1)


def test_validate_index_rejects_naive_and_offgrid():
    with pytest.raises(DataCompletenessError):
        validate_index(pd.date_range("2024-01-01", periods=4, freq="15min"))
    with pytest.raises(DataCompletenessError):
        validate_index(pd.date_range("2024-01-01 00:05", periods=4, freq="15min", tz="UTC"))


def test_bundled_specs_match_repository() -> None:
    """The package's bundled rule specifications are byte-identical to specs/rules."""
    from conftest import SPECS

    if SPECS is None or SPECS == rules.BUNDLED_DIR:
        pytest.skip("repository rule specifications not available")
    repo = {p.name: p.read_bytes() for p in SPECS.glob("*.yaml")}
    pkg = {p.name: p.read_bytes() for p in rules.BUNDLED_DIR.glob("*.yaml")}
    assert repo == pkg
    assert rules.bundled("ercot_12cp_2026") == rules.BUNDLED_DIR / "ercot_12cp_2026.yaml"
