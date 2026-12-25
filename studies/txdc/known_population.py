"""Place-level coverage of the known population (CyrusOne's Texas pages) by each record source.

This is the preliminary, place-level version of E21: a page counts as found by a source when the
source holds a record attributed to the company at the page's city or county. Site-level matching
by geocoded address replaces it once addresses for every page are established.

Usage: python studies/txdc/known_population.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim" / "census"
RESULTS = ROOT / "results" / "e21"

PLACES: dict[str, tuple[str, str]] = {
    "allen-texas": ("city", "Allen"),
    "austin-texas": ("city", "Austin"),
    "bosque-county-tx": ("county", "Bosque"),
    "carrollton-texas": ("city", "Carrollton"),
    "freestone-county-texas": ("county", "Freestone"),
    "houston-tx": ("city", "Houston"),
    "lewisville-texas": ("city", "Lewisville"),
    "medina-county": ("county", "Medina"),
    "richardson-texas": ("city", "Richardson"),
    "san-antonio-texas-sat1": ("city", "San Antonio"),
    "san-antonio-sat2-sat4": ("city", "San Antonio"),
    "san-antonio-sat5-sat6": ("city", "San Antonio"),
    "sulphur-springs-texas": ("city", "Sulphur Springs"),
}
"""Place stated in each page's title. Pages that repeat another page's content are omitted
(san-antonio-sat2-sat3 and san-antonio-tx-sat4 duplicate san-antonio-sat2-sat4)."""


def _company_rows(df: pd.DataFrame, *cols: str) -> pd.DataFrame:
    text = df[list(cols)].fillna("").agg(" ".join, axis=1)
    return df[text.str.contains(r"cyrus\s*one", case=False, regex=True)]


def found(kind: str, place: str, rows: pd.DataFrame, city_col: str, county_col: str) -> bool:
    if rows.empty:
        return False
    if kind == "county":
        return bool(rows[county_col].fillna("").str.contains(place, case=False).any())
    return bool(rows[city_col].fillna("").str.contains(rf"\b{place}\b", case=False).any())


def main() -> None:
    tabs = _company_rows(pd.read_parquet(INTERIM / "tabs_projects.parquet"), "owner_name")
    psei = _company_rows(
        pd.read_parquet(INTERIM / "tceq_psei_candidates.parquet"), "company", "site"
    )
    icis = _company_rows(pd.read_parquet(INTERIM / "icis_air_candidates.parquet"), "FACILITY_NAME")
    rows = []
    for slug, (kind, place) in PLACES.items():
        rows.append(
            {
                "slug": slug,
                "place": place,
                "tabs": found(kind, place, tabs, "location_address", "county"),
                "tceq_psei": found(kind, place, psei, "near_city", "county"),
                "icis_air": found(kind, place, icis, "CITY", "COUNTY_NAME"),
            }
        )
    out = pd.DataFrame(rows)
    out["any_source"] = out[["tabs", "tceq_psei", "icis_air"]].any(axis=1)
    RESULTS.mkdir(parents=True, exist_ok=True)
    out.to_csv(RESULTS / "known_population_place_level.csv", index=False)
    n = len(out)
    print(out.to_string(index=False))
    for col in ("tabs", "tceq_psei", "icis_air", "any_source"):
        print(f"{col}: {int(out[col].sum())}/{n}")


if __name__ == "__main__":
    main()
