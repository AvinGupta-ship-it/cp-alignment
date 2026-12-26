"""Edge cases, error paths and helpers of the cpalloc public API."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpalloc import (
    DataCompletenessError,
    ReconciliationError,
    RuleSpecError,
    allocate,
    coincident_demand,
    coincident_demand_range,
    llmbd_expansion,
    llmbd_new_interconnection,
    load_cp,
    load_floor,
    ncp,
    peakset_from_starts,
    rules,
)
from cpalloc.allocate import tsp_rates
from cpalloc.determinants import coincident_demands
from cpalloc.tcrf import TCRFInputs, tcrf_class_charges
from cpalloc.timeclock import validate_index
from cpalloc.units import annual_to_monthly, peak_interval_value_usd_per_mwh, rate_kw_to_mw

CP4 = load_cp(rules.bundled("ercot_4cp.yaml"))
FLOOR = load_floor(rules.bundled("ercot_llmbd_2026.yaml"))


def _load(start: str, periods: int, values: np.ndarray | None = None) -> pd.Series:
    idx = pd.date_range(start, periods=periods, freq="15min", tz="UTC")
    vals = np.arange(periods, dtype=float) if values is None else values
    return pd.Series(vals, index=idx)


def test_tcrf_class_charges() -> None:
    inputs = TCRFInputs(
        ntsr_usd_per_kw_yr={"a": 40.0, "b": 35.0},
        dsp_billing_demand_kw=1000.0,
        class_allocator={"res": 0.6, "com": 0.4},
        class_adjustment_usd={"res": 100.0},
        class_billing_determinants={"res": 5e5, "com": 2e5},
    )
    out = tcrf_class_charges(inputs)
    assert out.loc["res", "revenue_usd"] == pytest.approx(75.0 * 1000 * 0.5 * 0.6 + 100.0)
    assert out.loc["com", "tcrf"] == pytest.approx(75.0 * 1000 * 0.5 * 0.4 / 2e5)
    bad = TCRFInputs({"a": 1.0}, 1.0, {"x": 0.5}, {}, {"x": 1.0})
    with pytest.raises(RuleSpecError):
        tcrf_class_charges(bad)
    missing = TCRFInputs({"a": 1.0}, 1.0, {"x": 1.0}, {}, {"y": 1.0})
    with pytest.raises(RuleSpecError):
        tcrf_class_charges(missing)


def test_allocation_paths() -> None:
    a = allocate({"x": 1.0, "y": 3.0}, 100.0)
    assert a.rate_usd_per_kw_yr == pytest.approx(25.0)
    published = allocate({"x": 1.0, "y": 3.0}, 100.0, rate_usd_per_kw_yr=24.9)
    assert published.residual_usd == pytest.approx(-0.4)
    with pytest.raises(RuleSpecError):
        allocate({"x": -1.0}, 1.0)
    with pytest.raises(RuleSpecError):
        allocate({"x": 0.0}, 1.0)
    with pytest.raises(RuleSpecError):
        allocate({"x": 1.0}, 1.0, rate_usd_per_kw_yr=float("inf"))
    with pytest.raises(ReconciliationError):
        allocate({"x": 1.0}, 1.0, tolerance_usd=-1.0)
    r = tsp_rates({"a": 10.0, "b": 20.0}, 5.0)
    assert r["b"] == 4.0
    with pytest.raises(RuleSpecError):
        tsp_rates({"a": 1.0}, 0.0)


def test_units() -> None:
    assert rate_kw_to_mw(1.5) == 1500.0
    assert annual_to_monthly(12.0) == 1.0
    assert peak_interval_value_usd_per_mwh(75.0, 4, 1) == pytest.approx(75_000 / (4 * 0.25))
    with pytest.raises(ValueError):
        peak_interval_value_usd_per_mwh(75.0, 0, 1)


def test_ncp_resolutions_and_errors() -> None:
    s = _load("2026-07-01 05:00", 8, np.array([1, 2, 9, 3, 4, 4, 4, 4], dtype=float))
    assert ncp(s, "15") == 9.0
    assert ncp(s, "30r") == pytest.approx(6.0)
    assert ncp(s, "30c") == pytest.approx(6.0)  # blocks 1.5, 6, 4, 4
    assert ncp(s, "60") == pytest.approx(4.0)  # blocks 3.75, 4
    with pytest.raises(DataCompletenessError):
        ncp(s, "15", start_utc=s.index[-1] + pd.Timedelta(hours=1))
    single = s.iloc[[0, 2]]
    with pytest.raises(DataCompletenessError):
        ncp(single, "30r")
    with pytest.raises(DataCompletenessError):
        ncp(s.iloc[:3], "60")
    assert ncp(s, "15", start_utc=s.index[3], stop_utc=s.index[6]) == 4.0


def test_peakset_helpers_and_coincident_demand() -> None:
    starts = [pd.Timestamp(f"2026-0{m}-15 21:00", tz="UTC") for m in (6, 7, 8, 9)]
    ps = peakset_from_starts(CP4, 2026, starts, [10.0, 20.0, 30.0, 40.0])
    assert ps.n_peaks == 4 and ps.mean_value == 25.0
    assert len(ps.interval_starts()) == 4
    frame = ps.to_frame()
    assert list(frame["month"]) == [6, 7, 8, 9] and not ps.windows[0].has_tie
    with pytest.raises(ValueError):
        peakset_from_starts(CP4, 2026, starts, [1.0])
    idx = pd.date_range("2026-06-01", "2026-10-01", freq="15min", tz="UTC", inclusive="left")
    load = pd.Series(5.0, index=idx)
    assert coincident_demand(load, ps) == 5.0
    assert coincident_demand_range(load, ps) == (5.0, 5.0)
    both = coincident_demands(pd.DataFrame({"a": load, "b": 2 * load}), ps)
    assert both["b"] == 10.0
    with pytest.raises(DataCompletenessError):
        coincident_demand(load.drop(starts[0]), ps)


def test_floors_errors_and_expansion() -> None:
    with pytest.raises(RuleSpecError):
        llmbd_new_interconnection(FLOOR, contracted_peak_demand=-1.0, ncp=1.0, cp12=1.0)
    r = llmbd_new_interconnection(FLOOR, contracted_peak_demand=100.0, ncp=90.0, cp12=50.0)
    assert r.value == 90.0 and r.binding == ("ncp",) and r.excess_over_cp12 == 40.0
    e = llmbd_expansion(
        FLOOR, cp12=10.0, contracted_peak_demand_basis=100.0, total_interconnection_capacity=50.0
    )
    assert e.value == pytest.approx(50.0)
    with pytest.raises(RuleSpecError):
        llmbd_expansion(
            FLOOR, cp12=-1.0, contracted_peak_demand_basis=1.0, total_interconnection_capacity=1.0
        )


def test_validate_index_errors() -> None:
    with pytest.raises(DataCompletenessError):
        validate_index(pd.Index([1, 2]))
    with pytest.raises(DataCompletenessError):
        validate_index(pd.date_range("2026-01-01", periods=2, freq="15min"))
    with pytest.raises(DataCompletenessError):
        validate_index(pd.DatetimeIndex(["2026-01-01 00:15", "2026-01-01 00:00"], tz="UTC"))
    with pytest.raises(DataCompletenessError):
        validate_index(pd.DatetimeIndex(["2026-01-01 00:05"], tz="UTC"))


def test_loader_kind_errors(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(RuleSpecError):
        load_cp(rules.bundled("ercot_llmbd_2026.yaml"))
    with pytest.raises(RuleSpecError):
        load_floor(rules.bundled("ercot_4cp.yaml"))
    p = tmp_path / "list.yaml"
    p.write_text("- 1\n- 2\n")
    with pytest.raises(RuleSpecError):
        rules.load(p)
