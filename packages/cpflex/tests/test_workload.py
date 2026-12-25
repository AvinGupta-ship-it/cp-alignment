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


def _check_pauses(sol, flex_cap, min_pause_h, restart_work, deadline, paused_before=False):
    n = len(sol.x)
    hours = sol.x.reshape(-1, 4)
    caps = np.asarray(flex_cap).reshape(-1, 4)
    paused = np.array([np.allclose(h, c) and c.max() > 0 for h, c in zip(hours, caps, strict=True)])
    assert all(np.allclose(h, 0) or np.allclose(h, c) for h, c in zip(hours, caps, strict=True))
    starts = [
        i
        for i in range(len(paused))
        if paused[i] and (i > 0 and not paused[i - 1] or i == 0 and not paused_before)
    ]
    for i in starts:
        assert paused[i : min(i + min_pause_h, len(paused))].all()
    work = np.cumsum(sol.x) + restart_work * np.cumsum(
        np.isin(np.arange(n), [4 * i for i in starts])
    )
    served = np.cumsum(sol.y + sol.z)
    # HiGHS primal feasibility tolerance is 1e-7 per row; cumulative sums can exceed it slightly
    assert (served <= work + 1e-6).all()
    assert served[-1] == pytest.approx(work[-1], abs=1e-6)
    for t in range(deadline, n):
        assert served[t] >= work[t - deadline] - 1e-7
    return starts


def test_pause_model_matches_lp_when_the_spike_fills_whole_hours():
    from cpflex.decide.workload import solve_deferral_pauses

    n, d = 48, 24
    b = np.zeros(n)
    b[8:12] = 4_000.0
    cap = np.full(n, 0.6)
    lp = solve_deferral(b, cap, np.full(n, 0.4), d, 1.0, 1e6, 10.0, 0.0, 0.0, np.zeros(d))
    mip, _ = solve_deferral_pauses(
        b, cap, np.full(n, 0.4), d, 1e6, 10.0, 0.0, 0.0, np.zeros(d), 0.0, 1, False
    )
    assert mip.objective == pytest.approx(lp.objective, rel=1e-9)
    _check_pauses(mip, cap, 1, 0.0, d)


def test_minimum_pause_and_restart_work_are_enforced():
    from cpflex.decide.workload import solve_deferral_pauses

    n, d = 64, 32
    b = np.zeros(n)
    b[8:12] = 4_000.0  # one valuable hour
    cap = np.full(n, 0.6)
    mip, _ = solve_deferral_pauses(
        b, cap, np.full(n, 0.4), d, 1e6, 10.0, 0.0, 0.0, np.zeros(d), 0.3, 3, False
    )
    starts = _check_pauses(mip, cap, 3, 0.3, d)
    assert len(starts) == 1 and starts[0] <= 2 <= starts[0] + 2  # one 3-hour pause over hour 2
    expected = 4 * 0.6 * DELTA_H * 4_000.0 - 12 * 0.6 * DELTA_H * 10.0
    assert mip.objective == pytest.approx(expected, rel=1e-9)


@settings(max_examples=25, deadline=None)
@given(st.integers(3, 10), st.integers(1, 3), st.floats(0.0, 0.5), st.integers(0, 10_000))
def test_random_pause_horizons_are_feasible(n_hours, min_pause, restart, seed):
    from cpflex.decide.workload import solve_deferral_pauses

    rng = np.random.default_rng(seed)
    n = 4 * n_hours
    d = 8
    b = rng.gamma(0.4, 600.0, n)
    cap = rng.uniform(0.0, 0.7, n)
    reb = rng.uniform(0.0, 0.4, n)
    sol, _ = solve_deferral_pauses(
        b, cap, reb, d, 500.0, 5.0, 0.0, 0.0, np.zeros(d), restart, min_pause, False
    )
    _check_pauses(sol, cap, min_pause, restart, d)
    assert sol.objective >= -1e-7


def test_pause_model_cannot_fake_restarts_to_absorb_negative_prices():
    from cpflex.decide.workload import solve_deferral_pauses

    n, d = 32, 16
    b = np.full(n, -50.0)  # negative prices: restart work would be paid to consume energy
    cap = np.full(n, 0.6)
    # with a deferral cost above the value of the restart energy no pause is worth it, and no
    # restart work may appear without a pause
    sol, _ = solve_deferral_pauses(
        b, cap, np.full(n, 0.4), d, 1e6, 20.0, 0.0, 0.0, np.zeros(d), 0.5, 1, False
    )
    assert sol.y.sum() == pytest.approx(0.0, abs=1e-9)
    assert sol.objective == pytest.approx(0.0, abs=1e-7)


def test_forced_deferral_is_respected_and_settled():
    n, d = 40, 12
    b = np.zeros(n)
    floor = np.zeros(n)
    floor[5:9] = 1.0  # instructed deployment; capped at the deferrable share below
    cap = np.full(n, 0.6)
    sol = solve_deferral(
        b, cap, np.full(n, 0.4), d, 1.0, 1e6, 5.0, 0.0, 0.0, np.zeros(d), defer_floor=floor
    )
    assert np.allclose(sol.x[5:9], 0.6)
    _check_feasible(sol, cap, np.full(n, 0.4), d, 1.0)
    assert sol.objective == pytest.approx(-5.0 * 4 * 0.6 * DELTA_H, rel=1e-9)
