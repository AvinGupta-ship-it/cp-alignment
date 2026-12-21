"""Time conventions.

Internal convention: every demand series is indexed by the UTC start of a 15-minute
interval. Month membership and clock alignment are evaluated in the rule's local prevailing
time (America/Chicago for ERCOT), so that daylight-saving transitions produce 92 and 100
intervals on the transition days rather than shifted or duplicated labels.

ERCOT publications label intervals by local *ending* time (for example "17:45" is the
interval 17:30-17:45). :func:`local_ending_to_utc_start` converts such labels.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from cpalloc.errors import DataCompletenessError
from cpalloc.units import INTERVAL_MIN

STEP = pd.Timedelta(minutes=INTERVAL_MIN)


def validate_index(index: pd.Index) -> pd.DatetimeIndex:
    """Return the index as a DatetimeIndex after checking the internal convention."""
    if not isinstance(index, pd.DatetimeIndex):
        raise DataCompletenessError("series must have a DatetimeIndex")
    if index.tz is None:
        raise DataCompletenessError("series index must be timezone-aware (UTC interval starts)")
    if not index.is_monotonic_increasing or not index.is_unique:
        raise DataCompletenessError("series index must be strictly increasing")
    utc = index.tz_convert("UTC")
    if ((utc.minute % INTERVAL_MIN) != 0).any() or (utc.second != 0).any():
        raise DataCompletenessError("interval starts must fall on 15-minute boundaries")
    return utc


def to_local(index: pd.DatetimeIndex, tz: str) -> pd.DatetimeIndex:
    """Convert UTC interval starts to local prevailing time."""
    return index.tz_convert(tz)


def intervals_in_local_day(day: date, tz: str) -> int:
    """Number of 15-minute intervals in a local calendar day (92, 96 or 100)."""
    start = pd.Timestamp(day).tz_localize(tz)
    end = (pd.Timestamp(day) + pd.Timedelta(days=1)).tz_localize(tz)
    return int((end - start) / STEP)


def local_period_utc_bounds(
    start_local: date, end_local_inclusive: date, tz: str
) -> tuple[pd.Timestamp, pd.Timestamp]:
    """UTC bounds [start, stop) covering local days start..end inclusive."""
    lo = pd.Timestamp(start_local).tz_localize(tz).tz_convert("UTC")
    hi = (
        (pd.Timestamp(end_local_inclusive) + pd.Timedelta(days=1)).tz_localize(tz).tz_convert("UTC")
    )
    return lo, hi


def local_ending_to_utc_start(
    local_day: date | pd.Timestamp,
    ending_label: str,
    tz: str,
    *,
    dst_repeated_hour_is_second: bool | None = None,
) -> pd.Timestamp:
    """Convert an ERCOT local interval-ending label to the UTC interval start.

    ``ending_label`` has the form ``"HH:MM"`` with ``"24:00"`` allowed. In the repeated hour
    of the autumn transition the label is ambiguous; pass ``dst_repeated_hour_is_second`` to
    resolve it, otherwise an error is raised.
    """
    hh, mm = (int(x) for x in ending_label.strip().split(":"))
    naive_end = pd.Timestamp(local_day).normalize() + pd.Timedelta(hours=hh, minutes=mm)
    naive_start = naive_end - STEP
    ambiguous: str | bool = (
        "raise" if dst_repeated_hour_is_second is None else not dst_repeated_hour_is_second
    )
    try:
        local = naive_start.tz_localize(tz, ambiguous=ambiguous, nonexistent="raise")
    except ValueError as exc:
        raise DataCompletenessError(
            f"local label {local_day} {ending_label} is ambiguous or nonexistent in {tz}"
        ) from exc
    return local.tz_convert("UTC")


def utc_start_to_local_ending(ts: pd.Timestamp, tz: str) -> str:
    """Format a UTC interval start as the local interval-ending label used by ERCOT."""
    end = (ts + STEP).tz_convert(tz)
    return f"{end:%Y-%m-%d %H:%M}"
