"""Build census version 0: geocode, cluster and summarize records from all acquired sources
(Component J, E20).

Sources: TDLR TABS registrations classified as data centers or owned by the known-population
company; TCEQ emissions inventory and EPA ICIS-Air data center candidates. County membership in
the 2015 ozone Serious areas follows register entry LL-31.

Usage: python studies/txdc/build_census.py
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from dcatlas import geocode, link
from dcatlas.rawstore import RawStore
from dcatlas.sources import tabs

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"
RESULTS = ROOT / "results" / "e20"
CONFIG = Path(__file__).resolve().parent / "config"
RADIUS_M = 400.0
COMPANY = re.compile(r"cyrus\s*one", re.IGNORECASE)


def split_tabs_address(address: str, city: str | None) -> tuple[str, str, str]:
    """Street, city and ZIP from a TABS location address of the form 'STREET City, TX ZIP'."""
    zip_m = re.search(r"(\d{5})(?:-\d{4})?\s*$", address)
    zip5 = zip_m.group(1) if zip_m else ""
    head = address.split(",")[0].strip()
    if city and head.upper().endswith(city.upper()):
        return head[: -len(city)].strip(), city, zip5
    return head, city or "", zip5


def tabs_records() -> pd.DataFrame:
    det = pd.read_parquet(INTERIM / "tabs_projects.parquet")
    srch = pd.read_parquet(INTERIM / "tabs_search.parquet").drop_duplicates("project_number")
    det = det.merge(srch[["project_number", "city"]], on="project_number", how="left")
    company = det["owner_name"].fillna("").str.contains(COMPANY)
    dc = det.apply(
        lambda r: tabs.mentions_data_center(
            r["project_name"], r["facility_name"], r["scope_of_work"]
        ),
        axis=1,
    )
    det = det[company | dc].copy()
    parts = det.apply(lambda r: split_tabs_address(r["location_address"], r["city"]), axis=1)
    det[["street", "city", "zip"]] = pd.DataFrame(parts.tolist(), index=det.index)
    return pd.DataFrame(
        {
            "source": "tabs",
            "record_id": det["project_number"],
            "name": det["project_name"],
            "entity": det["owner_name"],
            "street": det["street"],
            "city": det["city"],
            "zip": det["zip"],
            "lat": float("nan"),
            "lon": float("nan"),
            "company_record": company[det.index],
        }
    )


def psei_records() -> pd.DataFrame:
    p = pd.read_parquet(INTERIM / "tceq_psei_candidates.parquet").sort_values("year")
    p = p.drop_duplicates("rn", keep="last")
    return pd.DataFrame(
        {
            "source": "tceq_psei",
            "record_id": p["rn"],
            "name": p["site"],
            "entity": p["company"],
            "street": p["location"],
            "city": p["near_city"],
            "zip": p["zip"].astype(str),
            "lat": p["latitude"].astype(float),
            "lon": p["longitude"].astype(float),
            "company_record": (p["company"] + " " + p["site"]).str.contains(COMPANY),
        }
    )


def icis_records() -> pd.DataFrame:
    i = pd.read_parquet(INTERIM / "icis_air_candidates.parquet")
    return pd.DataFrame(
        {
            "source": "icis_air",
            "record_id": i["PGM_SYS_ID"],
            "name": i["FACILITY_NAME"],
            "entity": i["FACILITY_NAME"],
            "street": i["STREET_ADDRESS"],
            "city": i["CITY"],
            "zip": i["ZIP_CODE"].fillna(""),
            "lat": float("nan"),
            "lon": float("nan"),
            "company_record": i["FACILITY_NAME"].fillna("").str.contains(COMPANY),
        }
    )


def main() -> None:
    rec = pd.concat([tabs_records(), psei_records(), icis_records()], ignore_index=True)
    rec["uid"] = rec["source"] + ":" + rec["record_id"].astype(str)
    need = rec[rec["lat"].isna()]
    rows = [
        (u, s or "", c or "", "TX", z or "")
        for u, s, c, z in zip(need["uid"], need["street"], need["city"], need["zip"], strict=True)
    ]
    geo, raws = geocode.batch(rows)
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    for k, body in enumerate(raws):
        store.save(
            body,
            f"census/geocode/census_v0_batch{k}.csv",
            url=geocode.BATCH_URL,
            final_url=geocode.BATCH_URL,
            http_status=200,
            content_type="text/csv",
            source_id=geocode.SOURCE_ID,
        )
    geo = geo.set_index("id")
    m = rec["uid"].isin(geo.index)
    rec.loc[m, "lat"] = geo.loc[rec.loc[m, "uid"], "lat"].to_numpy()
    rec.loc[m, "lon"] = geo.loc[rec.loc[m, "uid"], "lon"].to_numpy()
    rec["geocode_match"] = rec["uid"].map(geo["match"]).fillna("source_coordinates")
    rec["county_geoid"] = rec["uid"].map(geo["county_geoid"])
    rec["street_norm"] = rec["street"].map(link.normalize_street)
    rec["facility"] = link.cluster(rec, radius_m=RADIUS_M)
    # county for records with source coordinates only: take the county of a geocoded record in the
    # same facility when one exists
    fac_county = rec.dropna(subset=["county_geoid"]).groupby("facility")["county_geoid"].first()
    rec["county_geoid"] = rec["county_geoid"].fillna(rec["facility"].map(fac_county))
    ozone = pd.read_csv(CONFIG / "ozone_2015_serious_counties.csv", dtype=str)
    rec["ozone_area"] = rec["county_geoid"].map(ozone.set_index("county_geoid")["area"])
    INTERIM.mkdir(parents=True, exist_ok=True)
    rec.to_parquet(INTERIM / "records_v0.parquet", index=False)

    fac = rec.groupby("facility").agg(
        records=("uid", "size"),
        sources=("source", lambda s: "+".join(sorted(set(s)))),
        company=("company_record", "any"),
        county_geoid=("county_geoid", "first"),
        ozone_area=("ozone_area", "first"),
        lat=("lat", "mean"),
        lon=("lon", "mean"),
        name=("name", "first"),
    )
    fac.to_parquet(INTERIM / "facilities_v0.parquet")
    RESULTS.mkdir(parents=True, exist_ok=True)
    geostat = rec[rec["geocode_match"] != "source_coordinates"]["geocode_match"].value_counts()
    summary = {
        "records": len(rec),
        "records_geocoded_match": int(geostat.get("Match", 0)),
        "records_geocode_attempted": int(geostat.sum()),
        "facilities": len(fac),
        "facilities_located": int(fac["lat"].notna().sum()),
        "facilities_company": int(fac["company"].sum()),
        "facilities_in_ozone_serious_areas": int(fac["ozone_area"].notna().sum()),
    }
    pd.Series(summary).to_csv(RESULTS / "census_v0_summary.csv", header=["value"])
    fac["sources"].value_counts().to_csv(
        RESULTS / "census_v0_source_overlap.csv", header=["facilities"]
    )
    fac.groupby("ozone_area", dropna=False).size().to_csv(
        RESULTS / "census_v0_ozone_areas.csv", header=["facilities"]
    )
    print(pd.Series(summary).to_string())
    print(fac["sources"].value_counts().to_string())
    print(fac.groupby("ozone_area", dropna=False).size().to_string())


if __name__ == "__main__":
    main()
