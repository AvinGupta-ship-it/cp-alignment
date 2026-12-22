from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cpflex.forecast.daily import assert_no_leakage, forecast_available_at
from cpflex.forecast.metrics import (
    brier,
    calibration_slope,
    crps_from_quantiles,
    isotonic_apply,
    isotonic_fit,
    log_score,
)


def test_forecast_release_time_is_0830_eastern():
    t = forecast_available_at(pd.Timestamp("2024-07-15"))
    assert t == pd.Timestamp("2024-07-15 12:30", tz="UTC")
    t = forecast_available_at(pd.Timestamp("2024-01-15"))
    assert t == pd.Timestamp("2024-01-15 13:30", tz="UTC")


def test_leakage_check_rejects_late_information():
    ok = pd.DataFrame(
        {
            "decision_utc": [pd.Timestamp("2024-07-15 14:00", tz="UTC")],
            "running_max_available_at": [pd.Timestamp("2024-07-15 13:45", tz="UTC")],
            "f_available_at": [pd.Timestamp("2024-07-15 12:30", tz="UTC")],
        }
    )
    assert_no_leakage(ok)
    late = ok.assign(f_available_at=pd.Timestamp("2024-07-15 14:30", tz="UTC"))
    with pytest.raises(AssertionError):
        assert_no_leakage(late)


def test_scores_and_calibration():
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 1, 20000)
    y = (rng.uniform(0, 1, 20000) < p).astype(float)
    assert brier(p, y) == pytest.approx(1 / 6, abs=0.01)
    assert log_score(np.full(4, 0.5), np.array([0, 1, 0, 1.0])) == pytest.approx(np.log(2))
    _, slope = calibration_slope(p, y)
    assert slope == pytest.approx(1.0, abs=0.05)
    over = 1 / (1 + np.exp(-3 * np.log(p / (1 - p))))  # overconfident
    _, slope_over = calibration_slope(np.clip(over, 1e-4, 1 - 1e-4), y)
    assert slope_over == pytest.approx(1 / 3, abs=0.03)


def test_isotonic_is_monotone_and_recovers_calibration():
    rng = np.random.default_rng(1)
    p = rng.uniform(0, 1, 5000)
    y = (rng.uniform(0, 1, 5000) < p**2).astype(float)
    knots = isotonic_fit(p, y)
    f = isotonic_apply(knots, np.linspace(0, 1, 50))
    assert np.all(np.diff(f) >= -1e-12)
    assert isotonic_apply(knots, np.array([0.8]))[0] == pytest.approx(0.64, abs=0.08)


def test_crps_of_point_mass_equals_absolute_error():
    qs = np.round(np.arange(0.01, 1.0, 0.01), 2)
    q = np.full((1, len(qs)), 100.0)
    assert crps_from_quantiles(q, np.array([103.0]), qs) == pytest.approx(3.0, rel=0.01)


def _toy_windows() -> pd.DataFrame:
    starts = pd.date_range("2024-07-01 05:00", "2024-07-04 04:45", freq="15min", tz="UTC")
    local = starts.tz_convert("America/Chicago")
    value = 60_000 + 10_000 * np.sin(np.pi * (local.hour.to_numpy() - 4) / 24) ** 2
    value = value + np.where(local.day == 2, 3_000.0, 0.0)
    w = pd.DataFrame(
        {
            "start_utc": starts,
            "value": value,
            "year": local.year,
            "month": local.month,
            "day": local.tz_localize(None).normalize(),
            "hour": local.hour,
        }
    )
    w["is_month_peak"] = False
    w.loc[w["value"].idxmax(), "is_month_peak"] = True
    return w


def _toy_issued(post_hour_local: int) -> pd.DataFrame:
    rows = []
    for issue in pd.date_range("2024-06-30", "2024-07-03", freq="D"):
        post = (issue + pd.Timedelta(hours=post_hour_local)).tz_localize("America/Chicago")
        for target in pd.date_range(issue, periods=3, freq="D"):
            hrs = pd.date_range(target, periods=24, freq="h").tz_localize("America/Chicago")
            rows.append(
                pd.DataFrame(
                    {
                        "issue_day": issue,
                        "target_utc_start": hrs.tz_convert("UTC"),
                        "forecast_mw": 50_000.0 + target.day * 1_000 + hrs.hour,
                        "available_at": post.tz_convert("UTC"),
                    }
                )
            )
    return pd.concat(rows, ignore_index=True)


def test_issued_forecast_day_ahead_sees_forecast_of_operating_day():
    from cpflex.forecast.daily import DAY_AHEAD, daily_table

    t = daily_table(_toy_windows(), pd.DataFrame(), 2, DAY_AHEAD, issued=_toy_issued(14))
    assert_no_leakage(t)
    r = t.set_index("day").loc[pd.Timestamp("2024-07-02")]
    assert r["f_ref"] == 50_000.0 + 2 * 1_000 + 23  # forecast of 2 July issued on 1 July
    assert r["f_peak_hour"] == 23
    assert r["f_available_at"] == pd.Timestamp("2024-07-01 14:00", tz="America/Chicago")


def test_issued_forecast_posted_after_decision_is_rejected():
    from cpflex.forecast.daily import DAY_AHEAD, daily_table

    t = daily_table(_toy_windows(), pd.DataFrame(), 2, DAY_AHEAD, issued=_toy_issued(16))
    with pytest.raises(AssertionError):
        assert_no_leakage(t)
