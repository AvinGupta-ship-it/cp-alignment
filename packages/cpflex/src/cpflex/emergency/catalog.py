"""Emergency and near-emergency event catalog from physical responsive capability (Component L).

ERCOT declares Energy Emergency Alerts on physical responsive capability (PRC) thresholds that
have changed over time. The catalog defines episodes as maximal runs of SCED intervals with PRC
below an analysis threshold (3,000 MW, the Watch trigger since November 2023), merges runs
separated by short gaps, and labels each episode with the deepest EEA level implied by the
thresholds in force on its date. Implied levels are a reconstruction from reserves; declared
levels come from ERCOT records and are compared in validation.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date

import pandas as pd

__all__ = [
    "THRESHOLDS",
    "Thresholds",
    "WATCH_MW",
    "clean_prc",
    "episodes",
    "implied_level",
    "read_prc_workbook",
    "thresholds_on",
]


@dataclass(frozen=True)
class Thresholds:
    start: date
    eea1: float
    eea2: float
    eea3: float
    source: str


THRESHOLDS: tuple[Thresholds, ...] = (
    Thresholds(
        date(2011, 1, 1),
        2300.0,
        1750.0,
        1000.0,
        "ERCOT, use of Energy Emergency Alerts (June 2019)",
    ),
    Thresholds(
        date(2020, 1, 1),
        2300.0,
        1750.0,
        1430.0,
        "NPRR968: EEA3 trigger set to the 1,430 MW most severe single contingency",
    ),
    Thresholds(
        date(2023, 11, 1),
        2500.0,
        2000.0,
        1500.0,
        "NPRR1176 and NOGRR252 (approved 12 October 2023, effective 1 November 2023)",
    ),
)
WATCH_MW = 3000.0


def thresholds_on(day: date) -> Thresholds:
    current = THRESHOLDS[0]
    for t in THRESHOLDS:
        if day >= t.start:
            current = t
    return current


def implied_level(min_prc: float, day: date) -> int:
    """0 at or above the EEA1 trigger, otherwise the deepest level whose trigger is crossed."""
    t = thresholds_on(day)
    if min_prc < t.eea3:
        return 3
    if min_prc < t.eea2:
        return 2
    if min_prc < t.eea1:
        return 1
    return 0


def read_prc_workbook(content: bytes) -> pd.DataFrame:
    """PRC and system lambda by SCED run from one annual NP6-792-ER workbook.

    SCED timestamps are Central Prevailing Time; the repeated-hour flag resolves the fall-back
    hour. Returns columns ``utc`` (tz-aware), ``prc_mw`` and ``system_lambda``.
    """
    book = pd.ExcelFile(io.BytesIO(content), engine="calamine")
    frames = []
    for sheet in book.sheet_names:
        head = pd.read_excel(book, sheet_name=sheet, header=None, nrows=15)
        rows = [
            i for i in range(len(head)) if "SCED Timestamp" in head.iloc[i].astype(str).tolist()
        ]
        if not rows:
            continue
        d = pd.read_excel(book, sheet_name=sheet, header=rows[0])
        if "PRC" not in d.columns:
            continue
        d = d[["SCED Timestamp", "Repeated Hour Flag", "System Lamda", "PRC"]].dropna(
            subset=["SCED Timestamp", "PRC"]
        )
        frames.append(d)
    if not frames:
        return pd.DataFrame(columns=["utc", "prc_mw", "system_lambda"])
    d = pd.concat(frames, ignore_index=True)
    local = pd.to_datetime(d["SCED Timestamp"])
    repeated = d["Repeated Hour Flag"].astype(str).str.upper().eq("Y")
    ambiguous = (~repeated).to_numpy()  # True selects the first (daylight) occurrence
    utc = local.dt.tz_localize(
        "America/Chicago", ambiguous=ambiguous, nonexistent="shift_forward"
    ).dt.tz_convert("UTC")
    out = pd.DataFrame(
        {
            "utc": utc,
            "prc_mw": pd.to_numeric(d["PRC"], errors="coerce"),
            "system_lambda": pd.to_numeric(d["System Lamda"], errors="coerce"),
        }
    )
    return out.dropna(subset=["prc_mw"]).sort_values("utc").reset_index(drop=True)


def clean_prc(prc: pd.DataFrame, isolated_drop_mw: float = 3000.0) -> tuple[pd.DataFrame, int]:
    """Remove non-physical PRC records.

    Drops records with PRC at or below zero (they appear around clock changes and in corrupted
    rows) and single-run dips that lie more than ``isolated_drop_mw`` below both neighboring
    runs, which no physical event produces within five minutes and recovers from in the next
    run. Returns the cleaned frame and the number of records removed.
    """
    d = prc.sort_values("utc").reset_index(drop=True)
    bad = d["prc_mw"] <= 0
    prev, nxt = d["prc_mw"].shift(1), d["prc_mw"].shift(-1)
    bad |= (prev - d["prc_mw"] > isolated_drop_mw) & (nxt - d["prc_mw"] > isolated_drop_mw)
    return d[~bad].reset_index(drop=True), int(bad.sum())


def episodes(
    prc: pd.DataFrame, threshold_mw: float = WATCH_MW, merge_gap: str = "60min"
) -> pd.DataFrame:
    """Episodes of PRC below ``threshold_mw``.

    ``prc`` has columns ``utc`` and ``prc_mw`` at SCED resolution. Runs of intervals below the
    threshold are joined when the gap between them is at most ``merge_gap``. Each episode
    reports its first and last low interval, duration (from the first low interval to five
    minutes after the last), minimum PRC with its time, minutes below each EEA trigger in
    force, and the implied level.
    """
    low = prc[prc["prc_mw"] < threshold_mw].sort_values("utc")
    if low.empty:
        return pd.DataFrame()
    gap = pd.Timedelta(merge_gap)
    new = low["utc"].diff().gt(gap) | low["utc"].diff().isna()
    low = low.assign(episode=new.cumsum())
    rows = []
    for k, g in low.groupby("episode"):
        start, end = g["utc"].iloc[0], g["utc"].iloc[-1]
        day = start.tz_convert("America/Chicago").date()
        t = thresholds_on(day)
        window = prc[(prc["utc"] >= start) & (prc["utc"] <= end)]
        steps = window["utc"].diff().shift(-1).dt.total_seconds().div(60).clip(upper=5).fillna(5)
        i = g["prc_mw"].idxmin()
        rows.append(
            {
                "episode": int(k),
                "start_utc": start,
                "end_utc": end + pd.Timedelta(minutes=5),
                "local_date": day.isoformat(),
                "duration_h": (end - start).total_seconds() / 3600 + 5 / 60,
                "min_prc_mw": float(g["prc_mw"].min()),
                "min_prc_utc": g.loc[i, "utc"],
                "minutes_below_watch": float(steps[window["prc_mw"] < threshold_mw].sum()),
                "minutes_below_eea1": float(steps[window["prc_mw"] < t.eea1].sum()),
                "minutes_below_eea2": float(steps[window["prc_mw"] < t.eea2].sum()),
                "minutes_below_eea3": float(steps[window["prc_mw"] < t.eea3].sum()),
                "implied_level": implied_level(float(g["prc_mw"].min()), day),
                "eea1_mw": t.eea1,
                "eea2_mw": t.eea2,
                "eea3_mw": t.eea3,
            }
        )
    return pd.DataFrame(rows)
