"""Public information sets for operating decisions (Components C and E).

Two decisions per operating day D: at 15:00 on D-1 (day-ahead fit) for the intervals of D
before 09:00, and at 09:00 on D (day-of fit) for the rest of D. For every test year the rolling
fits of :mod:`cpflex.forecast.rolling` give hour-level probabilities that the month's peak
window starts in each hour, for climatology (M0), the scenario model (M2) and the recalibrated
scenario model (M2iso, raw M2 where no recalibration data exist), and alert masks for the
threshold rules on day-of scores.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd

import cpalloc
from cpflex.decide.intervals import month_intervals
from cpflex.forecast.daily import (
    DAY_AHEAD,
    DAY_OF,
    MONTH_CLASS,
    Decision,
    assert_no_leakage,
    daily_table,
    windows_table,
)
from cpflex.forecast.models import Climatology, ThresholdRule
from cpflex.forecast.rolling import YearFit, budget_threshold, hour_score_matrix, rolling_fits

__all__ = [
    "DAY_OF_HOUR",
    "StagedYear",
    "alert_intervals",
    "build_information",
    "climatology_frame",
    "combine",
    "ercot_issued",
    "month_peak_masks",
    "slot_weights",
    "stage",
]

TZ = "America/Chicago"
DAY_OF_HOUR = 9
ERCOT_CUT = {"day_of_0900": "08:45", "day_ahead_1500": "14:45"}
MODELS = ("M0", "M2", "M2iso")


@dataclass
class StagedYear:
    frames: dict[str, pd.DataFrame]  # model -> day x 24 hour probabilities
    alerts: dict[str, pd.DataFrame]  # threshold policy -> day x 24 alert flags
    m0: Climatology


def ercot_issued(forecast: pd.DataFrame, decision: Decision) -> pd.DataFrame:
    """ERCOT seven-day forecasts of the posting used for a decision, in the issued-forecast
    layout of :func:`cpflex.forecast.daily.issued_frame`."""
    f = forecast[forecast["cut_local"].str[11:] == ERCOT_CUT[decision.name]]
    return pd.DataFrame(
        {
            "issue_day": pd.to_datetime(f["cut_local"].str[:10]),
            "target_utc_start": f["target_utc_start"],
            "forecast_mw": f["forecast_mw"],
            "available_at": f["post_utc"],
        }
    )


def stage(
    table: pd.DataFrame,
    decision: Decision,
    test_years: range,
    train_start: pd.Timestamp,
    targets_day: bool,
    budgets: Iterable[int],
    fits_out: dict[int, YearFit] | None = None,
) -> dict[int, StagedYear]:
    """Per test year: hour-probability frames for each model and alert masks for the
    threshold policies (day-of decision only). ``fits_out`` collects the rolling fits."""
    out = {}
    for fit in rolling_fits(table, decision, test_years, train_start, targets_day):
        if fits_out is not None:
            fits_out[fit.year] = fit
        test = fit.test.reset_index(drop=True)
        days = pd.DatetimeIndex(test["day"])
        p_iso = test["p_m2_iso"].where(test["p_m2_iso"].notna(), test["p_m2"]).to_numpy()
        mats = {
            "M0": hour_score_matrix(fit.m0, test),
            "M2": hour_score_matrix(fit.m2, test),
            "M2iso": hour_score_matrix(fit.m2, test, p_iso),
        }
        frames = {m: pd.DataFrame(a, index=days, columns=range(24)) for m, a in mats.items()}
        alerts = {}
        if decision.offset_days == 0:
            tr = fit.train_f[fit.train_f["f_ref"].notna()]
            n_months = tr.groupby(["year", "month"]).ngroups
            for name, model in (("M1", ThresholdRule()), ("M2", fit.m2)):
                tr_scores = hour_score_matrix(model, tr)
                te_scores = hour_score_matrix(model, test)
                for b in budgets:
                    tau = budget_threshold(tr_scores, n_months, b)
                    mask = (te_scores > tau) & (te_scores > 0)
                    alerts[f"TH-{name}-{b}"] = pd.DataFrame(mask, index=days, columns=range(24))
        out[fit.year] = StagedYear(frames, alerts, fit.m0)
    return out


def build_information(
    demand: pd.Series,
    eia: pd.DataFrame,
    rules: dict[str, tuple[cpalloc.CoincidentPeakRule, int]],
    years: range,
    test_years: range,
    train_start: pd.Timestamp,
    budgets: Iterable[int],
    ercot_forecast: pd.DataFrame | None = None,
    fits_out: dict[tuple[str, str], dict[int, YearFit]] | None = None,
) -> tuple[dict[str, pd.DataFrame], dict[tuple[str, str], dict[int, StagedYear]]]:
    """Windows tables per rule and staged fits per (rule, decision name). With
    ``ercot_forecast`` the ERCOT postings replace the EIA-930 forecast. ``fits_out`` collects
    the rolling fits per (rule, decision name)."""
    budgets = tuple(budgets)
    windows, staged = {}, {}
    for rname, (rule, k) in rules.items():
        windows[rname] = windows_table(demand, rule, years)
        for decision in (DAY_AHEAD, DAY_OF):
            issued = ercot_issued(ercot_forecast, decision) if ercot_forecast is not None else None
            table = daily_table(windows[rname], eia, k, decision, issued=issued)
            assert_no_leakage(table)
            table["y"] = table["outcome"].astype(float)
            targets_day = issued is not None or decision.offset_days == 0
            collected: dict[int, YearFit] | None = None
            if fits_out is not None:
                collected = fits_out.setdefault((rname, decision.name), {})
            staged[(rname, decision.name)] = stage(
                table, decision, test_years, train_start, targets_day, budgets, collected
            )
    return windows, staged


def combine(day_ahead: pd.DataFrame, day_of: pd.DataFrame) -> pd.DataFrame:
    """Hours before 09:00 from the day-ahead decision, the rest from the day-of decision."""
    idx = day_ahead.index.union(day_of.index)
    q = pd.DataFrame(0.0, index=idx, columns=range(24))
    early = list(range(DAY_OF_HOUR))
    late = list(range(DAY_OF_HOUR, 24))
    q.loc[day_ahead.index, early] = day_ahead[early].to_numpy()
    q.loc[day_of.index, late] = day_of[late].to_numpy()
    return q


def climatology_frame(m0: Climatology, days: pd.DatetimeIndex) -> pd.DataFrame:
    """M0 hour probabilities for arbitrary days (month and day type only)."""
    rows = pd.DataFrame(
        {"month": days.month, "weekend": days.day_of_week >= 5, "month_class": "", "day": days}
    )
    mat = hour_score_matrix(m0, rows) if len(rows) else np.zeros((0, 24))
    return pd.DataFrame(mat, index=days, columns=range(24))


def slot_weights(windows: pd.DataFrame, cutoff_year: int) -> dict[str, np.ndarray]:
    """Within-hour distribution of month-peak start minutes (0, 15, 30, 45) by month class,
    from peaks of years before ``cutoff_year``; add-one-half smoothing."""
    p = windows[windows["is_month_peak"] & (windows["year"] < cutoff_year)]
    minute = pd.DatetimeIndex(p["start_utc"]).minute.to_numpy() // 15
    cls = p["month"].map(MONTH_CLASS).to_numpy()
    out = {}
    for c in ("summer", "winter", "shoulder"):
        counts = np.bincount(minute[cls == c], minlength=4).astype(float) + 0.5
        out[c] = counts / counts.sum()
    return out


def month_peak_masks(
    windows: pd.DataFrame, k: int
) -> dict[tuple[int, int], tuple[pd.DatetimeIndex, np.ndarray]]:
    """Interval starts and peak mask for each month of the windows table not cut short by
    the end of the data."""
    out = {}
    for (y, m), g in windows.groupby(["year", "month"]):
        starts = month_intervals(int(y), int(m))
        if g["start_utc"].max() < starts[-1] - pd.Timedelta(hours=24):
            continue
        peak = g.loc[g["is_month_peak"], "start_utc"].iloc[0]
        pos = starts.get_loc(peak)
        mask = np.zeros(len(starts), dtype=bool)
        mask[pos : pos + k] = True
        if mask.sum() != k:
            continue
        out[(int(y), int(m))] = (starts, mask)
    return out


def alert_intervals(starts: pd.DatetimeIndex, alerts: pd.DataFrame) -> np.ndarray:
    """Interval flags for alerted local hours."""
    local = starts.tz_convert(TZ)
    day = pd.DatetimeIndex(local.tz_localize(None).normalize())
    a = alerts.reindex(day).fillna(False).to_numpy(dtype=bool)
    return np.asarray(a[np.arange(len(starts)), local.hour.to_numpy()])
