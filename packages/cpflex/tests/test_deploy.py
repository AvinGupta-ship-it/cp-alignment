"""Proposition P14: damage-weighted deployment equals the LP optimum and never loses to pro rata."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.emergency import Site, damage_weighted, lp_optimal, pro_rata


@st.composite
def instances(draw: st.DrawFn) -> tuple[list[Site], float]:
    n = draw(st.integers(1, 12))
    sites = [
        Site(
            f"s{i}",
            draw(st.floats(0.0, 500.0)),
            draw(st.floats(0.0, 5000.0)),
            draw(st.one_of(st.none(), st.floats(0.0, 500.0))),
        )
        for i in range(n)
    ]
    total = sum(s.cap_mw for s in sites)
    return sites, draw(st.floats(0.0, 1.0)) * total


@settings(max_examples=2000, deadline=None)
@given(instances())
def test_greedy_matches_lp_and_beats_pro_rata(case: tuple[list[Site], float]) -> None:
    sites, req = case
    g, lp, pr = damage_weighted(sites, req), lp_optimal(sites, req), pro_rata(sites, req)
    for a in (g, lp, pr):
        assert sum(a.mw.values()) == pytest.approx(req, abs=1e-6)
        assert all(-1e-6 <= a.mw[s.name] <= s.cap_mw + 1e-6 for s in sites)
    # HiGHS meets the constraints to its primal feasibility tolerance (1e-7 MW), so bounds hold
    # to that tolerance and the LP objective may differ from the exact greedy value by that
    # much times the damage.
    tol = 1e-6 * max([1.0, *(s.damage_usd_per_mwh for s in sites)])
    assert g.damage_usd_per_h == pytest.approx(lp.damage_usd_per_h, rel=1e-7, abs=tol)
    assert g.damage_usd_per_h <= pr.damage_usd_per_h + 1e-4


def test_nearfield_cap_and_infeasible() -> None:
    sites = [Site("a", 100.0, 10.0, nearfield_cap_mw=20.0), Site("b", 100.0, 50.0)]
    g = damage_weighted(sites, 60.0)
    assert g.mw == {"a": 20.0, "b": 40.0} and g.damage_usd_per_h == 2200.0
    with pytest.raises(ValueError):
        damage_weighted(sites, 200.0)
