"""Event catalog: thresholds by date, implied levels and episode construction."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from cpflex.emergency import catalog as c


def test_thresholds_by_date() -> None:
    assert c.thresholds_on(date(2019, 8, 13)).eea1 == 2300.0
    assert c.thresholds_on(date(2021, 2, 15)).eea3 == 1430.0
    assert c.thresholds_on(date(2023, 9, 6)).eea2 == 1750.0
    assert c.thresholds_on(date(2023, 11, 1)).eea1 == 2500.0
    assert c.implied_level(2200.0, date(2019, 8, 13)) == 1
    assert c.implied_level(2200.0, date(2024, 1, 16)) == 1
    assert c.implied_level(2400.0, date(2019, 8, 13)) == 0
    assert c.implied_level(1700.0, date(2023, 9, 6)) == 2
    assert c.implied_level(1450.0, date(2021, 2, 15)) == 1 + 1
    assert c.implied_level(900.0, date(2015, 1, 1)) == 3


def test_episodes_merge_and_minutes() -> None:
    t = pd.date_range("2023-09-07 00:00", periods=48, freq="5min", tz="UTC")
    prc = np.full(48, 5000.0)
    prc[10:14] = 2800.0  # 20 minutes below the Watch level
    prc[20:22] = 1900.0  # 10 minutes, below EEA1 (2,300) but not EEA2 (1,750)
    prc[40:42] = 2900.0
    df = pd.DataFrame({"utc": t, "prc_mw": prc})
    ep = c.episodes(df, merge_gap="60min")
    assert len(ep) == 2  # runs at 10-13 and 20-21 merge; 40-41 is more than 60 min later
    first = ep.iloc[0]
    assert first["minutes_below_watch"] == 30.0
    assert first["minutes_below_eea1"] == 10.0
    assert first["implied_level"] == 1
    assert first["min_prc_mw"] == 1900.0
    ep2 = c.episodes(df, merge_gap="10min")
    assert len(ep2) == 3


def test_clean_prc() -> None:
    t = pd.date_range("2016-07-07", periods=6, freq="5min", tz="UTC")
    df = pd.DataFrame({"utc": t, "prc_mw": [6000.0, 6100.0, 810.0, 6050.0, 0.0, 5900.0]})
    clean, removed = c.clean_prc(df)
    assert removed == 2 and clean["prc_mw"].min() == 5900.0
    # A sustained decline is kept.
    df2 = pd.DataFrame({"utc": t, "prc_mw": [6000.0, 4000.0, 2500.0, 2200.0, 2400.0, 3500.0]})
    assert c.clean_prc(df2)[1] == 0
