"""E22: TCEQ Title V data center permits, linkage to the census, and backup capacity ratios (H10).

Inputs: statements of basis and draft permits saved by `acquire_tceq_fop.py` for data centers
(DS-32), the census facility table (E20) and CyrusOne's published capacities (PR-12, PR-13).

For each permitted data center the script records the site, county, permit, generator count
(the larger of the narrative count and the permit's unit list) and the engine power-rating floor
stated in the applicability attributes, geocodes the physical location, and links it to census
facilities within 400 m. Backup capacity is bounded below by count times rating floor.

H10 needs permitted backup capacity and site demand capacity for the same sites. Public records
give both only where a company publishes IT capacity for a site whose engines are also public;
the ratio uses facility demand = IT capacity x PUE with PUE in 1.2-1.5 (envelope).

Usage: python studies/txdc/e22_backup_ratios.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from dcatlas import geocode, link
from dcatlas.rawstore import RawStore
from dcatlas.sources import tceq_fop

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "results" / "e22"
SEED = 20261226


def permits() -> pd.DataFrame:
    manifest = [json.loads(x) for x in (RAW / "MANIFEST.jsonl").read_text().splitlines()]
    sobs = sorted(
        {
            r["path"]
            for r in manifest
            if r["path"].endswith("sob.pdf") and "census/tceq_fop/" in r["path"]
        }
    )
    rows = []
    for rel in sobs:
        project = int(Path(rel).name.removesuffix("sob.pdf"))
        sob = tceq_fop.pdf_text((ROOT / rel).read_bytes())
        sop_path = ROOT / rel.replace("sob.pdf", "sop.pdf")
        sop = tceq_fop.pdf_text(sop_path.read_bytes()) if sop_path.exists() else ""
        row = tceq_fop.parse_sob(sob)
        counts = [
            c
            for c in (
                tceq_fop.narrative_generator_count(sob),
                tceq_fop.generator_units(sop) if sop else None,
            )
            if c
        ]
        floors = [f for f in (tceq_fop.rating_floor_kw(sob), tceq_fop.rating_floor_kw(sop)) if f]
        row.update(
            {
                "project": project,
                "generators": max(counts) if counts else None,
                "rating_floor_kw": max(floors) if floors else None,
            }
        )
        rows.append(row)
    d = pd.DataFrame(rows).sort_values("project")
    # A site can have several projects (initial issuance, renewal, revision): keep the latest.
    return d.drop_duplicates("permit_number", keep="last").reset_index(drop=True)


def geocode_permits(d: pd.DataFrame) -> pd.DataFrame:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    rel = "census/geocoder/tceq_fop_batch.csv"
    rows = [
        (str(r.project), str(r.physical_location or ""), str(r.nearest_city or ""), "TX", "")
        for r in d.itertuples()
    ]
    if not (RAW / rel).exists():
        res, raws = geocode.batch(rows)
        store.save(
            raws[0],
            rel,
            url=geocode.BATCH_URL,
            final_url=geocode.BATCH_URL,
            http_status=200,
            content_type="text/csv",
            source_id=geocode.SOURCE_ID,
            request_body=geocode.to_batch_csv(rows),
        )
    res = geocode.parse_result((RAW / rel).read_text())
    res["project"] = res["id"].astype(int)
    out = d.merge(
        res[["project", "match", "lon", "lat", "state_fips", "county_fips"]],
        on="project",
        how="left",
    )
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    d = geocode_permits(permits())
    d["backup_mw_floor"] = d["generators"] * d["rating_floor_kw"] / 1000.0
    fac = pd.read_parquet(INTERIM / "census/facilities_v0.parquet").dropna(subset=["lat", "lon"])
    links: list[tuple[object, float | None]] = []
    for r in d.itertuples():
        if pd.isna(r.lat):
            links.append((None, None))
            continue
        dist = link.haversine_m(
            fac["lat"].to_numpy(), fac["lon"].to_numpy(), float(r.lat), float(r.lon)
        )
        i = int(np.argmin(dist))
        links.append((fac.index[i] if dist[i] <= 400.0 else None, float(dist[i])))
    d["census_facility"] = [a for a, _ in links]
    d["nearest_census_m"] = [b for _, b in links]
    d["owner_stated"] = (
        d["process_description"]
        .fillna("")
        .str.extract(r"^([A-Z][\w&.,' -]{1,60}?) (?:owns|operates|owns and operates)", expand=False)
    )
    keep = [
        "project",
        "permit_number",
        "site_name",
        "owner_stated",
        "physical_location",
        "nearest_city",
        "county",
        "naics_code",
        "generators",
        "rating_floor_kw",
        "backup_mw_floor",
        "match",
        "lat",
        "lon",
        "census_facility",
        "nearest_census_m",
    ]
    d[keep].to_csv(OUT / "title_v_data_centers.csv", index=False)

    # H10: sites with both permitted backup capacity and published demand capacity.
    cy = pd.read_parquet(INTERIM / "census/cyrusone_texas_facilities.parquet")
    both = cy[
        cy["generator_count"].notna()
        & cy["generator_rating_kw"].notna()
        & cy["it_capacity_mw"].notna()
    ].drop_duplicates("it_capacity_mw")
    rows = []
    for _, r in both.iterrows():
        backup = float(r["generator_count"]) * float(r["generator_rating_kw"]) / 1000.0
        pue = rng.uniform(1.2, 1.5, 10000)
        beta = backup / (float(r["it_capacity_mw"]) * pue)
        rows.append(
            {
                "site": r["slug"],
                "backup_mw": backup,
                "it_mw": float(r["it_capacity_mw"]),
                "beta_p05": float(np.percentile(beta, 5)),
                "beta_median": float(np.median(beta)),
                "beta_p95": float(np.percentile(beta, 95)),
            }
        )
    beta = pd.DataFrame(rows)
    beta.to_csv(OUT / "beta_sites_with_both_quantities.csv", index=False)
    n = len(beta)
    decision = {
        "sites_with_both_quantities": n,
        "title_v_data_center_permits": len(d),
        "title_v_with_generator_count": int(d["generators"].notna().sum()),
        "title_v_with_rating_floor": int(d["rating_floor_kw"].notna().sum()),
        "title_v_linked_to_census": int(d["census_facility"].notna().sum()),
        "planned_fleet_fraction_ercot": 118 / 243,
        "decision": "undetermined" if n < 10 else "evaluate",
        "reason": (
            f"public records give both permitted backup and demand capacity for {n} site(s); "
            "a bootstrap bound on a fraction needs a larger sample"
        ),
    }
    pd.Series(decision).to_csv(OUT / "h10_decision.csv", header=["value"])
    print(d[keep].to_string(index=False))
    print(beta.to_string(index=False))
    print(pd.Series(decision).to_string())


if __name__ == "__main__":
    main()
