from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.decide import (
    evaluate,
    incentive_density,
    interval_peak_probability,
    month_intervals,
    myopic,
    perfect_foresight,
    solve_month_lp,
    solve_month_milp,
)
from cpflex.decide.policies import DELTA_H

R = 75_527.27


def _hour_prob(days: list[str], cells: dict[tuple[str, int], float]) -> pd.DataFrame:
    q = pd.DataFrame(0.0, index=pd.DatetimeIndex(days), columns=range(24))
    for (d, h), v in cells.items():
        q.loc[pd.Timestamp(d), h] = v
    return q


def test_month_intervals_cover_local_month_including_dst():
    assert len(month_intervals(2024, 7)) == 31 * 96
    assert len(month_intervals(2024, 3)) == 31 * 96 - 4  # spring forward
    assert len(month_intervals(2024, 11)) == 30 * 96 + 4  # fall back


def test_interval_probability_spreads_start_over_hour_and_window():
    starts = month_intervals(2024, 7)
    q = _hour_prob(["2024-07-15"], {("2024-07-15", 16): 1.0})
    p = interval_peak_probability(starts, q, k=2)
    local = starts.tz_convert("America/Chicago")
    sel = (local.day == 15) & (local.hour.isin([16, 17]))
    assert np.allclose(p[sel][:5], [0.25, 0.5, 0.5, 0.5, 0.25])
    assert p.sum() == pytest.approx(2.0)
    p1 = interval_peak_probability(starts, q, k=1)
    assert p1.sum() == pytest.approx(1.0)


def test_slot_weights_shape_the_spread_within_the_hour():
    starts = month_intervals(2024, 7)
    q = _hour_prob(["2024-07-15"], {("2024-07-15", 16): 0.8})
    minute = starts.tz_convert("America/Chicago").minute
    p = interval_peak_probability(starts, q, k=1, slot_weight=(minute == 45).astype(float))
    assert p.sum() == pytest.approx(0.8) and np.count_nonzero(p) == 1
    w = np.where(minute == 30, 3.0, 1.0)
    p = interval_peak_probability(starts, q, k=1, slot_weight=w)
    assert sorted(p[p > 0]) == pytest.approx([0.8 / 6] * 3 + [0.8 / 2])
    with pytest.raises(ValueError):
        interval_peak_probability(starts, q, k=1, slot_weight=-w)


def test_repeated_autumn_hour_has_eight_slots():
    starts = month_intervals(2024, 11)
    q = _hour_prob(["2024-11-03"], {("2024-11-03", 1): 1.0})
    p = interval_peak_probability(starts, q, k=1)
    assert np.isclose(p.max(), 1 / 8) and (p > 0).sum() == 8


@settings(max_examples=50, deadline=None)
@given(st.integers(1, 12), st.sampled_from([1, 2]), st.floats(0.0, 1.0))
def test_expected_incentive_mass_is_rate_over_n_times_probability(n_peaks, k, mass):
    starts = month_intervals(2025, 8)
    q = _hour_prob(
        ["2025-08-10", "2025-08-11"], {("2025-08-10", 15): mass / 2, ("2025-08-11", 17): mass / 2}
    )
    dens = incentive_density(interval_peak_probability(starts, q, k), R, n_peaks, k)
    assert (dens * DELTA_H).sum() == pytest.approx(R / n_peaks * mass, rel=1e-12)


@settings(max_examples=100, deadline=None)
@given(st.lists(st.floats(-20_000, 20_000), min_size=1, max_size=200), st.floats(0.1, 1.0))
def test_unconstrained_lp_reproduces_p6_rule(coef, depth):
    c = np.array(coef)
    x, rec = solve_month_lp(c, depth)
    x_p6 = myopic(c, 0.0, depth=depth)
    assert rec.status == "Optimal"
    assert (x * c).sum() == pytest.approx((x_p6 * c).sum(), rel=1e-6, abs=1e-6)
    decisive = np.abs(c) > 1e-4  # smaller objective coefficients sit inside the dual tolerance
    assert np.allclose(x[decisive], x_p6[decisive], atol=1e-7)


