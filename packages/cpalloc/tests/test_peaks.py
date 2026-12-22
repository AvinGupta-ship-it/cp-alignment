from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
from conftest import TZ, one_month_rule, random_series, utc_grid

from cpalloc import coincident_demand, coincident_demand_range, select_peaks
from cpalloc.errors import DataCompletenessError


def test_4cp_selects_monthly_interval_maxima(rule_4cp):
    idx = utc_grid("2024-06-01", "2024-10-01")
    s = random_series(idx, seed=1)
    peaks = select_peaks(s, rule_4cp, 2024)
    local_month = idx.tz_convert(TZ).month
    for w in peaks.windows:
        assert w.value == pytest.approx(s[local_month == w.month].max())
        assert s[w.start_utc] == w.value
    assert [w.month for w in peaks.windows] == [6, 7, 8, 9]


def test_12cp_uses_rolling_windows(rule_12cp):
    idx = utc_grid("2025-10-01", "2026-10-01 01:00")
    s = pd.Series(1.0, index=idx)
    # Best 30-minute window in January starts at 17:15 local, which is not clock-aligned.
    t = pd.Timestamp("2026-01-15 17:15").tz_localize(TZ).tz_convert("UTC")
    s[t] = 10.0
    s[t + pd.Timedelta(minutes=15)] = 10.0
    s[t - pd.Timedelta(minutes=15)] = 9.0
    peaks = select_peaks(s, rule_12cp, 2026)
    jan = next(w for w in peaks.windows if w.month == 1)
    assert jan.start_utc == t
    assert jan.value == pytest.approx(10.0)
    assert peaks.n_peaks == 12
    assert [w.month for w in peaks.windows] == [10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_ties_select_earliest_and_record_all():
    rule = one_month_rule(month=7, length_min=15)
    idx = utc_grid("2024-07-01", "2024-08-01")
    s = pd.Series(1.0, index=idx)
    a, b = idx[100], idx[2000]
    s[a] = s[b] = 5.0
    peaks = select_peaks(s, rule, 2024)
    w = peaks.windows[0]
    assert w.start_utc == a
    assert w.tie_starts_utc == (a, b)
    load = pd.Series(0.0, index=idx)
    load[b] = 3.0
    assert coincident_demand(load, peaks) == 0.0
    assert coincident_demand_range(load, peaks) == (0.0, 3.0)


def test_missing_data_raises_or_drops():
    rule = one_month_rule(month=7)
    idx = utc_grid("2024-07-01", "2024-08-01 00:15")
    s = random_series(idx, seed=3)
    s.iloc[500] = np.nan
    with pytest.raises(DataCompletenessError):
        select_peaks(s, rule, 2024)
    peaks = select_peaks(s, rule, 2024, allow_missing=True)
    assert peaks.dropped_incomplete_windows == 2


@pytest.mark.parametrize(
    ("straddle", "expected_month_end"), [("month_of_window_start", True), ("exclude", False)]
)
def test_straddle_rule(straddle, expected_month_end):
    rule = one_month_rule(month=7, straddle=straddle)
    idx = utc_grid("2024-07-01", "2024-08-01 00:15")
    s = pd.Series(1.0, index=idx)
    last = pd.Timestamp("2024-07-31 23:45").tz_localize(TZ).tz_convert("UTC")
    s[last] = 50.0
    s[last + pd.Timedelta(minutes=15)] = 50.0
    w = select_peaks(s, rule, 2024).windows[0]
    assert (w.start_utc == last) is expected_month_end


def test_dst_month_window_count(rule_12cp):
    idx = utc_grid("2025-10-01", "2026-10-01 00:15")
    s = random_series(idx, seed=7)
    peaks = select_peaks(s, rule_12cp, 2026)
    nov = next(w for w in peaks.windows if w.month == 11)
    local = idx.tz_convert(TZ)
    nov_vals = s[(local.month == 11)]
    assert len(nov_vals) == 30 * 96 + 4
    assert nov.start_utc.tz_convert(TZ).month == 11


def test_two_peaks_per_month_do_not_overlap():
    rule = one_month_rule(month=7)
    doc = rule.model_dump()
    doc["peak_selection"]["peaks_per_month"] = 2
    from cpalloc import rules

    rule2 = rules.parse(doc)
    idx = utc_grid("2024-07-01", "2024-08-01 00:15")
    s = pd.Series(1.0, index=idx)
    s.iloc[1000:1003] = [9.0, 10.0, 9.0]  # windows starting 1000 and 1001 overlap
    s.iloc[2000:2002] = [6.0, 6.0]  # beats the shoulder window starting at 1002 (mean 5)
    w = select_peaks(s, rule2, 2024).windows
    assert [x.start_utc for x in w] == [idx[1000], idx[2000]] or [x.start_utc for x in w] == [
        idx[1001],
        idx[2000],
    ]
    assert abs(int((w[0].start_utc - w[1].start_utc) / pd.Timedelta(minutes=15))) >= 2
