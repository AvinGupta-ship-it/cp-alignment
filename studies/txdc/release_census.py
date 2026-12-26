"""Write the public census table (version 1) for deposit with the data descriptor (M4).

Fields: facility identifier, name as recorded in the source with the most specific name, record
sources joined by "+", number of linked records, county FIPS code, ozone nonattainment area,
latitude and longitude (rounded to four decimals), and whether the facility belongs to the
company-published known population. Only entity-level fields are released.

Located facilities without a county code from the geocoder receive one by point-in-polygon
lookup in the Census Bureau's 2023 county boundaries (DS-43), and the ozone area follows from the
county.

With ``--bundle DIR`` it also writes the deposit bundle (CSV, Parquet, GeoJSON, the permit table,
a data dictionary and the coverage report) to DIR.

Usage: python studies/txdc/release_census.py [--bundle DIR] [--from-results]
"""

from __future__ import annotations

import argparse
import io
import json
import shutil
import zipfile
from pathlib import Path

import pandas as pd
import shapefile
from matplotlib.path import Path as Polygon

ROOT = Path(__file__).resolve().parents[2]


def texas_counties() -> list[tuple[str, list[Polygon]]]:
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
        out.append(
            (str(rec["GEOID"]), [Polygon(pts[idx[i] : idx[i + 1]]) for i in range(len(idx) - 1)])
        )
    return out


def fill_counties(out: pd.DataFrame) -> pd.DataFrame:
    need = out["county_fips"].isna() & out["lat"].notna()
    if not need.any():
        return out
    polys = texas_counties()
    ozone = pd.read_csv(
        ROOT / "studies/txdc/config/ozone_2015_serious_counties.csv", dtype={"county_geoid": str}
    ).set_index("county_geoid")["area"]
    for i in out.index[need]:
        pt = (float(out.loc[i, "lon"]), float(out.loc[i, "lat"]))
        hit = next((g for g, rings in polys if any(r.contains_point(pt) for r in rings)), None)
        if hit is not None:
            out.loc[i, "county_fips"] = hit
            out.loc[i, "ozone_area"] = ozone.get(hit, out.loc[i, "ozone_area"])
    return out


def build() -> pd.DataFrame:
    f = pd.read_parquet(ROOT / "data/interim/census/facilities_v1.parquet").reset_index(drop=True)
    out = pd.DataFrame(
        {
            "facility_id": [f"TXDC-{i:04d}" for i in range(1, len(f) + 1)],
            "name": f["name"].astype(str).str.strip(),
            "sources": f["sources"],
            "records": f["records"].astype(int),
            "county_fips": f["county_geoid"],
            "ozone_area": f["ozone_area"],
            "lat": f["lat"].round(4),
            "lon": f["lon"].round(4),
            "known_population": f["company"].fillna(False).astype(bool),
        }
    )
    out = fill_counties(out)
    path = ROOT / "results/e20/census_v1_facilities.csv"
    out.to_csv(path, index=False)
    print(path, len(out), int(out["lat"].notna().sum()))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", type=Path)
    ap.add_argument(
        "--from-results",
        action="store_true",
        help="bundle the released table in results/e20 instead of rebuilding it",
    )
    args = ap.parse_args()
    if args.from_results:
        out = pd.read_csv(
            ROOT / "results/e20/census_v1_facilities.csv", dtype={"county_fips": "string"}
        )
    else:
        out = build()
    if args.bundle:
        bundle(out, args.bundle)


DICTIONARY = """# Texas data center inventory 1.0.0: data dictionary

## census_v1_facilities (CSV, Parquet, GeoJSON)

| Field | Type | Description |
|---|---|---|
| facility_id | string | Stable identifier within this version (TXDC-0001 ...) |
| name | string | Facility or project name as recorded in the most specific linked source |
| sources | string | Record systems holding the facility, joined by "+" (see below) |
| records | integer | Number of source records linked into the facility |
| county_fips | string | Five-digit county FIPS code |
| ozone_area | string | 2015 ozone nonattainment area, if any |
| lat, lon | float | Coordinates (NAD83), rounded to four decimals |
| known_population | boolean | Part of the company-published known population used for validation |

Source codes: tabs (Texas Architectural Barriers registrations), tceq_psei (TCEQ point-source
emissions inventory), icis_air (EPA ICIS-Air), tceq_title_v (TCEQ federal operating permits).

## title_v_data_centers (CSV)

| Field | Description |
|---|---|
| project, permit_number | TCEQ public-notice project number and federal operating permit number |
| site_name, owner_stated | Site name; owner when the statement of basis names one |
| physical_location, nearest_city, county | As stated in the statement of basis |
| naics_code | Industry code as stated |
| generators | Larger of the narrative count and the count of generator units in the draft permit |
| rating_floor_kw | Largest engine power-rating threshold in the applicability attributes |
| backup_mw_floor | generators x rating_floor_kw / 1000 (a lower bound on permitted capacity) |
| match, lat, lon | Census geocoder status and coordinates |
| census_facility, nearest_census_m | Linked facility (version 0 index) within 400 m and distance |

Derived data are released under CC BY 4.0. Source records remain subject to their publishers'
terms. Only entity-level fields are included.
"""


def bundle(out: pd.DataFrame, target: Path) -> None:
    target.mkdir(parents=True, exist_ok=True)
    out.to_csv(target / "census_v1_facilities.csv", index=False)
    out.to_parquet(target / "census_v1_facilities.parquet", index=False)
    feats = []
    for r in out.dropna(subset=["lat", "lon"]).itertuples():
        props = {
            k: (None if pd.isna(v) else v)
            for k, v in r._asdict().items()
            if k not in {"Index", "lat", "lon"}
        }
        feats.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
            }
        )
    (target / "census_v1_facilities.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, default=str)
    )
    shutil.copy(ROOT / "results/e22/title_v_data_centers.csv", target)
    (target / "DATA_DICTIONARY.md").write_text(DICTIONARY)
    rec = pd.read_csv(ROOT / "results/e21/recall_v1.csv")
    mse = pd.read_csv(ROOT / "results/e21/mse_v1.csv")
    h9 = pd.read_csv(ROOT / "results/e21/h9_decision.csv", index_col=0).iloc[:, 0]
    (target / "COVERAGE.md").write_text(
        "# Coverage report\n\n"
        "Recall on the known population (place level, Clopper-Pearson 95 %):\n\n"
        + rec.to_markdown(index=False)
        + "\n\nMultiple-systems estimates (log-linear, bootstrap 95 %):\n\n"
        + mse.to_markdown(index=False)
        + f"\n\nPrespecified decision (H9): {h9['decision']}; the dataset is a "
        f"{h9['consequence']}.\n"
    )
    print(target, sorted(p.name for p in target.iterdir()))


if __name__ == "__main__":
    main()
