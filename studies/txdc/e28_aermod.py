"""E28 (refined): AERMOD 1-hour NO2 for simultaneous operation of a campus engine fleet (H13).

Models. EPA's AERMOD (version 26135), AERMET and BPIP-PRIME compiled from source
(`build_aermod.sh`). The build reproduces EPA's reference outputs for the distributed test
cases (`results/e28/aermod_validation.csv`).

Meteorology. AERMET with ISD hourly surface data for Dallas/Fort Worth and San Antonio
International airports and IGRA soundings from Fort Worth and Del Rio, 2015-2023, ADJ_U* for
stable conditions. Surface characteristics at the airports are the AERMET user guide's grassland
values (Tables 3-1, 3-3 and 3-5, average moisture), with Texas winters given autumn values
because snow cover is rare.

Archetype campus. 68 engines of 2,250 kW (the fleet published for a Houston campus, PR-13) in
four rows at 8 m spacing, 10 m from the long wall of a 250 m x 120 m x 15 m data hall. NOx per
engine at the Tier 2 ceiling split (6.23 g/kWh) at full load; exhaust 744.45 K and 8.465 m3/s
(Cat 3516C rating, as in the screening), stack diameter 0.52 m (exit velocity 40 m/s, assumed).
Building downwash from the data hall through BPIP-PRIME. NO2 by ARM2 (ratios 0.5 to 0.9).
Background NO2 is not added, so the results understate total concentrations.

Receptors. Rings around the campus at 30, 75 and 150 m beyond the engine yard and data hall
(candidate property lines) and at 300, 600 and 1,000 m, every 25 m along each ring.

Event hours. Hours of the E25 catalog episodes (PRC below 3,000 MW, 2015-2023) in local
standard time, hour ending. The primary configuration has a 12 m stack, full load, rural
dispersion and the property line at 75 m; sensitivity runs change one element each.

Decision (H13): supported if the share of event hours with a modeled 1-hour NO2 above
188 µg/m3 at some receptor beyond the property line is at least 0.5 under the primary
configuration with both meteorological sites; not supported if below 0.5 at both.

Usage: python studies/txdc/e28_aermod.py
"""

from __future__ import annotations

import gzip
import shutil
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.externality import aermod as a
from cpflex.externality import models as m

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
BIN = ROOT / "build" / "models"
WORK = ROOT / "build" / "aermod_runs"
OUT = ROOT / "results" / "e28"
YEARS = range(2015, 2024)
NAAQS = 188.0
UNITS, RATING_KW = 68, 2250.0
EXHAUST_K, EXHAUST_M3_S = 744.45, 507.9 / 60.0
DIAMETER_M = 0.52
RINGS_M = (30.0, 75.0, 150.0, 300.0, 600.0, 1000.0)

SITES = {
    "DFW": (
        a.Station("03927", 32.897, -97.022, 165.7),
        a.Station("72249", 32.835, -97.2986, 195.2),
        "722590-03927",
        "USM00072249",
        2613539,  # Dallas County, 2020 Census
    ),
    "SAT": (
        a.Station("12921", 29.544, -98.484, 243.6),
        a.Station("72261", 29.3744, -100.9183, 314.0),
        "722530-12921",
        "USM00072261",
        2009324,  # Bexar County, 2020 Census
    ),
}
# Grassland, average moisture (AERMET user guide Tables 3-1, 3-3, 3-5); winter uses autumn values.
SEASONS = [
    a.SurfaceSeason(0.20, 1.0, 0.01),
    a.SurfaceSeason(0.18, 0.4, 0.05),
    a.SurfaceSeason(0.18, 0.8, 0.10),
    a.SurfaceSeason(0.20, 1.0, 0.01),
]


@dataclass(frozen=True)
class Config:
    name: str
    stack_m: float = 12.0
    load: float = 1.0
    urban: bool = False


CONFIGS = (
    Config("primary"),
    Config("stack_6m", stack_m=6.0),
    Config("half_load", load=0.5),
    Config("urban", urban=True),
)


