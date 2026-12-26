"""E35: analytical limits and negative controls for Propositions P10-P14.

P10 and P14 have their main property tests in ``test_facility.py`` and ``test_deploy.py``; P11 in
``test_selfgen.py``. This module adds P12 and P13 and the limiting cases in which each
proposition must reduce to a trivial answer.
"""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.decide.policies import DELTA_H, incentive_density
from cpflex.emergency.deploy import Site, damage_weighted, pro_rata
from cpflex.facility.netting import netting_shift, rate_factor, window_mean

seeds = st.integers(min_value=0, max_value=2**32 - 1)


def _windows(rng: np.random.Generator, n: int, k: int, m: int) -> list[np.ndarray]:
    starts = rng.choice(n - k, size=m, replace=False)
    return [np.arange(s, s + k) for s in starts]


@settings(max_examples=10_000, deadline=None)
@given(seeds, st.floats(min_value=0.0, max_value=3.0))
def test_p13_shift_identity_and_bound(seed: int, host_scale: float) -> None:
    rng = np.random.default_rng(seed)
    n = 96
    load = rng.uniform(0.0, 1.0, n)
    host = rng.uniform(0.0, host_scale, n) * rng.integers(0, 2, n)
    windows = _windows(rng, n, 2, 12)
    s = netting_shift(load, host, windows)
    assert s.gross - s.net == pytest.approx(s.shifted, abs=1e-12)
    assert s.shifted <= s.bound + 1e-12
    if np.all(host[np.concatenate(windows)] >= load[np.concatenate(windows)]):
        assert s.shifted == pytest.approx(s.gross, abs=1e-12)
        assert s.net == pytest.approx(0.0, abs=1e-12)


def test_p13_bound_attained_and_negative_controls() -> None:
    rng = np.random.default_rng(1)
    load = rng.uniform(0.2, 1.0, 48)
    windows = [np.array([3, 4]), np.array([20, 21])]
    assert netting_shift(load, load + 0.1, windows).share == pytest.approx(1.0)
    none = netting_shift(load, np.zeros_like(load), windows)
    assert none.shifted == 0.0 and none.net == pytest.approx(none.gross)
    outside = np.zeros_like(load)
    outside[[0, 10, 30]] = 5.0  # host output only outside the windows
    assert netting_shift(load, outside, windows).shifted == 0.0
    assert rate_factor(100.0, 0.0) == 1.0
    assert rate_factor(100.0, 25.0) == pytest.approx(4 / 3)
    with pytest.raises(ValueError):
        rate_factor(10.0, 10.0)
    with pytest.raises(ValueError):
        window_mean(load, [])


@settings(max_examples=10_000, deadline=None)
@given(seeds, st.integers(min_value=1, max_value=12), st.integers(min_value=1, max_value=4))
def test_p12_expected_value_per_hour_equals_incentive_density(
    seed: int, n_peaks: int, k: int
) -> None:
    """A reduction x in interval t lowers the determinant by x/(n_peaks k) when t is a window
    interval, so its expected value is R x P(t in W)/(n_peaks k); per hour that is pi(t) x."""
    rng = np.random.default_rng(seed)
    rate = float(rng.uniform(1e4, 1e5))
    n_scen, n = 400, 32
    member = rng.random((n_scen, n)) < rng.uniform(0.0, 0.3, n)
    t, x = int(rng.integers(0, n)), float(rng.uniform(0.1, 1.0))
    saving = rate * x * member[:, t] / (n_peaks * k)  # USD per scenario
    value_per_hour = saving.mean() / DELTA_H
    pi = incentive_density(member.mean(axis=0), rate, n_peaks, k)
    assert value_per_hour == pytest.approx(float(pi[t]) * x, rel=1e-9, abs=1e-9)


def test_p12_dilution_from_four_to_twelve_windows() -> None:
    """Same rate and the same probability of capture per window month: 12 windows divide the
    density by three, and emissions per dollar avoided rise threefold."""
    prob = np.array([0.5])
    four = incentive_density(prob, 50_000.0, 4, 2)
    twelve = incentive_density(prob, 50_000.0, 12, 2)
    assert float(four[0] / twelve[0]) == pytest.approx(3.0)


def test_p14_negative_control_equal_damages_gives_no_gain() -> None:
    sites = [Site(f"s{i}", c, 100.0) for i, c in enumerate([5.0, 8.0, 3.0])]
    dw = damage_weighted(sites, 10.0)
    pr = pro_rata(sites, 10.0)
    assert dw.damage_usd_per_h == pytest.approx(pr.damage_usd_per_h)


def test_p10_bound_rises_to_one_with_duration() -> None:
    """Stored energy is finite, so the bound is nondecreasing in d and tends to one; the
    zero-storage and unlimited-storage limits are in ``test_facility.py``."""
    from cpflex.facility.resources import EngineFleet, Storage
    from cpflex.facility.respond import Campus, sigma_lower_bound

    campus = Campus(
        "a",
        100.0,
        30.0,
        3.0,
        (Storage("ups", 60.0, 20.0, 0.95, 0.2),),
        None,
        EngineFleet(60, 2.5, 48.0),
    )
    bounds = [sigma_lower_bound(campus, 50.0, d) for d in (0.1, 0.5, 1.0, 4.0, 24.0, 1e5)]
    assert all(b2 >= b1 - 1e-12 for b1, b2 in zip(bounds, bounds[1:], strict=False))
    assert bounds[0] == 0.0 and bounds[-1] == pytest.approx(1.0, abs=1e-5)
