"""Official ERCOT 4CP calculations available in the acquired archive."""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pandas as pd

from cpalloc.timeclock import local_ending_to_utc_start
from cpflex.data.parse import FourCPCalculation, ParseError, parse_4cp_calculation

__all__ = [
    "candidate_files",
    "choose_final",
    "official_calculations",
    "official_intervals",
    "unpack_archive",
]

TZ = "America/Chicago"
_EXCLUDE = re.compile(r"PRELIMINARY|Comparison|-0\dCP|\d{4}-0\dCP", re.IGNORECASE)
_PREFER = [re.compile(p, re.IGNORECASE) for p in (r"revised|amendment", r"filing|filed", r".")]


def unpack_archive(root: Path) -> Path:
    """Extract the 1996-2020 archive into data/interim once and return its directory."""
    archive = root / "data/raw/ercot/4cp_archive/1996-2020_FourCoincidentPeakCalculations.zip"
    out = root / "data/interim/ercot/4cp_archive"
    if not out.exists():
        out.mkdir(parents=True)
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(out)
    return out


def candidate_files(root: Path) -> list[Path]:
    """Workbooks that may hold a final annual 4CP calculation."""
    arch = unpack_archive(root)
    files = [p for p in arch.rglob("*") if p.suffix.lower() in (".xls", ".xlsx")]
    files += sorted((root / "data/raw/ercot/4cp_np9_83_m").glob("*.zip"))
    return [f for f in files if not _EXCLUDE.search(f.name)]


def choose_final(calcs: list[FourCPCalculation]) -> dict[int, FourCPCalculation]:
    """One calculation per year: revised over filed over other vintages."""
    by_year: dict[int, list[FourCPCalculation]] = {}
    for c in calcs:
        by_year.setdefault(c.year, []).append(c)
    chosen: dict[int, FourCPCalculation] = {}
    for year, group in by_year.items():
        for pat in _PREFER:
            hits = [c for c in group if pat.search(Path(c.path).name)]
            if hits:
                chosen[year] = sorted(hits, key=lambda c: c.path)[-1]
                break
    return chosen


def official_calculations(root: Path) -> tuple[dict[int, FourCPCalculation], list[dict[str, str]]]:
    """Parse all candidate workbooks; return the chosen calculation per year and failures."""
    parsed, failures = [], []
    for f in candidate_files(root):
        try:
            parsed.append(parse_4cp_calculation(f))
        except (ParseError, ValueError, KeyError, zipfile.BadZipFile, OSError) as exc:
            failures.append({"file": f.name, "reason": str(exc)[:200]})
    return choose_final(parsed), failures


def official_intervals(calcs: dict[int, FourCPCalculation]) -> pd.DataFrame:
    """Official 4CP intervals (UTC start) and ERCOT totals for every labelled month."""
    rows = []
    for year, c in sorted(calcs.items()):
        for month in (6, 7, 8, 9):
            end = c.interval_local_ending(month)
            if end is None:
                continue
            rows.append(
                {
                    "year": year,
                    "month": month,
                    "label": c.interval_labels[month],
                    "utc_start": local_ending_to_utc_start(end.date(), f"{end:%H:%M}", TZ),
                    "official_mw": c.ercot_totals_mw[month],
                    "file": Path(c.path).name,
                }
            )
    return pd.DataFrame(rows)
