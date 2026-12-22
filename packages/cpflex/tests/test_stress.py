from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpflex.events.stress import (
    ZONES,
    _top_share_flag,
    load_weighted_temperature,
    window_percentile,
)


def test_top_share_flag_is_one_percent_per_year():
    idx = pd.date_range(
        "2023-01-01 06:00", "2025-01-01 06:00", freq="15min", tz="UTC", inclusive="left"
    )
    s = pd.Series(np.random.default_rng(0).normal(size=len(idx)), index=idx)
    flag = _top_share_flag(s)
    share = flag.groupby(idx.tz_convert("America/Chicago").year).mean()
    assert np.allclose(share.to_numpy(), 0.01, atol=1e-3)


def test_window_percentile():
    month = pd.Series(np.arange(100.0))
    assert window_percentile(month, 99.0) == pytest.approx(1.0)
    assert window_percentile(month, 0.0) == pytest.approx(100.0)
    assert np.isnan(window_percentile(month, float("nan")))


def test_load_weighted_temperature_uses_load_shares():
    idx = pd.date_range("2024-07-01", periods=48, freq="h", tz="UTC")
    native = pd.DataFrame({z: (3.0 if z == "COAST" else 1.0) for z in ZONES}, index=idx)
    temps = pd.DataFrame({z: (40.0 if z == "COAST" else 30.0) for z in ZONES}, index=idx)
    lw = load_weighted_temperature(temps, native)
    expected = (3 * 40.0 + 7 * 30.0) / 10.0
    assert np.allclose(lw.to_numpy(), expected)
    temps.loc[idx[0], "COAST"] = np.nan  # 30 % of weight missing: below the 90 % coverage rule
    assert np.isnan(load_weighted_temperature(temps, native).iloc[0])


def test_emergency_flag_marks_local_windows():
    from cpflex.events.stress import emergency_flag

    idx = pd.date_range("2023-08-26 00:00", "2023-08-28 00:00", freq="15min", tz="UTC")
    periods = pd.DataFrame(
        {"date": ["2023-08-26"], "start_local": ["15:00"], "end_local": ["21:00"]}
    )
    f = emergency_flag(idx, periods)
    local = idx.tz_convert("America/Chicago")
    sel = (local.day == 26) & (local.hour >= 15) & (local.hour < 21)
    assert f.sum() == 24 and f[sel].all()
    whole = pd.DataFrame({"date": ["2023-08-27"], "start_local": ["00:00"], "end_local": ["24:00"]})
    assert emergency_flag(idx, whole).sum() == int((local.day == 27).sum())
