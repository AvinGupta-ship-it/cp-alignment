"""Write data assets for the documentation site from released result files.

Writes ``docs/site/pages/assets/census.geojson`` (census version 1, located facilities only)
and ``docs/site/pages/assets/census_summary.json`` (counts by source and ozone area).

Usage: python tools/docs_assets.py
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "site" / "pages" / "assets"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(ROOT / "results/e20/census_v1_facilities.csv", dtype={"county_fips": str})
    located = df.dropna(subset=["lat", "lon"])
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(r.lon), float(r.lat)]},
            "properties": {
                "id": r.facility_id,
                "name": r.name,
                "sources": r.sources,
                "records": int(r.records),
                "county_fips": r.county_fips if isinstance(r.county_fips, str) else "",
                "ozone_area": r.ozone_area if isinstance(r.ozone_area, str) else "",
                "known_population": bool(r.known_population),
            },
        }
        for r in located.itertuples()
    ]
    (OUT / "census.geojson").write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features},
            separators=(",", ":"),
            allow_nan=False,
        )
    )
    sources = df["sources"].str.split("+").explode().value_counts().to_dict()
    summary = {
        "facilities": len(df),
        "located": len(located),
        "records": int(df["records"].sum()),
        "by_source": {k: int(v) for k, v in sources.items()},
        "by_ozone_area": {
            k: int(v) for k, v in df["ozone_area"].fillna("none").value_counts().items()
        },
    }
    (OUT / "census_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(summary)


if __name__ == "__main__":
    main()
