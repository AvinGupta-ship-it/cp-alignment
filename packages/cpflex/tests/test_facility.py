"""Response attribution and Proposition P10 (extension framework §2, §6)."""

from __future__ import annotations

import math

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from scipy.optimize import linprog

from cpflex.facility import (
    TIER2_ABOVE_560KW_G_PER_KWH,
    Campus,
    EngineFleet,
    Storage,
    ThermalCoast,
    cooling_cop,
    respond,
    sigma_lower_bound,
)

pos = st.floats(min_value=0.0, max_value=500.0, allow_nan=False, allow_infinity=False)
frac = st.floats(min_value=0.0, max_value=1.0, allow_nan=False)


def _campus(
    it: float,
    cool: float,
    ups: tuple[float, float],
    bess: tuple[float, float],
    thermal: tuple[float, float],
    engines: tuple[int, float, float] | None,
    cop: float = 3.0,
) -> Campus:
    storages = (
        Storage("ups", ups[0], ups[1], efficiency=0.95, reserve_fraction=0.5),
        Storage("bess", bess[0], bess[1], efficiency=0.92, reserve_fraction=0.0),
    )
    fleet = None if engines is None else EngineFleet(engines[0], engines[1], engines[2])
    return Campus("test", it, cool, cop, storages, ThermalCoast(thermal[0], thermal[1]), fleet)


@st.composite
def instances(draw: st.DrawFn) -> tuple[Campus, float, float]:
    it = draw(st.floats(min_value=1.0, max_value=500.0))
    cool = draw(st.floats(min_value=0.0, max_value=0.6)) * it
    campus = _campus(
        it,
        cool,
        (draw(pos), draw(pos)),
        (draw(pos), draw(pos)),
        (draw(pos), draw(frac)),
        (draw(st.integers(0, 400)), draw(st.floats(0.0, 4.0)), draw(st.floats(0.0, 72.0))),
        cop=draw(st.floats(min_value=1.0, max_value=8.0)),
    )
    delta = draw(frac) * campus.demand_mw
    duration = draw(st.floats(min_value=0.0, max_value=24.0))
    return campus, delta, duration


@settings(max_examples=2000, deadline=None)
@given(instances())
def test_energy_conservation(case: tuple[Campus, float, float]) -> None:
    campus, delta, duration = case
    r = respond(campus, delta, duration)
    assert r.noncombustion_mwh + r.engine_mwh + r.unmet_mwh == pytest.approx(
        r.requested_mwh, rel=1e-9, abs=1e-9
    )
    assert min(r.thermal_mwh, r.engine_mwh, r.unmet_mwh, *r.storage_mwh.values()) >= 0.0


@settings(max_examples=10_000, deadline=None)
@given(instances())
def test_p10_bound_holds_when_operator_covers_the_instruction(
    case: tuple[Campus, float, float],
) -> None:
    campus, delta, duration = case
    r = respond(campus, delta, duration)
    if r.unmet_mwh > 0.0 or r.operator_mwh <= 0.0:
        return
    assert r.sigma >= sigma_lower_bound(campus, delta, duration) - 1e-9


@settings(max_examples=2000, deadline=None)
@given(instances())
def test_p10_bound_is_attained_without_binding_power_limits(
    case: tuple[Campus, float, float],
) -> None:
    campus, delta, duration = case
    big = 1e6
    loose = Campus(
        campus.name,
        campus.it_mw,
        campus.cooling_mw,
        campus.cop,
        tuple(
            Storage(s.name, big, s.energy_mwh, s.efficiency, s.reserve_fraction)
            for s in campus.storages
        ),
        ThermalCoast(campus.thermal.capacity_mwh_th, 1.0) if campus.thermal else None,
        EngineFleet(1, big, big),
    )
    r = respond(loose, delta, duration)
    assert loose.thermal is not None
    if r.requested_mwh < 1e-9 or loose.cooling_mw * duration < loose.thermal.energy_mwh(loose.cop):
        return
    assert r.unmet_mwh == 0.0
    assert r.sigma == pytest.approx(sigma_lower_bound(loose, delta, duration), abs=1e-9)


