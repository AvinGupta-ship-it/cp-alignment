"""Season-scoped peak selection, day filters and calendars (PJM summer 5CP form)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from cpalloc import rules
from cpalloc.calendars import federal_holidays, nerc_holidays
from cpalloc.errors import RuleSpecError
from cpalloc.peaks import select_peaks

RULE = rules.load_cp(rules.bundled("pjm_5cp_summer.yaml"))


def _series(year: int, rng: np.random.Generator) -> pd.Series:
    idx = pd.date_range(f"{year}-05-31", f"{year}-10-02", freq="15min", tz="UTC")
    hourly = rng.uniform(80_000, 150_000, len(idx) // 4 + 1)
    return pd.Series(np.repeat(hourly, 4)[: len(idx)], index=idx)


def test_calendars_known_dates() -> None:
    assert date(2026, 7, 3) in federal_holidays(2026)
    assert date(2026, 7, 3) not in nerc_holidays(2026)
    assert date(2021, 7, 5) in nerc_holidays(2021) and date(2021, 7, 5) in federal_holidays(2021)
    assert date(2024, 6, 19) in federal_holidays(2024) and date(
        2020, 6, 19
    ) not in federal_holidays(2020)
    assert date(2025, 9, 1) in nerc_holidays(2025)
    assert date(2021, 12, 31) in federal_holidays(2021)
    assert len(nerc_holidays(2030)) == 6


@given(st.integers(min_value=0, max_value=2**32 - 1), st.sampled_from([2022, 2023, 2024, 2025]))
def test_period_selection_properties(seed: int, year: int) -> None:
    rng = np.random.default_rng(seed)
    s = _series(year, rng)
    ps = select_peaks(s, RULE, year)
    assert ps.n_peaks == RULE.n_peaks == 5
    local = [w.start_utc.tz_convert("America/New_York") for w in ps.windows]
    days = [t.date() for t in local]
    assert len(set(days)) == 5
    assert all(t.weekday() < 5 and t.month in (6, 7, 8, 9) for t in local)
    assert not set(days) & federal_holidays(year)
    # the selection is the top five of eligible daily maxima
    lt = s.tz_convert("America/New_York")
    hourly = lt[lt.index.minute == 0]
    summer = hourly[(hourly.index.month >= 6) & (hourly.index.month <= 9)]
    elig = summer[
        (summer.index.day_of_week < 5) & ~np.isin(summer.index.date, list(federal_holidays(year)))
    ]
    top = elig.groupby(elig.index.date).max().nlargest(5)
    assert sorted(days) == sorted(top.index)
    assert sorted(w.value for w in ps.windows) == pytest.approx(sorted(top.to_numpy()))


def test_schema_requires_period_count() -> None:
    doc = RULE.model_dump()
    doc["peak_selection"]["peaks_per_period"] = None
    with pytest.raises(RuleSpecError):
        rules.parse(doc)
    doc = RULE.model_dump()
    doc["peak_selection"]["day_filter"]["value"] = "fridays"
    with pytest.raises(RuleSpecError):
        rules.parse(doc)
