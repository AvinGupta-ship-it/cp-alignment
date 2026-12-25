"""Emission scenarios, InMAP projection, valuation conversion and per-MWh damages."""

from __future__ import annotations

import math

import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from cpflex.externality import models as m


def test_tier2_split_preserves_ceiling() -> None:
    s = m.tier2_ceiling()
    assert s.g_per_kwh["nox"] + s.g_per_kwh["voc"] == pytest.approx(6.4)
    assert s.g_per_kwh["nox"] / 6.4 == pytest.approx(0.024 / (0.024 + 7.05e-4 * 0.91))
    assert s.g_per_kwh["so2"] == pytest.approx(8.09e-3 * 0.0015 * 608.0)


def test_ap42_uncontrolled_values() -> None:
    s = m.ap42_uncontrolled()
    assert s.g_per_kwh["nox"] == pytest.approx(14.592)
    assert s.g_per_kwh["pm25"] == pytest.approx(0.0573 * 0.007 * 608.0)


def test_projection_origin_and_parallels() -> None:
    x, y = m.inmap_xy(40.0, -97.0)
    assert abs(x) < 1e-6 and abs(y) < 1e-6
    # Along the central meridian, y grows with latitude and x stays zero.
    xs, ys = zip(*(m.inmap_xy(lat, -97.0) for lat in (25.0, 30.0, 35.0)), strict=True)
    assert all(abs(v) < 1e-6 for v in xs) and ys[0] < ys[1] < ys[2] < 0


@given(st.floats(25.0, 49.0), st.floats(-124.0, -67.0))
def test_projection_scale_factor_on_parallels(lat: float, lon: float) -> None:
    # Conformal: local east-west scale equals north-south scale (finite differences).
    h = 1e-4
    x0, y0 = m.inmap_xy(lat, lon)
    xe, ye = m.inmap_xy(lat, lon + h)
    xn, yn = m.inmap_xy(lat + h, lon)
    k_ew = math.hypot(xe - x0, ye - y0) / (
        6370997.0 * math.radians(h) * math.cos(math.radians(lat))
    )
    k_ns = math.hypot(xn - x0, yn - y0) / (6370997.0 * math.radians(h))
    assert k_ew == pytest.approx(k_ns, rel=1e-4)


def test_inmap_cell_lookup_and_vsl() -> None:
    x, y = m.inmap_xy(32.0, -97.0)
    cells = pd.DataFrame(
        {
            "Location_W": [x - 500, x + 500],
            "Location_E": [x + 500, x + 1500],
            "Location_S": [y - 500, y - 500],
            "Location_N": [y + 500, y + 500],
            "MD_PM2.5_ground": [9.0e6, 1.8e7],
            "MM_PM2.5_ground": [1.0, 2.0],
            "MD_SO2_ground": [1.0, 1.0],
            "MD_NOx_ground": [2.0, 2.0],
            "MD_VOC_ground": [3.0, 3.0],
        }
    )
    assert m.inmap_cell(cells, 32.0, -97.0).name == 0
    assert m.inmap_implied_vsl(cells) == pytest.approx(9.0)
    site = m.inmap_site(cells, 32.0, -97.0)
    assert site.usd_per_t == {"pm25": 9.0e6, "so2": 1.0, "nox": 2.0, "voc": 3.0}
    with pytest.raises(LookupError):
        m.inmap_cell(cells, 45.0, -80.0)


def test_epa_variants_and_per_mwh() -> None:
    bpt = {
        "pm_low": {"pm25": 100.0, "so2": 10.0, "nox": 5.0},
        "pm_high": {"pm25": 200.0, "so2": 20.0, "nox": 10.0},
        "o3_short": {"nox": 1.0, "voc": 0.5},
        "o3_long": {"nox": 8.0, "voc": 4.0},
    }
    central = m.epa_site(bpt, "central")
    assert central.usd_per_t == {"pm25": 100.0, "so2": 10.0, "nox": 13.0, "voc": 4.0}
    scen = m.EmissionScenario("x", {"nox": 2.0, "pm25": 1.0, "voc": 1.0, "so2": 0.0}, "test")
    assert central.per_mwh(scen) == pytest.approx((2.0 * 13.0 + 100.0 + 4.0) / 1000.0)


def test_seasons() -> None:
    assert [m.season_of(k) for k in (12, 1, 2, 3, 5, 6, 8, 9, 11)] == [
        "Winter",
        "Winter",
        "Winter",
        "Spring",
        "Spring",
        "Summer",
        "Summer",
        "Fall",
        "Fall",
    ]


def test_harmonize_and_native() -> None:
    cpi = pd.Series({2010: 100.0, 2019: 120.0, 2024: 150.0})
    site = m.SiteDamages(m.EASIUR_VALUATION, "Area", "Annual", {"nox": 1000.0})
    nat = m.native(site, cpi, 2024)
    assert nat.usd_per_t["nox"] == pytest.approx(1500.0)
    har = m.harmonize(site, cpi, 2024, vsl_musd=11.3, vsl_year=2019)
    # 1000 * 1.5 * (11.3 * 150/120) / (8.8 * 150/100)
    assert har.usd_per_t["nox"] == pytest.approx(1500.0 * (11.3 * 1.25) / (8.8 * 1.5))
    assert har.valuation.dollar_year == 2024


def test_read_epa_bpt_converts_short_tons(tmp_path) -> None:  # type: ignore[no-untyped-def]
    pm, o3 = tmp_path / "pm.xlsx", tmp_path / "o3.xlsx"
    with pd.ExcelWriter(pm) as w:
        for level, scale in (("low", 1.0), ("high", 2.0)):
            pd.DataFrame(
                {
                    "sectorname": ["ice"],
                    "State": ["TX"],
                    "NH3": [1.0],
                    "NOX": [10.0 * scale],
                    "PM": [100.0 * scale],
                    "SO2": [5.0 * scale],
                }
            ).to_excel(w, sheet_name=f"ICE_{level}_2", index=False)
    with pd.ExcelWriter(o3) as w:
        for term, scale in (("short", 1.0), ("long", 8.0)):
            pd.DataFrame(
                {"sectorname": ["ICE"], "State": ["TX"], "NOX": [1.0 * scale], "VOC": [0.5 * scale]}
            ).to_excel(w, sheet_name=f"ICE_{term}_2", index=False)
    bpt = m.read_epa_bpt(pm, o3)
    k = 1000.0 / 907.18474
    assert bpt["pm_low"]["pm25"] == pytest.approx(100.0 * k)
    assert bpt["o3_long"]["nox"] == pytest.approx(8.0 * k)
    assert m.epa_site(bpt, "high").usd_per_t["nox"] == pytest.approx((20.0 + 8.0) * k)