def _lp_max_noncombustion(
    limits: list[tuple[float, float]], delta: float, duration: float, slots: int
) -> float:
    """Time-indexed LP: maximize delivered energy subject to power, energy and aggregate limits."""
    n = len(limits)
    dt = duration / slots
    c = -np.full(n * slots, dt)
    a_rows: list[np.ndarray] = []
    b: list[float] = []
    for r, (_, energy) in enumerate(limits):
        row = np.zeros(n * slots)
        row[r * slots : (r + 1) * slots] = dt
        a_rows.append(row)
        b.append(energy)
    for t in range(slots):
        row = np.zeros(n * slots)
        row[t::slots] = 1.0
        a_rows.append(row)
        b.append(delta)
    bounds = [(0.0, p) for p, _ in limits for _ in range(slots)]
    res = linprog(c, A_ub=np.array(a_rows), b_ub=np.array(b), bounds=bounds, method="highs")
    assert res.status == 0
    return float(-res.fun)


def test_closed_form_matches_time_indexed_lp() -> None:
    rng = np.random.default_rng(20261225)
    for _ in range(300):
        it = rng.uniform(5.0, 400.0)
        cool = rng.uniform(0.05, 0.5) * it
        campus = _campus(
            it,
            cool,
            tuple(rng.uniform(0.0, 300.0, 2)),
            tuple(rng.uniform(0.0, 300.0, 2)),
            (rng.uniform(0.0, 300.0), rng.uniform(0.0, 1.0)),
            None,
            cop=rng.uniform(1.5, 6.0),
        )
        delta = rng.uniform(0.0, 1.0) * campus.demand_mw
        duration = rng.uniform(0.1, 12.0)
        limits = [(s.power_mw, s.offered_mwh) for s in campus.storages]
        assert campus.thermal is not None
        limits.append((campus.thermal.power_mw(cool), campus.thermal.energy_mwh(campus.cop)))
        lp = _lp_max_noncombustion(limits, delta, duration, slots=24)
        closed = respond(campus, delta, duration).noncombustion_mwh
        assert closed == pytest.approx(lp, rel=1e-7, abs=1e-6)


def test_limiting_cases() -> None:
    no_storage = Campus("a", 100.0, 30.0, 3.0, (), None, EngineFleet(60, 2.5, 24.0))
    r = respond(no_storage, 50.0, 2.0)
    assert r.sigma == 1.0 and r.unmet_mwh == 0.0
    huge = Campus("b", 100.0, 30.0, 3.0, (Storage("bess", 1e4, 1e6, 1.0, 0.0),), None, None)
    r = respond(huge, 50.0, 2.0)
    assert r.sigma == 0.0 and r.unmet_mwh == 0.0
    short_fuel = Campus("c", 100.0, 30.0, 3.0, (), None, EngineFleet(60, 2.5, 1.0))
    r = respond(short_fuel, 100.0, 4.0)
    assert r.engine_mwh == pytest.approx(150.0) and r.unmet_mwh == pytest.approx(250.0)
    assert math.isnan(respond(no_storage, 0.0, 2.0).sigma)
    with pytest.raises(ValueError):
        respond(no_storage, 200.0, 1.0)


def test_tier2_emissions_in_kilograms() -> None:
    fleet = EngineFleet(1, 2.5, 24.0)
    assert fleet.emission_g_per_kwh == TIER2_ABOVE_560KW_G_PER_KWH
    kg = fleet.emissions_kg(1000.0)  # one GWh
    assert kg["nox_nmhc"] == pytest.approx(6400.0)
    assert kg["pm"] == pytest.approx(200.0)


def test_cooling_cop_envelope() -> None:
    temps = np.linspace(-10.0, 50.0, 61)
    cops = [cooling_cop(t, 5.0, 25.0, 0.03, 1.5) for t in temps]
    assert all(a >= b for a, b in zip(cops, cops[1:], strict=False))
    assert min(cops) == 1.5
    with pytest.raises(ValueError):
        cooling_cop(30.0, 0.0, 25.0, 0.02, 1.5)


def test_parameter_validation() -> None:
    with pytest.raises(ValueError):
        Storage("ups", 1.0, 1.0, efficiency=0.0, reserve_fraction=0.5)
    with pytest.raises(ValueError):
        Storage("ups", -1.0, 1.0, efficiency=0.9, reserve_fraction=0.5)
    with pytest.raises(ValueError):
        ThermalCoast(10.0, 1.5)
    with pytest.raises(ValueError):
        EngineFleet(-1, 2.0, 24.0)
