from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from scipy.optimize import linprog
from scipy.sparse import lil_matrix

from cpflex.flex.facility import (
    UTILIZATION_PROFILES,
    FacilityParams,
    facility_profile,
    utilization,
)
from cpflex.flex.llmbd import (
    binding_term,
    capping_energy_block,
    capping_energy_rolling,
    capturable_depth,
    expansion_derivative,
    ncp,
)

DT = 0.25


def test_block_capping_matches_direct_sum():
    p = np.random.default_rng(0).uniform(0.5, 1.0, 500)
    caps = np.array([0.9, 0.95, 0.99])
    direct = [np.maximum(p - c, 0).sum() * DT for c in caps]
    assert np.allclose(capping_energy_block(p, caps, 1), direct)
    b = p[:500].reshape(-1, 4).mean(axis=1)
    direct4 = [np.maximum(b - c, 0).sum() * 4 * DT for c in caps]
    assert np.allclose(capping_energy_block(p, caps, 4), direct4)


def _lp_rolling(p: np.ndarray, cap: float) -> float:
    n = len(p)
    a = lil_matrix((n - 1, n))
    for t in range(n - 1):
        a[t, t] = -1.0
        a[t, t + 1] = -1.0
    b = -(p[:-1] + p[1:] - 2 * cap)
    res = linprog(
        np.ones(n), A_ub=a.tocsr(), b_ub=b, bounds=[(0.0, float(v)) for v in p], method="highs"
    )
    assert res.status == 0
    return float(res.fun) * DT


@pytest.mark.parametrize("seed", range(8))
def test_rolling_greedy_is_optimal(seed):
    rng = np.random.default_rng(seed)
    p = np.clip(0.8 + 0.1 * np.cumsum(rng.normal(0, 0.05, 300)), 0.2, None)
    p = p / p.max()
    for depth in (0.02, 0.1, 0.3):
        cap = ncp(p, "30r") - depth
        assert capping_energy_rolling(p, cap) == pytest.approx(_lp_rolling(p, cap), abs=1e-9)


def test_regime_helpers():
    assert capturable_depth(0.80, 0.70) == 0.0
    assert capturable_depth(0.95, 0.70) == pytest.approx(0.10)
    assert capturable_depth(0.95, 0.90) == pytest.approx(0.05)
    assert binding_term(0.80, 0.70) == "contracted_peak_demand"
    assert binding_term(0.95, 0.70) == "ncp"
    assert expansion_derivative(cp12=60, basis=20, tic=100) == 1.0
    assert expansion_derivative(cp12=60, basis=60, tic=100) == 0.0
    assert expansion_derivative(cp12=110, basis=60, tic=100) == 1.0


@pytest.mark.parametrize("name", sorted(UTILIZATION_PROFILES))
def test_utilization_and_profile_bounds(name):
    idx = pd.date_range("2024-01-01", periods=96 * 60, freq="15min", tz="UTC")
    u = utilization(idx, name, np.random.default_rng(1))
    assert u.min() >= 0.0 and u.max() <= 1.0
    temp = 25 + 10 * np.sin(np.arange(len(idx)) / 96 * 2 * np.pi)
    prof = facility_profile(
        temp, u, FacilityParams(pue0=1.2, beta=0.01, idle_share=0.4, utilization=name)
    )
    assert prof.max() == pytest.approx(1.0)
    assert prof.min() > 0.0
