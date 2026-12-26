"""Parsers for official ERCOT 4CP calculations and PUCT wholesale transmission matrices.

Parsers return values exactly as published, together with the location they were read
from, and perform no reconciliation; reconciliation is the job of validation code.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

__all__ = [
    "FourCPCalculation",
    "ParseError",
    "RateMatrix",
    "parse_4cp_calculation",
    "parse_rate_matrix",
]

MONTHS = {"june": 6, "july": 7, "august": 8, "september": 9}
_INTERVAL_RE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})")
_TITLE_RE = re.compile(r"(\d{4})\s+(?:Four Coincident|4CP)", re.IGNORECASE)


class ParseError(ValueError):
    """A workbook does not have the expected structure."""


@dataclass(frozen=True)
class FourCPCalculation:
    """One published 4CP calculation workbook."""

    path: str
    year: int
    interval_labels: dict[int, str | None]
    ercot_totals_mw: dict[int, float]
    ercot_average_mw: float
    dsp: pd.DataFrame = field(repr=False)

    def interval_local_ending(self, month: int) -> pd.Timestamp | None:
        """Published interval label as a naive local timestamp of the interval end."""
        label = self.interval_labels.get(month)
        if label is None:
            return None
        m = _INTERVAL_RE.search(label)
        if m is None:
            return None
        mo, dd, yy, hh, mi = (int(g) for g in m.groups())
        return pd.Timestamp(yy, mo, dd) + pd.Timedelta(hours=hh, minutes=mi)


def _engine(path: Path) -> str:
    """Explicit workbook reader. NP9-83-M files are xlsx workbooks served with a .zip name."""
    return "xlrd" if path.suffix.lower() == ".xls" else "openpyxl"


def _cell(v: object) -> str:
    return "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()


def _read_first_sheet(path: Path) -> pd.DataFrame:
    xl = pd.ExcelFile(path, engine=_engine(path))
    sheet = next(
        (s for s in xl.sheet_names if re.search(r"CP CALC|FOUR CP", s, re.IGNORECASE)),
        xl.sheet_names[0],
    )
    return pd.read_excel(xl, sheet_name=sheet, header=None)


def parse_4cp_calculation(path: str | Path) -> FourCPCalculation:
    """Parse an ERCOT 4CP calculation workbook (archive 2004-2020 layout and NP9-83-M)."""
    p = Path(path)
    df = _read_first_sheet(p)
    year = None
    for v in df.iloc[:3, :3].to_numpy().ravel():
        title = _TITLE_RE.search(_cell(v))
        if title:
            year = int(title.group(1))
            break
    if year is None:
        raise ParseError(f"{p.name}: no title with a year")

    header_row = None
    month_cols: dict[int, int] = {}
    for i in range(min(15, len(df))):
        cols = {}
        for j, v in enumerate(df.iloc[i].tolist()):
            key = _cell(v).split("\n")[0].strip().lower()
            if key in MONTHS:
                cols[MONTHS[key]] = j
        if len(cols) == 4:
            header_row, month_cols = i, cols
            break
    if header_row is None:
        raise ParseError(f"{p.name}: no header row with June-September columns")
    header = [_cell(v) for v in df.iloc[header_row].tolist()]
    avg_col = next((j for j, h in enumerate(header) if h.lower().startswith("average")), None)
    if avg_col is None:
        raise ParseError(f"{p.name}: no average column")
    labels: dict[int, str | None] = {}
    for month, col in month_cols.items():
        found = _INTERVAL_RE.search(header[col])
        labels[month] = found.group(0) if found else None

    total_row = None
    for i in range(header_row + 1, len(df)):
        if any(re.fullmatch(r"total\*?", _cell(v), re.IGNORECASE) for v in df.iloc[i, :3]):
            total_row = i
            break
    if total_row is None:
        # Some vintages leave the total row unlabeled: identifier columns empty, months numeric.
        for i in range(header_row + 1, len(df)):
            ids_empty = all(_cell(v) == "" for v in df.iloc[i, :3])
            months_numeric = all(
                pd.notna(pd.to_numeric(df.iloc[i, c], errors="coerce")) for c in month_cols.values()
            )
            if ids_empty and months_numeric:
                total_row = i
                break
    if total_row is None:
        raise ParseError(f"{p.name}: no total row")

    body = df.iloc[header_row + 1 : total_row]
    vals = body[[month_cols[m] for m in (6, 7, 8, 9)]].apply(pd.to_numeric, errors="coerce")
    keep = vals.notna().all(axis=1)
    dsp = pd.DataFrame(
        {
            "tdsp_code": body.loc[keep, 0].map(_cell),
            "name": body.loc[keep, 1].map(_cell),
            "duns": body.loc[keep, 2].map(_cell),
            **{f"m{m}": vals.loc[keep, month_cols[m]].astype(float) for m in (6, 7, 8, 9)},
            "average_published": pd.to_numeric(body.loc[keep, avg_col]).astype(float),
        }
    ).reset_index(drop=True)
    totals = {m: float(df.iloc[total_row, c]) for m, c in month_cols.items()}
    return FourCPCalculation(
        path=str(p),
        year=year,
        interval_labels=labels,
        ercot_totals_mw=totals,
        ercot_average_mw=float(df.iloc[total_row, avg_col]),
        dsp=dsp,
    )


@dataclass(frozen=True)
class RateMatrix:
    """Parameters sheet of a PUCT wholesale transmission rate matrix."""

    path: str
    measurement_year: int
    tsp: pd.DataFrame = field(repr=False)
    total_tcos_usd: float
    total_access_fee_usd_per_kw_yr: float
    total_dsp_4cp_kw: float
    postage_stamp_usd_per_kw_yr: float


def _first_number(values: list[object]) -> float:
    for v in values:
        x = pd.to_numeric(v, errors="coerce")
        if pd.notna(x):
            return float(x)
    raise ParseError("no numeric value in row")


def parse_rate_matrix(path: str | Path) -> RateMatrix:
    """Parse the Parameters sheet: TCOS, source docket, access fee and DSP 4CP by entity."""
    p = Path(path)
    df = pd.read_excel(p, sheet_name="Parameters", header=None, engine=_engine(p))
    hdr = next(i for i in range(len(df)) if any(_cell(v) == "TCOS" for v in df.iloc[i].tolist()))
    header = [_cell(v) for v in df.iloc[hdr].tolist()]
    above = [_cell(v) for v in df.iloc[hdr - 1].tolist()]
    c_tcos = header.index("TCOS")
    c_fee = next(j for j, h in enumerate(header) if h.startswith("Access Fee"))
    c_dkt = next(j for j, h in enumerate(header) if h.startswith("Docket"))
    c_4cp = next(j for j, h in enumerate(header) if "4CP" in h)
    c_name = next(j for j, h in enumerate(header) if h.startswith("Transmission Owners"))
    c_code = next(j for j, h in enumerate(header) if h.startswith("TDSP Code"))
    year = int(above[c_4cp])
    rows = []
    total = None
    for i in range(hdr + 1, len(df)):
        name = _cell(df.iloc[i, c_name])
        if not name:
            continue
        if name.upper() == "TOTAL":
            total = i
            break
        rows.append(
            {
                "entity": name,
                "abbrev": _cell(df.iloc[i, c_name + 1]),
                "tcos_usd": pd.to_numeric(df.iloc[i, c_tcos], errors="coerce"),
                "source_docket": _cell(df.iloc[i, c_dkt]),
                "access_fee_usd_per_kw_yr": pd.to_numeric(df.iloc[i, c_fee], errors="coerce"),
                "dsp_4cp_kw": pd.to_numeric(df.iloc[i, c_4cp], errors="coerce"),
                "tdsp_codes": _cell(df.iloc[i, c_code]),
            }
        )
    if total is None:
        raise ParseError(f"{p.name}: no TOTAL row")
    stamp_row = next(
        i for i in range(total, len(df)) if "Postage Stamp" in _cell(df.iloc[i, c_name])
    )
    return RateMatrix(
        path=str(p),
        measurement_year=year,
        tsp=pd.DataFrame(rows),
        total_tcos_usd=float(df.iloc[total, c_tcos]),
        total_access_fee_usd_per_kw_yr=float(df.iloc[total, c_fee]),
        total_dsp_4cp_kw=float(df.iloc[total, c_4cp]),
        postage_stamp_usd_per_kw_yr=_first_number(df.iloc[stamp_row, c_name + 1 :].tolist()),
    )
