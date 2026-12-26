"""Daily decision table: information available at decision time and realized outcomes.

For each operating day D, a decision is taken at time s (09:00 Central on D for the day-of
variant, 15:00 Central on D-1 for the day-ahead variant). Every feature records when it
became available; :func:`assert_no_leakage` checks that none is later than s.

Information at s: the running monthly maximum of completed windows; a demand forecast;
calendar. Two forecast sources are supported. The EIA-930 day-ahead forecast is treated as
available at 08:30 Eastern on its operating day, so the day-of decision sees the forecast for
D and the day-ahead decision only the forecast for D-1. Issued forecasts (ERCOT's seven-day
load forecast, archived by posting time) are passed with their issue day and posting time;
the forecast for D from the issuance selected for the decision is used, so the day-ahead
decision sees a genuine forecast of D.

Outcome: whether the month's peak window lies in the set of windows still actionable at s
(windows of D starting at or after s for the day-of variant, all windows of D for the
day-ahead variant).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import cpalloc
from cpalloc.timeclock import STEP

__all__ = [
    "DAY_AHEAD",
    "DAY_OF",
    "Decision",
    "MONTH_CLASS",
    "assert_no_leakage",
    "daily_table",
    "forecast_available_at",
    "issued_frame",
    "windows_table",
]

TZ = "America/Chicago"
FORECAST_RELEASE_ET = "08:30"


@dataclass(frozen=True)
class Decision:
    name: str
    offset_days: int
    hour: int


DAY_OF = Decision("day_of_0900", 0, 9)
DAY_AHEAD = Decision("day_ahead_1500", -1, 15)

MONTH_CLASS = {
    12: "winter",
    1: "winter",
    2: "winter",
    6: "summer",
    7: "summer",
    8: "summer",
    9: "summer",
    3: "shoulder",
    4: "shoulder",
    5: "shoulder",
    10: "shoulder",
    11: "shoulder",
}


def forecast_available_at(day: pd.Timestamp) -> pd.Timestamp:
    """UTC time at which EIA-930's day-ahead forecast for local day ``day`` is available."""
    return (
        pd.Timestamp(day.date()).tz_localize("America/New_York")
        + pd.Timedelta(FORECAST_RELEASE_ET + ":00")
    ).tz_convert("UTC")


def windows_table(
    demand: pd.Series, rule: cpalloc.CoincidentPeakRule, years: range
) -> pd.DataFrame:
    """All complete candidate windows of the rule for calendar years, with local day and
    the month-peak flag (earliest maximizer per local month)."""
    parts = []
    for year in years:
        # Billing periods are indexed by end year; months of calendar year y may span two.
        for period in sorted({year, year + 1}):
            c = cpalloc.candidate_windows(demand, rule, period, allow_missing=True)
            if not c.empty:
                parts.append(c)
    w = pd.concat(parts).drop_duplicates("start_utc").sort_values("start_utc")
    local = pd.DatetimeIndex(w["start_utc"]).tz_convert(TZ)
    w["year"] = local.year
    w["month"] = local.month
    w["day"] = local.tz_localize(None).normalize()
    w["hour"] = local.hour
    w = w[w["year"].isin(list(years))].reset_index(drop=True)
    idx_peak = w.groupby(["year", "month"])["value"].idxmax()  # first occurrence = earliest
    w["is_month_peak"] = False
    w.loc[idx_peak, "is_month_peak"] = True
    return w


def issued_frame(issued: pd.DataFrame) -> pd.DataFrame:
    """Normalize issued forecasts with columns ``issue_day`` (local date of issuance),
    ``target_utc_start``, ``forecast_mw`` and ``available_at`` (UTC)."""
    local = pd.DatetimeIndex(issued["target_utc_start"]).tz_convert(TZ)
    return pd.DataFrame(
        {
            "issue_day": pd.to_datetime(issued["issue_day"]).dt.normalize().to_numpy(),
            "day": local.tz_localize(None).normalize(),
            "hour": local.hour,
            "start_utc": issued["target_utc_start"].to_numpy(),
            "f": issued["forecast_mw"].to_numpy(dtype=float),
            "available_at": issued["available_at"].to_numpy(),
        }
    )


