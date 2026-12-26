"""Rule-specified selection of coincident peak intervals and windows."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from cpalloc.calendars import federal_holidays, nerc_holidays
from cpalloc.errors import DataCompletenessError, RuleSpecError
from cpalloc.rules import CoincidentPeakRule
from cpalloc.timeclock import STEP, local_period_utc_bounds, validate_index


@dataclass(frozen=True)
class PeakWindow:
    """One selected window: ``n_intervals`` consecutive 15-minute intervals."""

    month: int
    start_utc: pd.Timestamp
    n_intervals: int
    value: float
    tie_starts_utc: tuple[pd.Timestamp, ...]

    @property
    def interval_starts(self) -> pd.DatetimeIndex:
        return pd.date_range(self.start_utc, periods=self.n_intervals, freq=STEP)

    @property
    def has_tie(self) -> bool:
        return len(self.tie_starts_utc) > 1


@dataclass(frozen=True)
class PeakSet:
    """Peaks selected under one rule for one billing period."""

    rule_id: str
    period_end_year: int
    local_timezone: str
    intervals_per_window: int
    windows: tuple[PeakWindow, ...]
    dropped_incomplete_windows: int = 0

    @property
    def n_peaks(self) -> int:
        return len(self.windows)

    @property
    def mean_value(self) -> float:
        return float(np.mean([w.value for w in self.windows]))

    def interval_starts(self) -> pd.DatetimeIndex:
        """All interval starts of all windows (repeated if windows overlap)."""
        parts = [w.interval_starts for w in self.windows]
        return parts[0].append(parts[1:]) if parts else pd.DatetimeIndex([], tz="UTC")

    def to_frame(self) -> pd.DataFrame:
        tz = self.local_timezone
        rows = [
            {
                "month": w.month,
                "start_utc": w.start_utc,
                "start_local": w.start_utc.tz_convert(tz),
                "end_local": (w.start_utc + w.n_intervals * STEP).tz_convert(tz),
                "value": w.value,
                "n_tied": len(w.tie_starts_utc),
            }
            for w in self.windows
        ]
        return pd.DataFrame(rows)


def period_local_dates(rule: CoincidentPeakRule, period_end_year: int) -> tuple[date, date]:
    """First and last local calendar day of the billing period ending in ``period_end_year``."""
    bp = rule.billing_period
    if bp.months is not None:
        months = sorted(bp.months)
        if months != list(range(months[0], months[-1] + 1)):
            raise RuleSpecError("a month-list billing period must be contiguous within a year")
        first = date(period_end_year, months[0], 1)
        last_month_end = pd.Timestamp(period_end_year, months[-1], 1) + pd.offsets.MonthEnd(0)
        return first, last_month_end.date()
    assert bp.start_month_day is not None and bp.end_month_day is not None
    sm, sd = (int(x) for x in bp.start_month_day.split("-"))
    em, ed = (int(x) for x in bp.end_month_day.split("-"))
    start_year = period_end_year - 1 if (sm, sd) > (em, ed) else period_end_year
    return date(start_year, sm, sd), date(period_end_year, em, ed)


def candidate_windows(
    system: pd.Series,
    rule: CoincidentPeakRule,
    period_end_year: int,
    *,
    allow_missing: bool = False,
) -> pd.DataFrame:
    """All complete candidate windows of a billing period with their local month and value.

    ``system`` holds the rule's peak quantity (for ERCOT, system demand net of exports and
    wholesale storage load) as average demand per 15-minute interval, indexed by UTC interval
    start. A window's value is the mean of its intervals. Windows are assigned to the local
    month in which they start; under ``straddle_rule: exclude`` a window whose last interval
    lies in another month is discarded. Windows with a missing interval are dropped and counted
    in ``attrs["dropped_incomplete_windows"]``; without ``allow_missing`` any missing interval
    in the period raises.
    """
    utc = validate_index(system.index)
    tz = rule.billing_period.local_timezone
    k = rule.interval.intervals_per_window
    step_min = rule.interval.rolling_step_min
    first, last = period_local_dates(rule, period_end_year)
    lo, hi = local_period_utc_bounds(first, last, tz)

    grid = pd.date_range(lo, hi + (k - 1) * STEP, freq=STEP, inclusive="left", tz="UTC")
    values = pd.Series(system.to_numpy(dtype=float), index=utc).reindex(grid).to_numpy()
    n_missing = int(np.isnan(values).sum())
    if n_missing and not allow_missing:
        raise DataCompletenessError(
            f"{n_missing} of {len(grid)} intervals missing for {rule.rule_id} {period_end_year}"
        )

    starts = grid[: len(grid) - k + 1]
    means = np.lib.stride_tricks.sliding_window_view(values, k).mean(axis=1)
    local_starts = starts.tz_convert(tz)
    in_period = (starts >= lo) & (starts < hi)
    aligned = ((local_starts.hour * 60 + local_starts.minute) % step_min) == 0
    month = local_starts.month.to_numpy()
    candidate = in_period & aligned & np.isin(month, rule.peak_selection.months)
    day_filter = rule.peak_selection.day_filter
    if day_filter is not None:
        candidate &= local_starts.day_of_week.to_numpy() < 5
        calendar = {
            "nerc_non_holiday_weekdays": nerc_holidays,
            "federal_non_holiday_weekdays": federal_holidays,
        }.get(str(day_filter.value))
        if calendar is not None:
            years = range(int(local_starts.year.min()), int(local_starts.year.max()) + 1)
            holidays = set().union(*(calendar(y) for y in years))
            candidate &= ~pd.Index(local_starts.date).isin(sorted(holidays))
    if rule.straddle == "exclude" and k > 1:
        last_month = (starts + (k - 1) * STEP).tz_convert(tz).month.to_numpy()
        candidate &= last_month == month
    complete = ~np.isnan(means)
    keep = candidate & complete
    out = pd.DataFrame(
        {
            "start_utc": starts[keep],
            "month": month[keep],
            "local_date": local_starts.date[keep],
            "value": means[keep],
        }
    )
    out.attrs["dropped_incomplete_windows"] = int((candidate & ~complete).sum())
    return out


def select_peaks(
    system: pd.Series,
    rule: CoincidentPeakRule,
    period_end_year: int,
    *,
    allow_missing: bool = False,
    tie_atol: float = 0.0,
    require_all_months: bool = True,
) -> PeakSet:
    """Select the rule's peak windows from a system demand series.

    Candidate windows are those of :func:`candidate_windows`. In each month the earliest
    maximizer is selected and every window whose value lies within ``tie_atol`` of the maximum
    is recorded as tied. With ``require_all_months=False`` months without complete windows
    (for example the remainder of a billing period still in progress) are skipped.
    """
    cands = candidate_windows(system, rule, period_end_year, allow_missing=allow_missing)
    k = rule.interval.intervals_per_window
    starts = pd.DatetimeIndex(cands["start_utc"])
    means = cands["value"].to_numpy()
    month = cands["month"].to_numpy()
    pos = (
        np.asarray((starts - starts[0]) // STEP, dtype=np.int64)
        if len(starts)
        else np.zeros(0, dtype=np.int64)
    )

    windows: list[PeakWindow] = []
    ps = rule.peak_selection
    if ps.scope == "period":
        assert ps.peaks_per_period is not None
        days = cands["local_date"].to_numpy()
        chosen_p: list[int] = []
        alive = np.ones(len(means), dtype=bool)
        for _ in range(ps.peaks_per_period):
            for c in chosen_p[-1:]:
                alive &= np.abs(pos - pos[c]) >= k
                if ps.one_per_local_day:
                    alive &= days != days[c]
            avail = np.flatnonzero(alive)
            if avail.size == 0:
                raise DataCompletenessError(f"too few eligible windows in {period_end_year}")
            vmax = means[avail].max()
            tied = avail[means[avail] >= vmax - tie_atol]
            pick = int(tied.min())
            chosen_p.append(pick)
            windows.append(
                PeakWindow(
                    month=int(month[pick]),
                    start_utc=starts[pick],
                    n_intervals=k,
                    value=float(means[pick]),
                    tie_starts_utc=tuple(starts[int(i)] for i in tied),
                )
            )
        windows.sort(key=lambda w: w.start_utc)
        return PeakSet(
            rule_id=rule.rule_id,
            period_end_year=period_end_year,
            local_timezone=rule.billing_period.local_timezone,
            intervals_per_window=k,
            windows=tuple(windows),
            dropped_incomplete_windows=int(cands.attrs["dropped_incomplete_windows"]),
        )
    for m in rule.peak_selection.months:
        idx = np.flatnonzero(month == m)
        if idx.size == 0:
            if require_all_months:
                raise DataCompletenessError(
                    f"no complete windows in month {m} of {period_end_year}"
                )
            continue
        chosen: list[int] = []
        for _ in range(rule.peak_selection.peaks_per_month):
            avail = np.array(
                [i for i in idx if all(abs(int(pos[i]) - int(pos[c])) >= k for c in chosen)],
                dtype=int,
            )
            if avail.size == 0:
                raise DataCompletenessError(f"too few non-overlapping windows in month {m}")
            vmax = means[avail].max()
            tied = avail[means[avail] >= vmax - tie_atol]
            pick = int(tied.min())
            chosen.append(pick)
            windows.append(
                PeakWindow(
                    month=int(m),
                    start_utc=starts[pick],
                    n_intervals=k,
                    value=float(means[pick]),
                    tie_starts_utc=tuple(starts[int(i)] for i in tied),
                )
            )
    return PeakSet(
        rule_id=rule.rule_id,
        period_end_year=period_end_year,
        local_timezone=rule.billing_period.local_timezone,
        intervals_per_window=k,
        windows=tuple(windows),
        dropped_incomplete_windows=int(cands.attrs["dropped_incomplete_windows"]),
    )


def peakset_from_starts(
    rule: CoincidentPeakRule,
    period_end_year: int,
    starts_utc: list[pd.Timestamp],
    values: list[float] | None = None,
) -> PeakSet:
    """Build a PeakSet from externally published peak intervals (for example official 4CP)."""
    tz = rule.billing_period.local_timezone
    k = rule.interval.intervals_per_window
    vals = values if values is not None else [float("nan")] * len(starts_utc)
    if len(vals) != len(starts_utc):
        raise ValueError("values and starts must have equal length")
    windows = tuple(
        PeakWindow(
            month=int(s.tz_convert(tz).month),
            start_utc=s.tz_convert("UTC"),
            n_intervals=k,
            value=float(v),
            tie_starts_utc=(s.tz_convert("UTC"),),
        )
        for s, v in zip(starts_utc, vals, strict=True)
    )
    return PeakSet(rule.rule_id, period_end_year, tz, k, windows)
