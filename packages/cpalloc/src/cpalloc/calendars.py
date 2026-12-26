"""Day calendars used by peak-selection day filters.

NERC holidays are New Year's Day, Memorial Day (last Monday of May), Independence Day, Labor Day
(first Monday of September), Thanksgiving (fourth Thursday of November) and Christmas Day. A
fixed-date holiday falling on a Sunday is observed on the following Monday; one falling on a
Saturday has no substitute day.

United States federal holidays (5 U.S.C. 6103) are New Year's Day, Birthday of Martin Luther King
Jr. (third Monday of January), Washington's Birthday (third Monday of February), Memorial Day,
Juneteenth (19 June, from 2021), Independence Day, Labor Day, Columbus Day (second Monday of
October), Veterans Day (11 November), Thanksgiving and Christmas Day. A fixed-date holiday
falling on a Saturday is observed on the preceding Friday and one falling on a Sunday on the
following Monday.
"""

from __future__ import annotations

from datetime import date, timedelta

__all__ = ["federal_holidays", "nerc_holidays"]


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    last = nxt - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def nerc_holidays(year: int) -> frozenset[date]:
    """The six NERC holidays of ``year`` with Sunday-to-Monday observance."""
    fixed = [date(year, 1, 1), date(year, 7, 4), date(year, 12, 25)]
    observed = [d + timedelta(days=1) if d.weekday() == 6 else d for d in fixed]
    floating = [
        _last_weekday(year, 5, 0),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 11, 3, 4),
    ]
    return frozenset(observed + floating)


def federal_holidays(year: int) -> frozenset[date]:
    """Observed United States federal holidays of ``year``."""
    fixed = [date(year, 1, 1), date(year, 7, 4), date(year, 11, 11), date(year, 12, 25)]
    if year >= 2021:
        fixed.append(date(year, 6, 19))

    def observe(d: date) -> date:
        if d.weekday() == 5:
            return d - timedelta(days=1)
        if d.weekday() == 6:
            return d + timedelta(days=1)
        return d

    floating = [
        _nth_weekday(year, 1, 0, 3),
        _nth_weekday(year, 2, 0, 3),
        _last_weekday(year, 5, 0),
        _nth_weekday(year, 9, 0, 1),
        _nth_weekday(year, 10, 0, 2),
        _nth_weekday(year, 11, 3, 4),
    ]
    observed = [observe(d) for d in fixed]
    # New Year's Day falling on a Saturday is observed on 31 December of the prior year.
    nxt = date(year + 1, 1, 1)
    if nxt.weekday() == 5:
        observed.append(date(year, 12, 31))
    return frozenset(d for d in observed + floating if d.year == year)