def daily_table(
    windows: pd.DataFrame,
    eia: pd.DataFrame,
    k: int,
    decision: Decision,
    issued: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """One row per operating day with features available at the decision time and outcomes.

    Without ``issued`` the EIA-930 forecast in ``eia`` is the forecast source; with it, the
    issued forecasts (see :func:`issued_frame`) for the decision's issuance are used.
    """
    if issued is None:
        df = eia["demand_forecast_mw"]
        f_local = df.index.tz_convert(TZ)
        f_day = f_local.tz_localize(None).normalize()
        fc = pd.DataFrame(
            {"f": df.to_numpy(), "day": f_day, "hour": f_local.hour, "start_utc": df.index}
        )
        by_day = {d: g for d, g in fc.groupby("day")}
    else:
        fi = issued_frame(issued)
        by_issue = {key: g for key, g in fi.groupby(["issue_day", "day"])}
    empty = pd.DataFrame(columns=["f", "day", "hour", "start_utc", "available_at"])
    w_end = windows["start_utc"] + k * STEP
    rows = []
    for (year, month), mw in windows.groupby(["year", "month"]):
        peak = mw[mw["is_month_peak"]].iloc[0]
        days = sorted(mw["day"].unique())
        mw_end = w_end.loc[mw.index]
        for i, day in enumerate(days):
            s_local = pd.Timestamp(day) + pd.Timedelta(
                days=decision.offset_days, hours=decision.hour
            )
            s = s_local.tz_localize(TZ).tz_convert("UTC")
            done = mw[mw_end <= s]
            on_day = mw[mw["day"] == day]
            act = on_day[on_day["start_utc"] >= s]
            if act.empty:
                continue
            f_issue_day = pd.Timestamp(day) + pd.Timedelta(days=decision.offset_days)
            if issued is None:
                f_all = by_day.get(f_issue_day, empty)
                f_day_full = by_day.get(pd.Timestamp(day), empty)["f"]
                f_avail = forecast_available_at(f_issue_day)
            else:
                f_all = by_issue.get((f_issue_day, pd.Timestamp(day)), empty)
                f_day_full = f_all["f"]
                f_avail = pd.Timestamp(f_all["available_at"].max()) if len(f_all) else pd.NaT
            f_rows = f_all[f_all["start_utc"] >= s] if decision.offset_days == 0 else f_all
            f_rows = f_rows.astype({"f": float})
            j = act["value"].to_numpy().argmax()
            rows.append(
                {
                    "day": pd.Timestamp(day),
                    "year": int(year),
                    "month": int(month),
                    "month_class": MONTH_CLASS[int(month)],
                    "weekend": pd.Timestamp(day).day_of_week >= 5,
                    "decision_utc": s,
                    "days_remaining": len(days) - i - 1,
                    "running_max": float(done["value"].max()) if not done.empty else float("-inf"),
                    "running_max_available_at": done["start_utc"].max() + k * STEP
                    if not done.empty
                    else pd.NaT,
                    "f_ref": float(f_rows["f"].max()) if f_rows["f"].notna().any() else np.nan,
                    "f_peak_hour": int(f_rows.loc[f_rows["f"].idxmax(), "hour"])
                    if f_rows["f"].notna().any()
                    else -1,
                    "f_hourly": {
                        int(h): float(v) for h, v in zip(f_rows["hour"], f_rows["f"], strict=True)
                    },
                    "f_available_at": f_avail,
                    "f_day_max": float(f_day_full.max()) if f_day_full.notna().any() else np.nan,
                    "t_act": float(act["value"].iloc[j]),
                    "t_act_start": act["start_utc"].iloc[j],
                    "t_act_hour": int(act["hour"].iloc[j]),
                    "t_day": float(on_day["value"].max()),
                    "outcome": bool(peak["start_utc"] in set(act["start_utc"])),
                    "peak_start": peak["start_utc"],
                    "peak_hour": int(peak["hour"]),
                    "peak_value": float(peak["value"]),
                }
            )
    return pd.DataFrame(rows)


def assert_no_leakage(table: pd.DataFrame) -> None:
    """Every feature used at a decision must be available at or before the decision time."""
    s = table["decision_utc"]
    rm = table["running_max_available_at"]
    if ((rm.notna()) & (rm > s)).any():
        raise AssertionError("running maximum uses windows completed after the decision")
    fa = table["f_available_at"]
    if ((fa.notna()) & (fa > s)).any():
        raise AssertionError("forecast used before its release time")