def geometry(cfg: Config) -> tuple[list[a.Stack], list[a.Building], np.ndarray]:
    per_row = UNITS // 4
    nox = m.tier2_ceiling().g_per_kwh["nox"]
    rate = RATING_KW * cfg.load * nox / 3600.0
    flow = EXHAUST_M3_S * (cfg.load if cfg.load < 1 else 1.0)
    temp = EXHAUST_K if cfg.load >= 1 else 700.0
    vel = flow / (np.pi * DIAMETER_M**2 / 4)
    stacks = [
        a.Stack(
            f"G{r * per_row + c + 1:02d}",
            10.0 + c * 8.0,
            -10.0 - r * 8.0,
            cfg.stack_m,
            rate,
            temp,
            vel,
            DIAMETER_M,
        )
        for r in range(4)
        for c in range(per_row)
    ]
    hall = a.Building("HALL", ((0.0, 0.0), (0.0, 120.0), (250.0, 120.0), (250.0, 0.0)), 15.0)
    xs = [s.x for s in stacks] + [0.0, 250.0]
    ys = [s.y for s in stacks] + [0.0, 120.0]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    rec = []
    for d in RINGS_M:
        bx0, bx1, by0, by1 = x0 - d, x1 + d, y0 - d, y1 + d
        perim = 2 * ((bx1 - bx0) + (by1 - by0))
        for t in np.arange(0.0, perim, 25.0):
            if t < bx1 - bx0:
                rec.append((bx0 + t, by0, d))
            elif t < (bx1 - bx0) + (by1 - by0):
                rec.append((bx1, by0 + t - (bx1 - bx0), d))
            elif t < 2 * (bx1 - bx0) + (by1 - by0):
                rec.append((bx1 - (t - (bx1 - bx0) - (by1 - by0)), by1, d))
            else:
                rec.append((bx0, by1 - (t - 2 * (bx1 - bx0) - (by1 - by0)), d))
    return stacks, [hall], np.array(rec)


def run(cmd: list[str], cwd: Path) -> None:
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, timeout=7200)


def aermet(site: str, year: int) -> tuple[Path, Path]:
    sfc_st, ua_st, isd, igra, _ = SITES[site]
    d = WORK / "met" / f"{site}{year}"
    sfc, pfl = d / f"{site}{year}.sfc", d / f"{site}{year}.pfl"
    if sfc.exists() and pfl.exists() and sfc.stat().st_size > 0:
        return sfc, pfl
    d.mkdir(parents=True, exist_ok=True)
    (d / "sfc.ish").write_bytes(gzip.decompress((RAW / f"noaa/isd/{isd}-{year}.gz").read_bytes()))
    (d / "ua.txt").write_text(a.igra_year(RAW / f"noaa/igra2/{igra}-data.txt.zip", [year]))
    (d / "s1.inp").write_text(a.aermet_stage1("sfc.ish", "ua.txt", sfc_st, ua_st, year))
    run([str(BIN / "aermet"), "s1.inp"], d)
    (d / "s2.inp").write_text(a.aermet_stage2(sfc_st, year, SEASONS, sfc.name, pfl.name))
    run([str(BIN / "aermet"), "s2.inp"], d)
    if not sfc.exists() or sfc.stat().st_size == 0:
        raise RuntimeError(f"AERMET produced no output for {site} {year}")
    return sfc, pfl


def bpip(cfg: Config) -> list[str]:
    stacks, buildings, _ = geometry(cfg)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "fort.10").write_text(a.bpip_input(cfg.name, buildings, stacks))
        run([str(BIN / "bpipprm")], t)
        lines: list[str] = a.read_bpip_so((t / "fort.12").read_text())
        return lines


def event_hours() -> pd.DataFrame:
    """Event hours in local standard time (hour ending) from the E25 episodes."""
    ep = pd.read_csv(ROOT / "results/e25/episodes.csv", parse_dates=["start_utc", "end_utc"])
    rows = []
    for e in ep.itertuples():
        t = e.start_utc.floor("h")
        while t < e.end_utc:
            lst = (t - pd.Timedelta(hours=6)).tz_localize(None)
            ending = lst + pd.Timedelta(hours=1)
            rows.append({"episode": e.episode, "lst_end": ending})
            t += pd.Timedelta(hours=1)
    d = pd.DataFrame(rows).drop_duplicates("lst_end")
    hour = d["lst_end"].dt.hour.where(d["lst_end"].dt.hour != 0, 24)
    day = d["lst_end"].where(d["lst_end"].dt.hour != 0, d["lst_end"] - pd.Timedelta(hours=1))
    d["date"] = day.dt.strftime("%y%m%d") + hour.map(lambda h: f"{h:02d}")
    d["year"] = day.dt.year
    d["month"], d["day"] = day.dt.month, day.dt.day
    return d


