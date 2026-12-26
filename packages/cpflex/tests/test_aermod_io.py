"""Writers and readers for AERMET, BPIP-PRIME and AERMOD files."""

from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pytest

from cpflex.externality import aermod as a


def test_station_location_format() -> None:
    s = a.Station("03927", 32.897, -97.022, 165.7)
    assert s.location() == "03927  32.897N  97.022W  6 165.7"
    assert s.location(elevation=False) == "03927  32.897N  97.022W  6"


def test_igra_year_filter(tmp_path: Path) -> None:
    text = (
        "#USM00072249 2018 12 31 12 1103  2 x x 328350 -972986\n10 1000 1\n"
        "#USM00072249 2019 01 01 00 2325  1 x x 328350 -972986\n10 1000 2\n"
        "#USM00072249 2020 01 01 00 2325  1 x x 328350 -972986\n10 1000 3\n"
    )
    zp = tmp_path / "igra.zip"
    with zipfile.ZipFile(zp, "w") as zf:
        zf.writestr("USM00072249-data.txt", text)
    out = a.igra_year(zp, [2019])
    assert out.count("#") == 1 and "2019 01 01" in out and "10 1000 2" in out


def test_aermet_stage_files() -> None:
    sfc = a.Station("03927", 32.897, -97.022, 165.7)
    ua = a.Station("72249", 32.835, -97.299, 185.0)
    s1 = a.aermet_stage1("sfc.ish", "ua.txt", sfc, ua, 2019)
    assert "DATA      ua.txt  IGRA" in s1 and "DATA      sfc.ish  ISHD" in s1
    assert "XDATES    2019/1/1  TO  2019/12/31" in s1
    seasons = [a.SurfaceSeason(0.2, 1.0, 0.01)] * 4
    s2 = a.aermet_stage2(sfc, 2019, seasons, "o.sfc", "o.pfl")
    assert s2.count("SITE_CHAR") == 4 and "STABLEBL  ADJ_U*" in s2
    with pytest.raises(ValueError):
        a.aermet_stage2(sfc, 2019, seasons[:3], "o.sfc", "o.pfl")


def test_bpip_and_aermod_inputs(tmp_path: Path) -> None:
    stacks = [a.Stack("G01", 0.0, 0.0, 12.0, 3.9, 744.45, 40.0, 0.52)]
    bld = [a.Building("HALL", ((0, 10), (0, 130), (250, 130), (250, 10)), 15.0)]
    bp = a.bpip_input("t", bld, stacks)
    assert bp.splitlines()[:5] == ["'t'", "'P'", "'METERS'    1.0", "'UTMN'  0.0", "1"]
    assert "'G01'  0.0  12.00  0.00  0.00" in bp
    so = a.read_bpip_so("  SO BUILDHGT G01  15.00 15.00\n other\n  SO XBADJ G01 -1.0\n")
    assert len(so) == 2
    inp = a.aermod_input(
        "test",
        stacks,
        so,
        np.array([[100.0, 0.0]]),
        "x.sfc",
        "x.pfl",
        "03927",
        "72249",
        2019,
        165.7,
        [(8, 13), (8, 15)],
        "p.pst",
    )
    assert "MODELOPT  CONC  FLAT  ARM2" in inp and "DAYRANGE  8/13  8/15" in inp
    assert "BUILDHGT G01  15.00 15.00" in inp and "DISCCART  100.00  0.00" in inp
    pst = tmp_path / "p.pst"
    pst.write_text("* header\n   100.0 0.0 250.5 0.0 0.0 0.0 1-HR ALL 19081316\n")
    d = a.read_postfile(pst)
    assert d.iloc[0]["conc"] == 250.5 and d.iloc[0]["date"] == "19081316"
