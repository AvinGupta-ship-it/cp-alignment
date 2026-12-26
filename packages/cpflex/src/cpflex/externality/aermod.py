"""Control files and output readers for EPA's AERMET, BPIP-PRIME and AERMOD (Component M).

The models themselves are EPA's Fortran programs compiled from source; this module writes their
inputs and reads their outputs. Conventions follow the AERMET and AERMOD user guides: AERMET
stage 1 extracts and quality-checks ISD surface and IGRA upper-air data, stage 2 merges them and
computes boundary-layer parameters with seasonal surface characteristics; BPIP-PRIME computes
direction-specific building dimensions for downwash; AERMOD computes 1-hour concentrations with
the ambient ratio method (ARM2) for NO2.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

__all__ = [
    "Building",
    "Stack",
    "Station",
    "SurfaceSeason",
    "aermet_stage1",
    "aermet_stage2",
    "aermod_input",
    "bpip_input",
    "igra_year",
    "read_bpip_so",
    "read_postfile",
]


@dataclass(frozen=True)
class Station:
    site_id: str
    lat: float
    lon: float
    elevation_m: float
    tadjust: int = 6  # hours from UTC to local standard time (Central)

    def location(self, elevation: bool = True) -> str:
        ns = f"{abs(self.lat):.3f}{'N' if self.lat >= 0 else 'S'}"
        ew = f"{abs(self.lon):.3f}{'W' if self.lon < 0 else 'E'}"
        tail = f" {self.elevation_m:.1f}" if elevation else ""
        return f"{self.site_id}  {ns}  {ew}  {self.tadjust}{tail}"


@dataclass(frozen=True)
class SurfaceSeason:
    """AERMET site characteristics for one season (index 1 winter, 2 spring, 3 summer, 4 autumn)."""

    albedo: float
    bowen: float
    z0_m: float


def igra_year(zip_path: Path, years: Iterable[int]) -> str:
    """Soundings for ``years`` from an IGRA version 2 period-of-record archive, as text."""
    wanted = {str(y) for y in years}
    out = io.StringIO()
    keep = False
    with zipfile.ZipFile(zip_path) as zf, zf.open(zf.namelist()[0]) as fh:
        for raw in io.TextIOWrapper(fh, encoding="ascii", errors="replace"):
            if raw.startswith("#"):
                keep = raw[13:17] in wanted
            if keep:
                out.write(raw)
    return out.getvalue()


def aermet_stage1(
    surface_file: str, upper_file: str, surface: Station, upper: Station, year: int
) -> str:
    return "\n".join(
        [
            "JOB",
            "  REPORT     s1.rpt",
            "  MESSAGES   s1.msg",
            "",
            "UPPERAIR",
            f"  DATA      {upper_file}  IGRA",
            "  EXTRACT   uaext.dat",
            f"  XDATES    {year}/1/1  TO  {year}/12/31",
            f"  LOCATION  {upper.location()}",
            "  QAOUT     uaqa.dat",
            "",
            "SURFACE",
            f"  DATA      {surface_file}  ISHD",
            "  EXTRACT   sfext.dat",
            f"  XDATES    {year}/1/1  TO  {year}/12/31",
            f"  LOCATION  {surface.location()}",
            "  QAOUT     sfqa.dat",
            "",
        ]
    )


def aermet_stage2(
    surface: Station, year: int, seasons: Sequence[SurfaceSeason], sfc: str, pfl: str
) -> str:
    if len(seasons) != 4:
        raise ValueError("four seasons are required (winter, spring, summer, autumn)")
    lines = [
        "JOB",
        "  REPORT     s2.rpt",
        "  MESSAGES   s2.msg",
        "",
        "UPPERAIR",
        "  QAOUT      uaqa.dat",
        "",
        "SURFACE",
        "  QAOUT      sfqa.dat",
        "",
        "METPREP",
        f"  XDATES     {year}/01/01 TO {year}/12/31",
        f"  LOCATION   {surface.location(elevation=False)}",
        "  METHOD     REFLEVEL  SUBNWS",
        "  METHOD     WIND_DIR  RANDOM",
        "  METHOD     STABLEBL  ADJ_U*",
        "  NWS_HGT    WIND      10.0",
        f"  OUTPUT     {sfc}",
        f"  PROFILE    {pfl}",
        "",
        "  FREQ_SECT  SEASONAL 1",
        "  SECTOR     1     0   360",
    ]
    for i, s in enumerate(seasons, start=1):
        lines.append(f"  SITE_CHAR  {i}  1  {s.albedo:.2f}  {s.bowen:.2f}  {s.z0_m:.3f}")
    lines.append("")
    return "\n".join(lines)


@dataclass(frozen=True)
class Stack:
    name: str
    x: float
    y: float
    height_m: float
    rate_g_s: float
    temp_k: float
    velocity_m_s: float
    diameter_m: float


@dataclass(frozen=True)
class Building:
    name: str
    corners: tuple[tuple[float, float], ...]
    height_m: float


def bpip_input(title: str, buildings: Sequence[Building], stacks: Sequence[Stack]) -> str:
    """BPIP-PRIME input in its fixed free-format order (title, option, units, base, tiers)."""
    lines = [f"'{title}'", "'P'", "'METERS'    1.0", "'UTMN'  0.0", f"{len(buildings)}"]
    for b in buildings:
        lines.append(f"'{b.name}'  1  0.0")
        lines.append(f"{len(b.corners)}  {b.height_m:.2f}")
        lines.extend(f"  {x:.2f}  {y:.2f}" for x, y in b.corners)
    lines.append(f"{len(stacks)}")
    lines.extend(f"'{s.name}'  0.0  {s.height_m:.2f}  {s.x:.2f}  {s.y:.2f}" for s in stacks)
    return "\n".join(lines) + "\n"


BPIP_KEYS = ("BUILDHGT", "BUILDWID", "BUILDLEN", "XBADJ", "YBADJ")


def read_bpip_so(text: str) -> list[str]:
    """The AERMOD SO-pathway building lines from a BPIP-PRIME output file."""
    return [
        line.rstrip()
        for line in text.splitlines()
        if line.strip().startswith("SO ") and any(k in line for k in BPIP_KEYS)
    ]


def aermod_input(
    title: str,
    stacks: Sequence[Stack],
    building_lines: Sequence[str],
    receptors: np.ndarray,
    sfc: str,
    pfl: str,
    surface_id: str,
    upper_id: str,
    year: int,
    base_elev_m: float,
    days: Sequence[tuple[int, int]],
    postfile: str,
    urban_population: int | None = None,
) -> str:
    """AERMOD input for 1-hour NO2 with ARM2 at discrete receptors on selected days."""
    co = [
        "CO STARTING",
        f"   TITLEONE  {title[:68]}",
        "   MODELOPT  CONC  FLAT  ARM2",
        "   AVERTIME  1",
        "   POLLUTID  NO2",
        "   ARMRATIO  0.5  0.9",
    ]
    if urban_population is not None:
        co.append(f"   URBANOPT  {urban_population}")
    co += [
        "   RUNORNOT  RUN",
        "   ERRORFIL  errors.out",
        "CO FINISHED",
        "",
        "SO STARTING",
        "   ELEVUNIT  METERS",
    ]
    so = [f"   LOCATION  {s.name}  POINT  {s.x:.2f}  {s.y:.2f}  0.0" for s in stacks]
    so += [
        f"   SRCPARAM  {s.name}  {s.rate_g_s:.5f}  {s.height_m:.2f}  {s.temp_k:.2f}  "
        f"{s.velocity_m_s:.3f}  {s.diameter_m:.3f}"
        for s in stacks
    ]
    so += [f"   {line.strip()[3:].strip()}" for line in building_lines]
    if urban_population is not None:
        so.append("   URBANSRC  ALL")
    so += ["   SRCGROUP  ALL", "SO FINISHED", "", "RE STARTING"]
    re_ = [f"   DISCCART  {x:.2f}  {y:.2f}" for x, y in receptors]
    re_ += [
        "RE FINISHED",
        "",
        "ME STARTING",
        f"   SURFFILE  {sfc}",
        f"   PROFFILE  {pfl}",
        f"   SURFDATA  {surface_id}  {year}",
        f"   UAIRDATA  {upper_id}  {year}",
        f"   PROFBASE  {base_elev_m:.1f}  METERS",
    ]
    for i in range(0, len(days), 8):
        chunk = days[i : i + 8]
        re_.append("   DAYRANGE  " + "  ".join(f"{m}/{d}" for m, d in chunk))
    re_ += [
        "ME FINISHED",
        "",
        "OU STARTING",
        f"   POSTFILE  1  ALL  PLOT  {postfile}",
        "OU FINISHED",
        "",
    ]
    return "\n".join(co + so + re_)


def read_postfile(path: Path) -> pd.DataFrame:
    """Hourly concentrations from an AERMOD PLOT-format POSTFILE.

    Columns: x, y, conc (µg/m³), date (YYMMDDHH, hour ending in local standard time).
    """
    rows = []
    with path.open() as fh:
        for line in fh:
            if line.startswith("*") or not line.strip():
                continue
            parts = line.split()
            rows.append((float(parts[0]), float(parts[1]), float(parts[2]), parts[-1]))
    d = pd.DataFrame(rows, columns=["x", "y", "conc", "date"])
    return d
