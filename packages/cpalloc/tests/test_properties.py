"""Property tests for propositions and identities (framework §11, manual Component A)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from conftest import one_month_rule, random_series, utc_grid
from hypothesis import given
from hypothesis import strategies as st

from cpalloc import (
    allocate,
    coincident_demand,
    cp_charge,
    dsp_billing_demand,
    expected_density,
    llmbd_expansion,
    llmbd_ncp_density,
    llmbd_new_interconnection,
    ncp,
    perfect_foresight_density,
    select_peaks,
)
from cpalloc.errors import RuleSpecError
from cpalloc.units import INTERVAL_H

IDX = utc_grid("2024-07-01", "2024-08-01 00:15")
RULE30 = one_month_rule(month=7, length_min=30)
seeds = st.integers(min_value=0, max_value=2**32 - 1)


@given(seeds, seeds)
def test_p2_cp12_never_exceeds_ncp(sys_seed, load_seed):
    """P2: a rolling 30-minute coincident demand cannot exceed the 15-min or rolling-30 NCP."""
    system = random_series(IDX, sys_seed)
    load = random_series(IDX, load_seed)
    peaks = select_peaks(system, RULE30, 2024)
    d = coincident_demand(load, peaks)
    assert d <= ncp(load, "30r") + 1e-9
    assert ncp(load, "30r") <= ncp(load, "15") + 1e-9


def test_p2_counterexample_at_coarse_clock_resolution():
    """At clock-aligned 60-minute NCP metering, 12CP demand can exceed NCP (I-03 matters)."""
    load = pd.Series(0.0, index=IDX)
    t = pd.Timestamp("2024-07-10 17:45").tz_localize("America/Chicago").tz_convert("UTC")
    load[t] = load[t + pd.Timedelta(minutes=15)] = 100.0
    system = load.copy()
    peaks = select_peaks(system, RULE30, 2024)
    assert coincident_demand(load, peaks) == pytest.approx(100.0)
    # 17:45-18:15 splits across two clock hours (25 MW each) and two half-hours (50 MW each).
    assert ncp(load, "60") == pytest.approx(25.0)
    assert ncp(load, "30c") == pytest.approx(50.0)


@given(seeds, st.floats(min_value=0.0, max_value=500.0))
def test_new_interconnection_floor_dominance(seed, cpd):
    rng = np.random.default_rng(seed)
    ncp_v, cp12 = sorted(rng.uniform(0, 400, size=2), reverse=True)
    from conftest import SPECS

    from cpalloc import rules

    if SPECS is None:
        pytest.skip("repository rule specifications not available")
    rule = rules.load_floor(SPECS / "ercot_llmbd_2026.yaml")
    res = llmbd_new_interconnection(rule, contracted_peak_demand=cpd, ncp=ncp_v, cp12=cp12)
    assert all(res.value >= v for v in res.terms.values())
    assert res.binding and all(math.isclose(res.terms[b], res.value) for b in res.binding)
    exp = llmbd_expansion(
        rule, cp12=cp12, contracted_peak_demand_basis=cpd, total_interconnection_capacity=ncp_v
    )
    assert exp.value >= cp12
    assert exp.value <= max(cp12, ncp_v) + 1e-9


@given(
    st.lists(
        st.floats(min_value=0.0, max_value=1e7, allow_subnormal=False), min_size=1, max_size=60
    ),
    st.floats(min_value=1e6, max_value=1e10),
    seeds,
)
def test_conservation_and_relabeling(demands, tcos, seed):
    if sum(demands) < 1.0:
        demands = [*demands, 1.0]
    names = [f"c{i}" for i in range(len(demands))]
    a = allocate(dict(zip(names, demands, strict=True)), tcos)
    assert abs(a.residual_usd) <= 1.0
    perm = np.random.default_rng(seed).permutation(len(names))
    b = allocate({names[i]: demands[i] for i in perm}, tcos)
    pd.testing.assert_series_equal(a.charges_usd.sort_index(), b.charges_usd.sort_index())


def test_single_customer_pays_tcos():
    a = allocate({"only": 1234.5}, 5.0e9)
    assert a.charges_usd["only"] == pytest.approx(5.0e9)


@given(seeds, st.floats(min_value=0.0, max_value=50.0))
def test_monotonic_at_selected_intervals(seed, bump):
    system = random_series(IDX, seed)
    load = random_series(IDX, seed + 1)
    peaks = select_peaks(system, RULE30, 2024)
    raised = load.copy()
    raised[peaks.windows[0].start_utc] += bump
    assert coincident_demand(raised, peaks) >= coincident_demand(load, peaks) - 1e-12


@given(seeds)
def test_density_matches_finite_difference_and_integrates_to_rate(seed):
    system = random_series(IDX, seed)
    load = random_series(IDX, seed + 7)
    peaks = select_peaks(system, RULE30, 2024)
    rate = 66.76
    pi = perfect_foresight_density(IDX, peaks, rate)
    # P3: incentive mass equals the rate in USD/MW-yr.
    assert math.isclose(math.fsum(pi.to_numpy()) * INTERVAL_H, rate * 1000.0, rel_tol=1e-12)
    eps = 1e-3
    base = cp_charge(load, peaks, rate)
    rng = np.random.default_rng(seed)
    probe = list(peaks.interval_starts()) + list(IDX[rng.integers(0, len(IDX), 3)])
    for t in probe:
        bumped = load.copy()
        bumped[t] += eps
        fd = (cp_charge(bumped, peaks, rate) - base) / (eps * INTERVAL_H)
        assert fd == pytest.approx(pi[t], rel=1e-6, abs=1e-6)


@given(seeds)
def test_expected_density_mass(seed):
    rng = np.random.default_rng(seed)
    p = pd.Series(rng.dirichlet(np.ones(len(IDX))) * 2.0, index=IDX).clip(upper=1.0)
    p = p / p.sum() * 2.0  # two peak intervals in expectation (one 30-minute window)
    if (p > 1).any():
        return
    pi = expected_density(p, 50.0, n_peaks=1, intervals_per_peak=2)
    assert math.isclose(math.fsum(pi.to_numpy()) * INTERVAL_H, 50.0 * 1000.0, rel_tol=1e-9)


@given(seeds, st.sampled_from(["15", "30r"]))
def test_llmbd_ncp_density_matches_finite_difference(seed, resolution):
    load = random_series(IDX, seed)
    rate = 70.0
    peak = ncp(load, resolution)
    floor_other = 0.5 * peak
    pi = llmbd_ncp_density(load, rate, floor_without_ncp_mw=floor_other, resolution=resolution)
    t = pi.idxmax()
    eps = 1e-4

    def charge(x: pd.Series) -> float:
        return rate * 1000.0 * max(floor_other, ncp(x, resolution))

    bumped = load.copy()
    bumped[t] += eps
    fd = (charge(bumped) - charge(load)) / (eps * INTERVAL_H)
    assert fd == pytest.approx(pi[t], rel=1e-6)
    none = llmbd_ncp_density(load, rate, floor_without_ncp_mw=peak * 1.01, resolution=resolution)
    assert (none == 0).all()


def test_dsp_billing_demand_adds_floor_excess():
    assert dsp_billing_demand(1000.0, [(300.0, 100.0), (50.0, 50.0)]) == pytest.approx(1200.0)
    with pytest.raises(RuleSpecError):
        dsp_billing_demand(1000.0, [(90.0, 100.0)])


@given(seeds, st.sampled_from([("30c", 2), ("60", 4)]))
def test_coarse_metering_bound(seed, res_k):
    """12CP demand exceeds clock-aligned NCP by at most (1 - 1/k) times the local ramp."""
    resolution, k = res_k
    system = random_series(IDX, seed)
    load = random_series(IDX, seed + 3)
    peaks = select_peaks(system, RULE30, 2024)
    excess = coincident_demand(load, peaks) - ncp(load, resolution)
    # Bound for the maximizing rolling window, which dominates every selected window.
    pair = ((load + load.shift(-1)) / 2.0).iloc[:-1]
    t0 = pair.idxmax()
    a_val, b_val = load[t0], load[t0 + pd.Timedelta(minutes=15)]
    block = pd.Timedelta(minutes=15 * k)
    lo = t0.floor(block)
    hi = (t0 + pd.Timedelta(minutes=15)).floor(block) + block
    others = load[(load.index >= lo) & (load.index < hi)].drop([t0, t0 + pd.Timedelta(minutes=15)])
    # A window that is itself a 30-minute block touches no other interval and cannot exceed it.
    ramp = max(a_val, b_val) - others.min() if len(others) else 0.0
    assert excess <= (1 - 1 / k) * ramp + 1e-9