def test_energy_budget_lp_is_fractional_knapsack():
    rng = np.random.default_rng(1)
    c = rng.normal(0, 1000, 96)
    budget = 3.3  # MWh at depth 1 MW: 13.2 intervals
    x, _ = solve_month_lp(c, 1.0, energy_budget=budget)
    order = np.argsort(-c)
    greedy, left = np.zeros_like(c), budget / DELTA_H
    for t in order:
        if c[t] <= 0 or left <= 0:
            break
        greedy[t] = min(1.0, left)
        left -= greedy[t]
    assert (x * c).sum() == pytest.approx((greedy * c).sum(), rel=1e-7)


def test_ramp_constraint_is_respected():
    c = np.zeros(20)
    c[10] = 5_000.0
    x, _ = solve_month_lp(c, 1.0, ramp=0.25)
    assert np.all(np.abs(np.diff(x)) <= 0.25 + 1e-9)
    assert x[10] == pytest.approx(1.0)


def _milp_brute(c, depth, max_intervals, min_run):
    best = 0.0
    n = len(c)
    for z in itertools.product([0, 1], repeat=n):
        if max_intervals is not None and sum(z) > max_intervals:
            continue
        ok = True
        for t in range(n):
            start = z[t] == 1 and (t == 0 or z[t - 1] == 0)
            if start and any(z[tau] == 0 for tau in range(t + 1, min(t + min_run, n))):
                ok = False
                break
        if ok:
            best = max(best, float(np.dot(z, c)) * depth * DELTA_H)
    return best


@pytest.mark.parametrize("seed", range(12))
def test_milp_matches_exhaustive_enumeration(seed):
    rng = np.random.default_rng(seed)
    n = int(rng.integers(6, 13))
    c = rng.normal(0, 1000, n)
    max_iv = int(rng.integers(1, n + 1))
    min_run = int(rng.integers(1, 5))
    x, rec = solve_month_milp(c, 0.95, max_intervals=max_iv, min_run=min_run)
    assert rec.objective == pytest.approx(_milp_brute(c, 0.95, max_iv, min_run), abs=1e-6)
    assert (x * c).sum() * DELTA_H == pytest.approx(rec.objective, abs=1e-6)


def test_limiting_cases():
    starts = month_intervals(2025, 7)
    q = _hour_prob(["2025-07-20"], {("2025-07-20", 16): 0.6, ("2025-07-20", 17): 0.4})
    dens = incentive_density(interval_peak_probability(starts, q, 2), R, 12, 2)
    assert myopic(dens, 1e12).sum() == 0  # v -> infinity
    assert myopic(dens, 0.0, depth=0.0).sum() == 0  # no flexibility
    price = np.full(len(starts), 30.0)
    assert (myopic(dens, 0.0, price) > 0).all()  # v -> 0 with full exposure
    peak = np.zeros(len(starts), dtype=bool)
    peak[1000:1002] = True
    pf = perfect_foresight(peak, R, 12, 2, 1_000.0)
    assert np.array_equal(pf > 0, peak)
    known = myopic(incentive_density(peak.astype(float), R, 12, 2), 1_000.0)
    assert np.array_equal(known, pf)  # known peaks give the perfect-foresight policy


def test_ledger_counts_each_flow_once_and_pf_value():
    n = 2976
    peak = np.zeros(n, dtype=bool)
    peak[500:502] = True
    price = np.linspace(10, 50, n)
    x = perfect_foresight(peak, R, 12, 2, 1_000.0, depth=0.95)
    led = evaluate(x, peak, R, 12, 2, 1_000.0, price)
    assert led.net == pytest.approx(
        led.transmission_savings + led.energy_savings - led.compute_cost, abs=0
    )
    assert led.transmission_savings == pytest.approx(0.95 * R / 12)
    assert led.compute_cost == pytest.approx(0.95 * 1_000.0 * 2 * DELTA_H)
    assert led.energy_savings == pytest.approx(0.95 * price[500:502].sum() * DELTA_H)
    with pytest.raises(ValueError):
        evaluate(x, np.ones(n, dtype=bool), R, 12, 2, 1_000.0)
