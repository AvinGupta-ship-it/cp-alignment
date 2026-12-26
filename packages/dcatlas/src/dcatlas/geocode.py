"""U.S. Census Bureau batch geocoder (DS-43): coordinates and county for street addresses.

Requests go to the public batch endpoint with the current benchmark and vintage; each response
row carries the match status, match type, matched address, coordinates and census geographies
(state and county FIPS codes, tract, block).
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable

import pandas as pd
import requests

__all__ = [
    "BATCH_URL",
    "SOURCE_ID",
    "batch",
    "county_url",
    "parse_county",
    "parse_result",
    "to_batch_csv",
]

BATCH_URL = "https://geocoding.geo.census.gov/geocoder/geographies/addressbatch"
SOURCE_ID = "DS-43"
RESULT_COLUMNS = [
    "id",
    "input_address",
    "match",
    "match_type",
    "matched_address",
    "lonlat",
    "tiger_line_id",
    "side",
    "state_fips",
    "county_fips",
    "tract",
    "block",
]
MAX_BATCH = 9000


def to_batch_csv(rows: Iterable[tuple[str, str, str, str, str]]) -> str:
    """Unique id, street, city, state, ZIP rows in the geocoder's input format (no header)."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow(row)
    return buf.getvalue()


def parse_result(text: str) -> pd.DataFrame:
    """Parse the geocoder's CSV response into typed columns."""
    records = []
    for row in csv.reader(io.StringIO(text)):
        if not row:
            continue
        row = (row + [""] * len(RESULT_COLUMNS))[: len(RESULT_COLUMNS)]
        records.append(dict(zip(RESULT_COLUMNS, row, strict=True)))
    df = pd.DataFrame(records, columns=RESULT_COLUMNS)
    lonlat = df["lonlat"].str.split(",", n=1, expand=True)
    df["lon"] = pd.to_numeric(lonlat[0], errors="coerce") if 0 in lonlat else float("nan")
    df["lat"] = pd.to_numeric(lonlat[1], errors="coerce") if 1 in lonlat else float("nan")
    geoid = df["state_fips"].str.zfill(2) + df["county_fips"].str.zfill(3)
    df["county_geoid"] = geoid.where(df["county_fips"] != "", None).astype(object)
    return df.drop(columns=["lonlat"])


def batch(
    rows: list[tuple[str, str, str, str, str]], s: requests.Session | None = None
) -> tuple[pd.DataFrame, list[bytes]]:
    """Geocode ``rows`` in chunks; returns parsed results and the raw response bodies."""
    s = s or requests.Session()
    frames, raws = [], []
    for start in range(0, len(rows), MAX_BATCH):
        chunk = to_batch_csv(rows[start : start + MAX_BATCH])
        resp = s.post(
            BATCH_URL,
            files={"addressFile": ("addresses.csv", chunk, "text/csv")},
            data={"benchmark": "Public_AR_Current", "vintage": "Current_Current"},
            timeout=600,
        )
        resp.raise_for_status()
        raws.append(resp.content)
        frames.append(parse_result(resp.text))
    return pd.concat(frames, ignore_index=True), raws


COORDINATES_URL = "https://geocoding.geo.census.gov/geocoder/geographies/coordinates"


def county_url(lat: float, lon: float) -> str:
    return (
        f"{COORDINATES_URL}?x={lon}&y={lat}&benchmark=Public_AR_Current"
        "&vintage=Current_Current&layers=Counties&format=json"
    )


def parse_county(payload: dict[str, object]) -> str | None:
    """Five-digit county FIPS code from a coordinates response, or None outside any county."""
    try:
        result = payload["result"]
        counties = result["geographies"]["Counties"]  # type: ignore[index]
        return str(counties[0]["GEOID"]) if counties else None
    except (KeyError, IndexError, TypeError):
        return None
