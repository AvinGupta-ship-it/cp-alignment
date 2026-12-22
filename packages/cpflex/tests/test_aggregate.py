from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.aggregate import (
    MonthWindows,
    centralized_min_max,
    energy_floor,
    p7_floor,
    recomputed_peak,
)
from cpflex.aggregate.peaks import DELTA_H


def _month(seed: int, n: int = 400, k: int = 2) -> tuple[np.ndarray, MonthWindows]:
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    load = 60_000 + 8_000 * np.sin(2 * np.pi * t / 96) + rng.normal(0, 300, n).cumsum() * 0.1
    starts = np.arange(n - k + 1)
    value = np.mean([load[starts + j] for j in range(k)], axis=0)
    return load, MonthWindows(2025, 7, k, starts, value, int(np.argmax(value)))


@settings(max_examples=40, deadline=None)
@given(st.integers(0, 10_000), st.sampled_from([1, 2]))
def test_recomputed_peak_matches_brute_force(seed, k):
    load, mw = _month(seed, k=k)
    rng = np.random.default_rng(seed + 1)
    change = -np.where(rng.uniform(size=len(load)) < 0.1, rng.uniform(0, 3_000, len(load)), 0)
    i, v = recomputed_peak(mw, change)
    new = load + change
    brute = [new[s : s + k].mean() for s in mw.start_pos]
    assert v == pytest.approx(max(brute), abs=1e-9)
    assert i == int(np.argmax(brute))


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("k", [1, 2])
def test_centralized_optimum_respects_p7_and_its_limits(seed, k):
    load, mw = _month(seed, n=300, k=k)
    for cap, energy in ((2_000.0, 500.0), (5_000.0, 50.0), (500.0, 1e6)):
        theta_c = centralized_min_max(mw, cap, energy)
        assert theta_c >= p7_floor(mw, cap, energy) - 1e-6  # P7 is a lower bound
        assert theta_c <= mw.peak_value + 1e-6
    # unlimited energy: only the per-interval capacity binds
    assert centralized_min_max(mw, 700.0, 1e9) == pytest.approx(mw.value.max() - 700.0, abs=1e-5)


@pytest.mark.parametrize("seed", range(6))
def test_energy_floor_brackets_the_centralized_optimum(seed):
    load, mw = _month(seed, n=300, k=2)
    energy = 300.0
    theta_lb = energy_floor(mw.value, 2, energy)
    # shaving every interval to theta_e is feasible, so it bounds the optimum from above
    lo, hi = load.min(), load.max()
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if (np.maximum(load - mid, 0).sum() * DELTA_H) <= energy else (mid, hi)
    theta_e = hi
    theta_c = centralized_min_max(mw, 1e9, energy)
    assert theta_lb - 1e-5 <= theta_c <= theta_e + 1e-5


def test_month_windows_drop_months_off_the_axis():
    from cpflex.aggregate import month_windows

    ax = pd.date_range("2025-07-01 05:00", periods=200, freq="15min", tz="UTC")
    w = pd.DataFrame(
        {
            "start_utc": list(ax[:150]) + [ax[-1] + pd.Timedelta("15min")],
            "value": np.r_[np.arange(150.0), 0.0],
            "year": 2025,
            "month": [7] * 150 + [8],
        }
    )
    out = month_windows(w, ax, 2)
    assert len(out) == 1 and out[0].peak == 149
