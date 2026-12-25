"""Acquire TABS project registrations for the census (Component J, DS-30).

Search rows are retrieved for keyword queries on project and facility names and for the owner
names of the known population (CyrusOne, EXTENSION_MANUAL.md §1.6). Detail pages are then
retrieved for every row whose name mentions a data center and for every known-population row.

Usage: python studies/txdc/acquire_tabs.py [--details]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from dcatlas.rawstore import RawStore
from dcatlas.sources import tabs

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"

KEYWORD_QUERIES: dict[str, dict[str, str]] = {
    "name_data_center": {"ProjectName": "data center"},
    "name_datacenter": {"ProjectName": "datacenter"},
    "name_data_centre": {"ProjectName": "data centre"},
    "name_data_hall": {"ProjectName": "data hall"},
    "name_colocation": {"ProjectName": "colocation"},
    "name_hyperscale": {"ProjectName": "hyperscale"},
    "facility_data_center": {"FacilityName": "data center"},
    "facility_datacenter": {"FacilityName": "datacenter"},
}
KNOWN_POPULATION_QUERIES: dict[str, dict[str, str]] = {
    "owner_cyrusone": {"OwnerName": "CyrusOne"},
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--details", action="store_true", help="also fetch detail pages")
    args = parser.parse_args()
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    s = tabs.session()
    lookups = tabs.fetch_lookups(s, store)
    frames = []
    for label, filters in {**KEYWORD_QUERIES, **KNOWN_POPULATION_QUERIES}.items():
        rows = tabs.decode_rows(tabs.search(s, filters, store=store, label=label), lookups)
        df = pd.DataFrame(rows)
        df["query"] = label
        frames.append(df)
        print(f"{label}: {len(df)} rows")
    hits = pd.concat(frames, ignore_index=True)
    INTERIM.mkdir(parents=True, exist_ok=True)
    hits.to_parquet(INTERIM / "tabs_search.parquet", index=False)
    known = hits["query"].str.startswith("owner_")
    named = hits.apply(
        lambda r: tabs.mentions_data_center(r["project_name"], r["facility_name"]), axis=1
    )
    numbers = sorted(set(hits.loc[known | named, "project_number"]))
    print(f"unique projects: {hits['project_number'].nunique()}; detail targets: {len(numbers)}")
    if args.details:
        rows = list(tabs.fetch_projects(s, numbers, store=store))
        pd.DataFrame(rows).to_parquet(INTERIM / "tabs_projects.parquet", index=False)
        print(f"detail pages parsed: {len(rows)}")


if __name__ == "__main__":
    main()
