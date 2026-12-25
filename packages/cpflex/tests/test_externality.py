"""Near-field screening and damage tables (analytic checks)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from cpflex.externality import (
    DamageTable,
    Source,
    briggs_rise,
    briggs_sigmas,
    buoyancy_flux,
    damages,
    ground_concentration,
    ground_concentration_array,
    max_offsite,
)


def test_briggs_rural_d_values() -> None:
    sy, sz = briggs_sigmas(np.array([1000.0]), "D", urban=False)
    assert sy[0] == pytest.approx(0.08 * 1000 / math.sqrt(1.1))
    assert sz[0] == pytest.approx(0.06 * 1000 / math.sqrt(2.5))
    with pytest.raises(ValueError):
        briggs_sigmas(np.array([10.0]), "G", urban=False)


def test_ground_release_centerline_matches_closed_form() -> None:
    q, u, x = 10.0, 2.0, 500.0
    c = ground_concentration([Source(0, 0, 0.0, q)], np.array([[x, 0.0]]), u, 0.0, "D", True)
    sy, sz = briggs_sigmas(np.array([x]), "D", urban=True)
    assert c[0] == pytest.approx(q / (math.pi * u * sy[0] * sz[0]) * 1e6)


def test_linearity_symmetry_and_upwind() -> None:
    rec = np.array([[300.0, 40.0], [300.0, -40.0], [-300.0, 0.0]])
    one = ground_concentration([Source(0, 0, 5.0, 1.0)], rec, 3.0, 0.0, "E", False)
    two = ground_concentration([Source(0, 0, 5.0, 1.0)] * 2, rec, 3.0, 0.0, "E", False)
    assert two == pytest.approx(2 * one)
    assert one[0] == pytest.approx(one[1]) and one[2] == 0.0
    faster = ground_concentration([Source(0, 0, 5.0, 1.0)], rec, 6.0, 0.0, "E", False)
    assert faster[0] == pytest.approx(one[0] / 2)


def test_max_offsite_excludes_property() -> None:
    src = [Source(0, 0, 0.0, 5.0)]
    grid = np.array([[x, 0.0] for x in (50.0, 150.0, 400.0)])
    worst = max_offsite(src, lambda x, y: abs(x) < 100, grid, [2.0], np.array([0.0]), ["F"], False)
    inside_only = ground_concentration(src, grid, 2.0, 0.0, "F", False)
    assert worst.concentration_ug_m3 == pytest.approx(inside_only[1])
    assert worst.stability == "F"


def test_damages_carry_model_metadata() -> None:
    table = DamageTable("test", 2024, "VSL test", {("nox", "a"): 1000.0})
    assert damages({"nox": 2.5}, "a", table) == {"nox": 2500.0}
    with pytest.raises(KeyError):
        damages({"pm25": 1.0}, "a", table)


def test_vectorized_matches_reference() -> None:
    rng = np.random.default_rng(7)
    srcs = [
        Source(*rng.uniform(-50, 50, 2), rng.uniform(0, 15), rng.uniform(0.1, 5)) for _ in range(9)
    ]
    rec = rng.uniform(-500, 500, (40, 2))
    arr = np.array([[s.x_m, s.y_m, s.height_m, s.rate_g_s] for s in srcs])
    for st, urban in (("A", False), ("D", True), ("F", False)):
        ref = ground_concentration(srcs, rec, 2.5, 33.0, st, urban)
        vec = ground_concentration_array(arr, rec, 2.5, 33.0, st, urban)
        assert vec == pytest.approx(ref, rel=1e-12, abs=1e-12)


def test_plume_rise_properties() -> None:
    f = buoyancy_flux(8.47, 744.0, 303.0)
    assert f == pytest.approx(9.81 * 8.47 * 441.0 / (math.pi * 744.0))
    assert buoyancy_flux(8.0, 290.0, 300.0) == 0.0
    x = np.array([10.0, 50.0, 200.0, 2000.0])
    rise = briggs_rise(x, np.full(4, f), 2.0, "D", 303.0)
    assert np.all(np.diff(rise) >= 0)
    assert rise[-1] == pytest.approx(21.425 * f**0.75 / 2.0)
    stable = briggs_rise(x, np.full(4, f), 2.0, "F", 303.0)
    assert np.all(stable <= rise + 1e-12)
    assert np.all(briggs_rise(x, np.zeros(4), 2.0, "D", 303.0) == 0.0)
    rec = np.array([[100.0, 0.0]])
    low = ground_concentration_array(np.array([[0, 0, 5.0, 1.0]]), rec, 2.0, 0.0, "D", True)
    risen = ground_concentration_array(np.array([[0, 0, 5.0, 1.0, f]]), rec, 2.0, 0.0, "D", True)
    assert risen[0] < low[0]
