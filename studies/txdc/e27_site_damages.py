"""E27 (part 1): health damages per MWh of backup generation at census sites, by model.

For every located census facility, damages per MWh of engine output are computed from EASIUR
(county, annual and seasonal, ground-level area release; 150 m stack as sensitivity), InMAP
(grid cell, ground layer; low-stack layer as sensitivity) and the EPA benefit-per-ton values
for internal combustion engines in Texas (low, central and high pairings), under the Tier 2
ceiling and AP-42 uncontrolled emission scenarios. Values are reported in 2024 dollars with each
model's native VSL and on a common VSL (EPA's $11.3 million in 2019 dollars, 2025 income).

Usage: python studies/txdc/e27_site_damages.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

from cpflex.externality import models as m
from dcatlas import geocode
from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "results" / "e27"
DOLLAR_YEAR = 2024
COMMON_VSL, COMMON_VSL_YEAR = 11.3, 2019


CITY_CENTERS = {
    "Houston": (29.7604, -95.3698),
    "Dallas": (32.7767, -96.7970),
    "San Antonio": (29.4241, -98.4936),
    "Austin": (30.2672, -97.7431),
    "Chicago Loop": (41.8781, -87.6298),
    "Manhattan": (40.7831, -73.9712),
}


def validate_inmap(cells: pd.DataFrame) -> tuple[dict[str, float], pd.DataFrame]:
    """Check the projection-based cell lookup.

    The archive's centroid latitude and longitude columns do not fall inside their own cells
    under the archive's projection file, so lookups use the projection and the cell bounds.
    The check reports the centroid offsets and confirms that city centers fall in the finest
    (urban) cells of the variable-resolution grid.
    """
    import numpy as np

    xy = np.array(
        [
            m.inmap_xy(a, b)
            for a, b in zip(cells["Centroid_lat"], cells["Centroid_long"], strict=True)
        ]
    )
    dx = xy[:, 0] - (cells["Location_E"] + cells["Location_W"]).to_numpy() / 2
    dy = xy[:, 1] - (cells["Location_N"] + cells["Location_S"]).to_numpy() / 2
    inside = (
        (cells["Location_W"].to_numpy() <= xy[:, 0])
        & (xy[:, 0] < cells["Location_E"].to_numpy())
        & (cells["Location_S"].to_numpy() <= xy[:, 1])
        & (xy[:, 1] < cells["Location_N"].to_numpy())
    )
    rows = []
    for name, (lat, lon) in CITY_CENTERS.items():
        r = m.inmap_cell(cells, lat, lon)
        rows.append(
            {
                "place": name,
                "cell_width_m": float(r["Location_E"] - r["Location_W"]),
                "cell_population": float(r["Population"]),
                "md_pm25_ground": float(r["MD_PM2.5_ground"]),
            }
        )
    stats = {
        "published_centroid_inside_share": float(inside.mean()),
        "published_centroid_offset_rms_km": float(np.sqrt(np.mean(dx**2 + dy**2)) / 1000),
        "grid_min_cell_width_m": float((cells["Location_E"] - cells["Location_W"]).min()),
    }
    return stats, pd.DataFrame(rows)


def fill_counties(fac: pd.DataFrame) -> pd.DataFrame:
    """County FIPS for located facilities that lack one, from the Census coordinates service."""
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    fac = fac.copy()
    for fid, f in fac[fac["county_geoid"].isna()].iterrows():
        rel = f"census/geocoder_coordinates/facility_{fid}.json"
        path = RAW / rel
        if not path.exists():
            url = geocode.county_url(float(f["lat"]), float(f["lon"]))
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
            store.save(
                resp.content,
                rel,
                url=url,
                final_url=resp.url,
                http_status=resp.status_code,
                content_type=resp.headers.get("Content-Type", ""),
                source_id=geocode.SOURCE_ID,
            )
        fac.loc[fid, "county_geoid"] = geocode.parse_county(json.loads(path.read_text()))
    return fac


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cpi = m.read_cpi(RAW / "macro/fred_cpiaucns.csv")
    easiur = m.read_easiur_county(RAW / "damages/easiur_doi_10.23719_1503444/EASIUR-input.zip")
    cells = m.read_inmap_cells(
        RAW / "damages/inmap_isrm_zenodo_3590127/marginal_values_updated_110819.zip"
    )
    bpt = m.read_epa_bpt(
        RAW / "damages/epa_bpt_2024/2025_BPT_PM_results_newHIF.xlsx",
        RAW / "damages/epa_bpt_2024/2025_BPT_O3_results_newHIF.xlsx",
    )
    fac = fill_counties(
        pd.read_parquet(INTERIM / "census/facilities_v0.parquet").dropna(subset=["lat", "lon"])
    )
    scenarios = [m.tier2_ceiling(), m.ap42_uncontrolled()]

    rows = []
    for fid, f in fac.iterrows():
        sites: list[m.SiteDamages] = []
        fips = str(f["county_geoid"])
        for season in ("Annual", *m.SEASONS):
            for release in ("Area", "P150"):
                sites.append(m.easiur_site(easiur, fips, season, release))
        for layer in ("ground", "low"):
            sites.append(m.inmap_site(cells, float(f["lat"]), float(f["lon"]), layer))
        for variant in m.EPA_VARIANTS:
            sites.append(m.epa_site(bpt, variant))
        for s in sites:
            for valuation, conv in (
                ("native", m.native(s, cpi, DOLLAR_YEAR)),
                ("common_vsl", m.harmonize(s, cpi, DOLLAR_YEAR, COMMON_VSL, COMMON_VSL_YEAR)),
            ):
                for sc in scenarios:
                    rows.append(
                        {
                            "facility": fid,
                            "county_geoid": fips,
                            "ozone_area": f["ozone_area"],
                            "company": bool(f["company"]),
                            "model": s.valuation.model,
                            "variant": s.variant,
                            "season": s.season,
                            "valuation": valuation,
                            "scenario": sc.name,
                            "usd_per_mwh": conv.per_mwh(sc),
                            **{f"usd_per_t_{p}": v for p, v in conv.usd_per_t.items()},
                        }
                    )
    table = pd.DataFrame(rows)
    table.to_parquet(INTERIM / "e27_site_damages.parquet", index=False)

    primary = table[
        (table["scenario"] == "tier2_ceiling")
        & (table["season"] == "Annual")
        & table["variant"].isin(["Area", "ground", "central"])
    ]
    summary = (
        primary.groupby(["model", "valuation"])["usd_per_mwh"]
        .describe(percentiles=[0.05, 0.5, 0.95])
        .round(1)
    )
    summary.to_csv(OUT / "damages_per_mwh_summary.csv")
    seasonal = table[
        (table["model"] == "EASIUR")
        & (table["variant"] == "Area")
        & (table["scenario"] == "tier2_ceiling")
        & (table["valuation"] == "native")
        & (table["season"] != "Annual")
    ]
    ratio = seasonal.pivot_table(index="facility", columns="season", values="usd_per_mwh")
    ratio = ratio.join(fac["ozone_area"]).reset_index()
    ratio["summer_to_winter"] = ratio["Summer"] / ratio["Winter"]
    ratio.to_csv(OUT / "easiur_seasonal_by_site.csv", index=False)
    stats, cities = validate_inmap(cells)
    cities.to_csv(OUT / "inmap_city_center_check.csv", index=False)
    print(cities.to_string(index=False))
    val = {
        **stats,
        "inmap_implied_vsl_musd_2011": m.inmap_implied_vsl(cells),
        "easiur_texas_counties": float(easiur.index.str.startswith("48").sum()),
        "located_facilities": float(len(fac)),
    }
    pd.Series(val).to_csv(OUT / "validation.csv", header=["value"])
    print(summary.to_string())
    print(pd.Series(val).to_string())
    print(ratio.groupby(ratio["ozone_area"].fillna("other"))["summer_to_winter"].describe())


if __name__ == "__main__":
    main()