def aermod_job(args: tuple[str, int, Config, list[str], list[tuple[int, int]]]) -> Path:
    site, year, cfg, bl, days = args
    sfc_st, ua_st, _, _, pop = SITES[site]
    sfc, pfl = aermet(site, year)
    d = WORK / "aermod" / f"{cfg.name}_{site}{year}"
    pst = d / "hourly.pst"
    if pst.exists() and pst.stat().st_size > 0:
        return pst
    d.mkdir(parents=True, exist_ok=True)
    stacks, _, rec = geometry(cfg)
    shutil.copy(sfc, d / sfc.name)
    shutil.copy(pfl, d / pfl.name)
    inp = a.aermod_input(
        f"Archetype campus {cfg.name} {site} {year}",
        stacks,
        bl,
        rec[:, :2],
        sfc.name,
        pfl.name,
        sfc_st.site_id,
        ua_st.site_id,
        year,
        sfc_st.elevation_m,
        days,
        pst.name,
        urban_population=pop if cfg.urban else None,
    )
    (d / "aermod.inp").write_text(inp)
    run([str(BIN / "aermod"), "aermod.inp", "aermod.out"], d)
    return pst


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    hours = event_hours()
    jobs = []
    for cfg in CONFIGS:
        bl = bpip(cfg)
        for site in SITES:
            for year in YEARS:
                h = hours[hours["year"] == year]
                if h.empty:
                    continue
                days = sorted(
                    {(int(mo), int(dd)) for mo, dd in zip(h["month"], h["day"], strict=True)}
                )
                jobs.append((site, year, cfg, bl, days))
    # Meteorology first (shared across configurations), then the dispersion runs.
    for site in SITES:
        for year in YEARS:
            aermet(site, year)
    with ProcessPoolExecutor(max_workers=2) as pool:
        psts = list(pool.map(aermod_job, jobs))
    rows = []
    for (site, year, cfg, _, _), pst in zip(jobs, psts, strict=True):
        conc = a.read_postfile(pst)
        _, _, rec = geometry(cfg)
        ring = {(round(x, 2), round(y, 2)): r for x, y, r in rec}
        conc["ring_m"] = [
            ring.get((round(x, 2), round(y, 2)), np.nan)
            for x, y in zip(conc["x"], conc["y"], strict=True)
        ]
        h = hours[hours["year"] == year]
        conc = conc[conc["date"].isin(set(h["date"]))]
        for fence in (30.0, 75.0, 150.0):
            off = conc[conc["ring_m"] >= fence]
            mx = off.groupby("date")["conc"].max()
            rows.append(
                {
                    "config": cfg.name,
                    "site": site,
                    "year": year,
                    "fence_m": fence,
                    "event_hours": len(mx),
                    "hours_above_naaqs": int((mx > NAAQS).sum()),
                    "max_ug_m3": float(mx.max()) if len(mx) else float("nan"),
                    "median_hourly_max_ug_m3": float(mx.median()) if len(mx) else float("nan"),
                }
            )
    res = pd.DataFrame(rows)
    res.to_csv(OUT / "aermod_event_hours_by_year.csv", index=False)
    agg = (
        res.groupby(["config", "site", "fence_m"])
        .agg(
            event_hours=("event_hours", "sum"),
            hours_above=("hours_above_naaqs", "sum"),
            max_ug_m3=("max_ug_m3", "max"),
        )
        .reset_index()
    )
    agg["share_above"] = agg["hours_above"] / agg["event_hours"]
    agg.to_csv(OUT / "aermod_summary.csv", index=False)
    prim = agg[(agg["config"] == "primary") & (agg["fence_m"] == 75.0)]
    share = prim["share_above"].to_numpy()
    verdict = (
        "supported"
        if (share >= 0.5).all()
        else ("not supported" if (share < 0.5).all() else "sites disagree")
    )
    pd.Series(
        {
            "criterion": "share of event hours with off-property 1-h NO2 > 188 ug/m3 >= 0.5",
            "primary_shares": "; ".join(f"{r.site}={r.share_above:.3f}" for r in prim.itertuples()),
            "decision": verdict,
            "method": "AERMOD 26135 with ARM2 and PRIME downwash; background not added",
        }
    ).to_csv(OUT / "h13_decision_aermod.csv", header=["value"])
    print(agg.to_string(index=False))
    print(verdict)


if __name__ == "__main__":
    main()
