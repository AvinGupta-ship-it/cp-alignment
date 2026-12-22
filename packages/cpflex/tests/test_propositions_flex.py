"""Propositions P6 and P8 of the mathematical framework (§11).

P6 is also checked against HiGHS in ``test_decide.py``; P7 is in ``test_aggregate.py``.
"""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from cpalloc import llmbd_new_interconnection, load_floor
from cpflex.decide.lp import solve_month_lp
from cpflex.decide.policies import DELTA_H, incentive_density, myopic
from cpflex.flex.llmbd import binding_term, capturable_depth

seeds = st.integers(min_value=0, max_value=2**32 - 1)


def _floor_rule():
    from pathlib import Path

    for parent in Path(__file__).resolve().parents:
        path = parent / "specs" / "rules" / "ercot_llmbd_2026.yaml"
        if path.is_file():
            return load_floor(path)
    pytest.skip("repository rule specifications not available")


@given(seeds, st.floats(min_value=0.0, max_value=5_000.0), st.floats(min_value=0.0, max_value=1.0))
def test_p6_closed_form_value(seed, v, phi):
    """Separable risk-neutral problem: x* = xbar 1{Pi + phi p > v}, value sum (.)^+ xbar Delta."""
    rng = np.random.default_rng(seed)
    n = 2976
    prob = rng.dirichlet(np.full(n, 0.05)) * 2.0
    pi = incentive_density(np.clip(prob, 0.0, 1.0), 75_527.27, 12, 2)
    price = rng.gamma(2.0, 30.0, n)
    xbar = rng.uniform(0.0, 1.0, n)
    margin = pi + phi * price - v
    x, rec = solve_month_lp(margin, xbar)
    assert rec.status == "Optimal"
    closed = float((np.maximum(margin, 0.0) * xbar).sum() * DELTA_H)
    assert float((margin * x).sum() * DELTA_H) == pytest.approx(closed, rel=1e-7, abs=1e-6)
    rule = myopic(pi, v, phi * price, depth=xbar)
    decisive = np.abs(margin) > 1e-4
    assert np.allclose(x[decisive], rule[decisive], atol=1e-7)


@given(
    st.floats(min_value=0.3, max_value=1.4),
    st.floats(min_value=0.0, max_value=1.2),
    st.lists(st.floats(min_value=0.0, max_value=1.0), min_size=5, max_size=30),
)
def test_p8_piecewise_linear_capping_value(kappa, cp12_share, depths):
    """Covered loads: billing demand and the value of capping are piecewise linear in
    (kappa, x), with slope one up to the capturable depth and zero beyond it."""
    rule = _floor_rule()
    cp12 = min(cp12_share, kappa)  # 12CP demand never exceeds the NCP (P2)

    def b(ncp: float) -> float:
        return llmbd_new_interconnection(
            rule, contracted_peak_demand=1.0, ncp=ncp, cp12=min(cp12, ncp)
        ).value

    depth_star = capturable_depth(kappa)
    for x in depths:
        x = min(x, kappa)
        saving = b(kappa) - b(kappa - x)
        assert saving == pytest.approx(min(x, depth_star), abs=1e-12)
    # kink at 0.85 CPD when the 12CP term is below it
    if cp12 < 0.85 - 1e-6:
        eps = 1e-6
        assert (b(0.85 + eps) - b(0.85)) / eps == pytest.approx(1.0, abs=1e-6)
        assert (b(0.85) - b(0.85 - eps)) / eps == pytest.approx(0.0, abs=1e-6)
        assert binding_term(0.85 + 1e-3, cp12) == "ncp"
        assert binding_term(0.85 - 1e-3, cp12) == "contracted_peak_demand"
