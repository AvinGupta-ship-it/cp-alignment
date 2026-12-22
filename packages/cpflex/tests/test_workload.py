from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.decide.policies import DELTA_H
from cpflex.decide.workload import solve_deferral


def _check_feasible(
    sol, defer_cap, rebound_cap, deadline, kappa, x_before=0.0, y_before=0.0, due=None
):
    x, y, z = sol.x, sol.y, sol.z
    assert (x >= -1e-9).all() and (y >= -1e-9).all() and (z >= -1e-9).all()
    assert (x <= defer_cap + 1e-9).all() and (y <= rebound_cap + 1e-9).all()
    big_x = x_before + np.cumsum(x)
    big_y = y_before + np.cumsum(y / kappa + z)
    assert (big_y <= big_x + 1e-7).all()
    for t in range(len(x)):
        need = big_x[t - deadline] if t >= deadline else (due[t] if due is not None else 0.0)
        assert big_y[t] >= need - 1e-7
    assert big_y[-1] == pytest.approx(big_x[-1], abs=1e-7)


def test_spike_is_deferred_to_cheapest_feasible_interval():
    n, d = 40, 8
    b = np.full(n, 20.0)
    b[10] = 5_000.0
    b[15] = 1.0
    sol = solve_deferral(
        b, np.full(n, 0.5), np.full(n, 0.5), d, 1.0, 1e6, 0.0, 0.0, 0.0, np.zeros(d)
    )
    assert sol.x[10] == pytest.approx(0.5)
    assert sol.y[15] == pytest.approx(0.5)
    assert sol.objective == pytest.approx(0.5 * (5_000.0 - 1.0) * DELTA_H, rel=1e-9)


def test_without_rebound_capacity_work_is_abandoned_when_worth_it():
    n, d = 20, 4
    b = np.zeros(n)
    b[5] = 3_000.0
    sol = solve_deferral(
        b, np.full(n, 0.95), np.zeros(n), d, 1.0, 1_000.0, 0.0, 0.0, 0.0, np.zeros(d)
    )
    assert sol.x[5] == pytest.approx(0.95) and sol.z.sum() == pytest.approx(0.95)
    sol = solve_deferral(
        b, np.full(n, 0.95), np.zeros(n), d, 1.0, 5_000.0, 0.0, 0.0, 0.0, np.zeros(d)
    )
    assert sol.x.sum() == pytest.approx(0.0, abs=1e-9)


def test_backlog_from_before_the_horizon_is_settled_by_its_deadline():
    n, d = 12, 4
    b = np.zeros(n)
    b[:3] = 100.0  # rebound early is costly, but the old backlog is due at t = 2
    due = np.array([0.0, 0.0, 0.3, 0.3])
    sol = solve_deferral(b, np.zeros(n), np.full(n, 0.5), d, 1.0, 1e6, 0.0, 0.3, 0.0, due)
    _check_feasible(sol, np.zeros(n), np.full(n, 0.5), d, 1.0, 0.3, 0.0, due)
    assert np.cumsum(sol.y)[2] == pytest.approx(0.3)


@settings(max_examples=60, deadline=None)
@given(
    st.integers(5, 60),
    st.integers(1, 12),
    st.floats(1.0, 1.2),
    st.floats(0.0, 50.0),
    st.integers(0, 10_000),
)
def test_random_horizons_are_feasible_and_settled(n, d, kappa, c_d, seed):
    rng = np.random.default_rng(seed)
    b = rng.gamma(0.5, 400.0, n)
    defer_cap = rng.uniform(0.0, 0.8, n)
    rebound_cap = rng.uniform(0.0, 0.4, n)
    sol = solve_deferral(b, defer_cap, rebound_cap, d, kappa, 2_000.0, c_d, 0.0, 0.0, np.zeros(d))
    _check_feasible(sol, defer_cap, rebound_cap, d, kappa)
    assert sol.objective >= -1e-7  # doing nothing is feasible


def test_deferral_ledger_reduces_to_interruptible_ledger_without_rebound():
    from cpflex.decide import evaluate
    from cpflex.decide.workload import deferral_ledger

    rng = np.random.default_rng(3)
    n = 2976
    peak = np.zeros(n, dtype=bool)
    peak[700:702] = True
    x = (rng.uniform(size=n) < 0.05) * 0.9
    price = rng.normal(40, 30, n)
    a = evaluate(x, peak, 75_527.27, 12, 2, 300.0, price)
    b = deferral_ledger(x, np.zeros(n), x, peak, 75_527.27, 12, 2, 300.0, 0.0, price)
    assert b.net == pytest.approx(a.net, rel=1e-12)
    assert b.transmission_savings == pytest.approx(a.transmission_savings, rel=1e-12)


def test_rebound_in_the_peak_window_raises_the_determinant():
    from cpflex.decide.workload import deferral_ledger

    n = 100
    peak = np.zeros(n, dtype=bool)
    peak[50:52] = True
    y = np.zeros(n)
    y[50:52] = 0.2
    x = np.zeros(n)
    x[10:12] = 0.2
    led = deferral_ledger(x, y, np.zeros(n), peak, 75_527.27, 12, 2, 300.0, 5.0)
    assert led.determinant_reduction_mw == pytest.approx(-0.2)
    assert led.net == pytest.approx(-75_527.27 / 12 * 0.2 - 5.0 * 0.4 * DELTA_H)
