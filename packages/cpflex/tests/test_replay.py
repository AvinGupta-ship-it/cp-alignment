"""Replay cost curves against the allocation module and the fuel-limited stepper."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpflex.emergency import Site, curve_cost, lp_optimal, pro_rata, replay_with_fuel, rule_curve


@st.composite
def fleets(draw: st.DrawFn) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    n = draw(st.integers(1, 10))
    cap = np.array([draw(st.floats(0.1, 300.0)) for _ in range(n)])
    dmg = np.array([draw(st.floats(0.0, 800.0)) for _ in range(n)])
    tech = np.array([draw(st.integers(0, 2)) for _ in range(n)])
    return cap, dmg, tech, draw(st.floats(0.0, 1.0)) * float(cap.sum())


@settings(max_examples=500, deadline=None)
@given(fleets())
def test_curves_match_allocations(case: tuple[np.ndarray, np.ndarray, np.ndarray, float]) -> None:
    cap, dmg, tech, req = case
    sites = [
        Site(f"s{i}", float(c), float(d)) for i, (c, d) in enumerate(zip(cap, dmg, strict=True))
    ]
    dw, _ = curve_cost(np.array([req]), rule_curve("damage_weighted", cap, dmg, tech))
    pr, _ = curve_cost(np.array([req]), rule_curve("pro_rata", cap, dmg, tech))
    ct, _ = curve_cost(np.array([req]), rule_curve("cleanest_technology_first", cap, dmg, tech))
    tol = 1e-6 * max(1.0, float(dmg.max()) * float(cap.sum()))
    assert dw[0] == pytest.approx(lp_optimal(sites, req).damage_usd_per_h, abs=tol)
    assert pr[0] == pytest.approx(pro_rata(sites, req).damage_usd_per_h, abs=tol)
    assert dw[0] <= ct[0] + tol and dw[0] <= pr[0] + tol


@settings(max_examples=200, deadline=None)
@given(fleets(), st.lists(st.floats(0.0, 1.0), min_size=1, max_size=12))
def test_fuel_stepper_reduces_to_curve_when_fuel_is_slack(
    case: tuple[np.ndarray, np.ndarray, np.ndarray, float], shares: list[float]
) -> None:
    cap, dmg, tech, _ = case
    req = np.array(shares) * cap.sum()
    dt = np.full(len(req), 1 / 12)
    for rule in ("damage_weighted", "pro_rata", "cleanest_technology_first"):
        rep = replay_with_fuel(req, dt, cap, dmg, np.full(len(cap), 1e6), rule, tech)
        cost, served = curve_cost(req, rule_curve(rule, cap, dmg, tech))
        assert rep.damages_usd == pytest.approx(float((cost * dt).sum()), rel=1e-9, abs=1e-6)
        assert rep.unserved_mwh == pytest.approx(0.0, abs=1e-6)


def test_fuel_limit_shifts_and_leaves_unserved() -> None:
    cap = np.array([100.0, 100.0])
    dmg = np.array([10.0, 50.0])
    fuel = np.array([1.0, 2.0])  # 100 MWh and 200 MWh
    req = np.full(4, 100.0)  # 4 h at 100 MW
    rep = replay_with_fuel(req, np.ones(4), cap, dmg, fuel, "damage_weighted")
    # Cheap site runs hour 1, expensive site hours 2-3, nothing left for hour 4.
    assert rep.damages_usd == pytest.approx(100 * 10 + 200 * 50)
    assert rep.served_mwh == pytest.approx(300.0) and rep.unserved_mwh == pytest.approx(100.0)
