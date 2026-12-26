"""Fig. X2: where Texas data centers and their engines are, as public records show them.

Located census facilities (version 1) by record source, the 13 TCEQ Title V data center permits
sized by their backup-capacity floor, and the counties of the three ozone nonattainment areas,
on Census Bureau county boundaries (cartographic boundary file, 2023).
Inputs: data/interim/census/facilities_v1.parquet, results/e22/title_v_data_centers.csv,
studies/txdc/config/ozone_2015_serious_counties.csv,
data/raw/census/tiger/cb_2023_us_county_20m.zip.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd
import shapefile
from common import FULL_WIDTH, OKABE_ITO, ROOT, plt, save


def counties() -> list[tuple[str, list[list[tuple[float, float]]]]]:
    with zipfile.ZipFile(ROOT / "data/raw/census/tiger/cb_2023_us_county_20m.zip") as zf:
        parts = {
            ext: io.BytesIO(zf.read(f"cb_2023_us_county_20m.{ext}"))
            for ext in ("shp", "shx", "dbf")
        }
    r = shapefile.Reader(shp=parts["shp"], shx=parts["shx"], dbf=parts["dbf"])
    fields = [f[0] for f in r.fields[1:]]
    out = []
    for sr in r.iterShapeRecords():
        rec = dict(zip(fields, sr.record, strict=True))
        if rec["STATEFP"] != "48":
            continue
        pts, idx = sr.shape.points, [*sr.shape.parts, len(sr.shape.points)]
        rings = [pts[idx[i] : idx[i + 1]] for i in range(len(idx) - 1)]
        out.append((rec["GEOID"], rings))
    return out


def main() -> list[Path]:
    fac = pd.read_parquet(ROOT / "data/interim/census/facilities_v1.parquet").dropna(
        subset=["lat", "lon"]
    )
    tv = pd.read_csv(ROOT / "results/e22/title_v_data_centers.csv")
    oz = pd.read_csv(ROOT / "studies/txdc/config/ozone_2015_serious_counties.csv")
    oz_fips = set(oz["county_geoid"].astype(str).str.zfill(5))
    fig, ax = plt.subplots(figsize=(FULL_WIDTH * 0.62, 4.0))
    for geoid, rings in counties():
        for ring in rings:
            xs, ys = zip(*ring, strict=True)
            if geoid in oz_fips:
                ax.fill(xs, ys, color="#e8e8e8", lw=0)
            ax.plot(xs, ys, color="#c4c4c4", lw=0.25)
    tabs = fac["sources"].str.contains("tabs")
    ax.scatter(
        fac.loc[tabs, "lon"],
        fac.loc[tabs, "lat"],
        s=6,
        color=OKABE_ITO["blue"],
        lw=0,
        label="building registrations (TABS)",
    )
    other = ~tabs
    ax.scatter(
        fac.loc[other, "lon"],
        fac.loc[other, "lat"],
        s=6,
        color=OKABE_ITO["orange"],
        lw=0,
        label="emissions or permit records only",
    )
    t = tv.dropna(subset=["lat", "lon"])
    size = t["backup_mw_floor"].fillna(50.0) / 4
    ax.scatter(
        t["lon"],
        t["lat"],
        s=size,
        facecolor="none",
        edgecolor=OKABE_ITO["vermillion"],
        lw=1.0,
        label="Title V permit (area ∝ backup floor)",
    )
    ax.fill([], [], color="#e8e8e8", label="ozone nonattainment counties")
    ax.set_aspect(1.15)
    ax.set_xlim(-106.8, -93.4)
    ax.set_ylim(25.7, 36.6)
    ax.axis("off")
    ax.legend(loc="lower left", fontsize=6)
    out: list[Path] = save(fig, ROOT, "figx2_census")
    return out


if __name__ == "__main__":
    print(main())
