"""E28 (rings): distribution of hourly maximum NO2 beyond each receptor ring, from AERMOD runs.

Reads the hourly POSTFILEs written by `e28_aermod.py`, keeps the catalog's shortage hours, and
for each configuration, meteorological site and ring distance d reports the median and 90th
percentile of the hourly maximum over receptors at distance >= d, and the share of hours above
188 µg/m3.

AERMOD does not compute concentrations for calm hours (wind speed zero) or hours with missing
meteorology, and writes zero for them. E28's decision counts those hours as non-exceedances;
this script also reports how many event hours they are and the share above 188 µg/m3 among
the hours AERMOD could model.

Usage: python studies/txdc/e28_aermod_rings.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import e28_aermod as e  # noqa: E402

from cpflex.externality import aermod as a  # noqa: E402


def unmodelable(site: str, year: int) -> set[str]:
    """Calm or missing hours (YYMMDDHH, hour ending LST) in the AERMET surface file."""
    sfc = next((e.WORK / "aermod").glob(f"*_{site}{year}/{site}{year}.sfc"))
    out = set()
    for line in sfc.read_text().splitlines()[1:]:
        f = line.split()
        yr, mo, dy, hr = (int(x) for x in (f[0], f[1], f[2], f[4]))
        ws, ustar = float(f[15]), float(f[6])
        if ws <= 0.0 or ws >= 999.0 or ustar <= -9.0:
            out.add(f"{yr % 100:02d}{mo:02d}{dy:02d}{hr:02d}")
    return out


def main() -> None:
    hours = e.event_hours()
    valid_rows = []
    for site in e.SITES:
        for year in e.YEARS:
            ev = set(hours.loc[hours["year"] == year, "date"])
            if not ev:
                continue
            bad = unmodelable(site, year) & ev
            valid_rows.append(
                {"site": site, "year": year, "event_hours": len(ev), "calm_or_missing": len(bad)}
            )
    validity = pd.DataFrame(valid_rows)
    validity.to_csv(e.OUT / "aermod_calm_missing_by_year.csv", index=False)
    bad_by_site = {
        s: set().union(*(unmodelable(s, y) for y in e.YEARS if (hours["year"] == y).any()))
        for s in e.SITES
    }
    rows = []
    valid_share = []
    for cfg in e.CONFIGS:
        _, _, rec = e.geometry(cfg)
        ring = {(round(x, 2), round(y, 2)): r for x, y, r in rec}
        for site in e.SITES:
            maxima: dict[float, list[float]] = {d: [] for d in e.RINGS_M}
            for year in e.YEARS:
                pst = e.WORK / "aermod" / f"{cfg.name}_{site}{year}" / "hourly.pst"
                if not pst.exists():
                    continue
                c = a.read_postfile(pst)
                c = c[c["date"].isin(set(hours.loc[hours["year"] == year, "date"]))]
                r_ = np.array(
                    [
                        ring.get((round(x, 2), round(y, 2)), np.nan)
                        for x, y in zip(c["x"], c["y"], strict=True)
                    ]
                )
                for d in e.RINGS_M:
                    mx = c[r_ >= d].groupby("date")["conc"].max()
                    maxima[d].extend(mx.tolist())
                    if d in (30.0, 75.0, 150.0):
                        ok = mx[~mx.index.isin(bad_by_site[site])]
                        valid_share.append(
                            {
                                "config": cfg.name,
                                "site": site,
                                "year": year,
                                "fence_m": d,
                                "modelable_hours": len(ok),
                                "hours_above": int((ok > e.NAAQS).sum()),
                            }
                        )
            for d, vals in maxima.items():
                v = np.array(vals)
                if v.size == 0:
                    continue
                rows.append(
                    {
                        "config": cfg.name,
                        "site": site,
                        "ring_m": d,
                        "hours": v.size,
                        "median_ug_m3": float(np.median(v)),
                        "p90_ug_m3": float(np.percentile(v, 90)),
                        "share_above": float((v > e.NAAQS).mean()),
                    }
                )
    out = pd.DataFrame(rows)
    out.to_csv(e.OUT / "aermod_ring_quantiles.csv", index=False)
    vs = (
        pd.DataFrame(valid_share)
        .groupby(["config", "site", "fence_m"], as_index=False)[["modelable_hours", "hours_above"]]
        .sum()
    )
    vs["share_above_modelable"] = vs["hours_above"] / vs["modelable_hours"]
    vs.to_csv(e.OUT / "aermod_share_modelable_hours.csv", index=False)
    print(out.to_string(index=False))
    print(validity.groupby("site")[["event_hours", "calm_or_missing"]].sum().to_string())
    print(vs.to_string(index=False))


if __name__ == "__main__":
    main()
