"""TCEQ Point Source Emissions Inventory, site-level annual summaries (DS-33).

TCEQ publishes site-wide routine emissions (tons per year) for every site that met the reporting
requirements of 30 TAC §101.10, one worksheet per reporting year, with the regulated entity
number (RN), company, site, county, location, coordinates and SIC code. Sites that report are
mainly major or otherwise large sources, so the inventory covers a subset of data centers.
"""

from __future__ import annotations

import io
import re
from collections.abc import Iterable

import pandas as pd

__all__ = ["SOURCE_ID", "URL", "candidates", "normalize", "read_workbook"]

URL = "https://www.tceq.texas.gov/downloads/air-quality/point-source/2010-2023-state-sum.xlsx"
SOURCE_ID = "DS-33"

COLUMNS = {
    "RN": "rn",
    "ACCOUNT": "account",
    "COMPANY": "company",
    "SITE": "site",
    "COUNTY": "county",
    "REGION": "region",
    "LOCATION": "location",
    "NEAR CITY": "near_city",
    "ZIP": "zip",
    "LATITUDE": "latitude",
    "LONGITUDE": "longitude",
    "SIC": "sic",
    "SIC DESCRIPTION": "sic_description",
    "REPORTING YEAR": "year",
    "CO TPY": "co_tpy",
    "NOX TPY": "nox_tpy",
    "Pb TPY": "pb_tpy",
    "PM TPY": "pm_tpy",
    "PM10 TPY": "pm10_tpy",
    "PM2.5 TPY": "pm25_tpy",
    "SO2 TPY": "so2_tpy",
    "VOC TPY": "voc_tpy",
}

DATA_PROCESSING_SIC = {7374, 7375, 7376, 7379}
"""SIC 737x: computer processing, information retrieval, facilities management and related."""

NAME_PATTERN = re.compile(
    r"data\s*-?\s*cent(?:er|re)|datacenter|colocation|hyperscale|cyrus\s*one|server\s+farm",
    re.IGNORECASE,
)


def read_workbook(content: bytes) -> pd.DataFrame:
    """All reporting-year sheets stacked, with snake-case columns."""
    book = pd.ExcelFile(io.BytesIO(content), engine="calamine")
    frames = []
    for sheet in book.sheet_names:
        if not re.fullmatch(r"\d{4}", sheet):
            continue
        df = pd.read_excel(book, sheet_name=sheet)
        frames.append(normalize(df))
    return pd.concat(frames, ignore_index=True)


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in ("RN", "SITE", "SIC", "REPORTING YEAR") if c not in df.columns]
    if missing:
        raise ValueError(f"unexpected worksheet layout; missing {missing}")
    out = df.rename(columns=COLUMNS)[
        [c for c in COLUMNS.values() if c in df.rename(columns=COLUMNS)]
    ]
    out["sic"] = pd.to_numeric(out["sic"], errors="coerce").astype("Int64")
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    for c in out.columns:
        if c.endswith("_tpy"):
            out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def candidates(df: pd.DataFrame, extra_patterns: Iterable[str] = ()) -> pd.DataFrame:
    """Site-years whose SIC is data processing (737x) or whose company or site name matches."""
    pattern = NAME_PATTERN
    extra = list(extra_patterns)
    if extra:
        pattern = re.compile(NAME_PATTERN.pattern + "|" + "|".join(extra), re.IGNORECASE)
    names = (df["company"].fillna("") + " | " + df["site"].fillna("")).str.contains(pattern)
    sic = df["sic"].isin(DATA_PROCESSING_SIC).fillna(False)
    out = df[names | sic].copy()
    out["match_sic"] = sic[names | sic].to_numpy()
    out["match_name"] = names[names | sic].to_numpy()
    return out
