"""Acquire surface and upper-air meteorology for AERMET (DS-42).

Surface: NOAA Integrated Surface Database (ISD) fixed-width hourly files for Dallas/Fort Worth
International (USAF 722590, WBAN 03927) and San Antonio International (722530, 12921),
2015-2024. Upper air: IGRA version 2 period-of-record soundings for Fort Worth (USM00072249) and
Del Rio (USM00072261), the nearest upper-air stations to the two surface sites.

Usage: python studies/txdc/acquire_met.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
ISD = "https://www.ncei.noaa.gov/pub/data/noaa/{year}/{station}-{year}.gz"
IGRA = (
    "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/"
    "{station}-data.txt.zip"
)
SURFACE = ("722590-03927", "722530-12921")
UPPER = ("USM00072249", "USM00072261")
YEARS = range(2015, 2025)


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = "curl/8.5"
    jobs = [(ISD.format(year=y, station=s), f"noaa/isd/{s}-{y}.gz") for s in SURFACE for y in YEARS]
    jobs += [(IGRA.format(station=s), f"noaa/igra2/{s}-data.txt.zip") for s in UPPER]
    for url, rel in jobs:
        if (RAW / rel).exists():
            continue
        resp = session.get(url, timeout=900)
        resp.raise_for_status()
        rec = store.save(
            resp.content,
            rel,
            url=url,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id="DS-42",
        )
        print(rec.path, rec.bytes)


if __name__ == "__main__":
    main()
