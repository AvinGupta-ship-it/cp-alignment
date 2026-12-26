"""Fifteen-minute ERCOT system demand in the sense of Protocols §9.17.1.

The official coincident-peak quantity is generation-based: net output of generation
resources and energy storage, plus DC-tie imports, less DC-tie exports and wholesale storage
load (R-15). The public 15-minute fuel-mix report gives generation by fuel and, from 2023,
wholesale storage load (``WSL``, reported as a negative quantity). EIA-930 gives ERCOT's
hourly total interchange (positive for net exports), which is spread uniformly over the four
intervals of each hour; gaps of at most two hours in the interchange record are filled by
linear interpolation and flagged, longer gaps are left missing. The resulting series is

    L_t = G_t + WSL_t - X_t,

with no fitted parameters. Before July 2015 interchange is unavailable and the series is
flagged; the confirmatory sample starts where interchange exists.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from cpalloc.timeclock import validate_index

__all__ = ["PROXY_VERSION", "composite_demand", "monthly_completeness", "system_demand"]

PROXY_VERSION = "gen+wsl-interchange/1"
MAX_INTERP_HOURS = 2


def system_demand(fuel_mix: pd.DataFrame, eia930: pd.DataFrame) -> pd.DataFrame:
    """Combine harmonized fuel-mix and EIA-930 tables into the system demand series."""
    idx = validate_index(fuel_mix.index)
    gen = fuel_mix["generation_mw"].to_numpy(dtype=float)
    wsl = pd.to_numeric(fuel_mix["wsl_mw"], errors="coerce").fillna(0.0).to_numpy(dtype=float)
    hourly = eia930["interchange_mw"].sort_index()
    grid = pd.date_range(hourly.index.min(), hourly.index.max(), freq="h")
    hourly = hourly.reindex(grid)
    filled = hourly.interpolate(method="time", limit=MAX_INTERP_HOURS, limit_area="inside")
    x = filled.reindex(idx.floor("h")).to_numpy(dtype=float)
    interpolated = (hourly.isna() & filled.notna()).reindex(idx.floor("h"), fill_value=False)
    out = pd.DataFrame(
        {
            "generation_mw": gen,
            "wsl_mw": wsl,
            "interchange_mw": x,
            "demand_mw": gen + wsl - x,
            "demand_no_interchange_mw": gen + wsl,
            "interchange_available": ~np.isnan(x),
            "interchange_interpolated": interpolated.to_numpy(dtype=bool),
        },
        index=idx,
    )
    out.attrs["proxy_version"] = PROXY_VERSION
    return out


def monthly_completeness(series: pd.Series, tz: str = "America/Chicago") -> pd.DataFrame:
    """Share of missing intervals by local month (eligibility rule of Component B)."""
    local = series.index.tz_convert(tz)
    key = pd.PeriodIndex(local.tz_localize(None), freq="M")
    frame = pd.DataFrame({"missing": series.isna().to_numpy(), "month": key})
    return (
        frame.groupby("month")["missing"]
        .agg(["size", "sum", "mean"])
        .rename(columns={"size": "n_intervals", "sum": "n_missing", "mean": "share_missing"})
    )


def composite_demand(
    system: pd.DataFrame, *, missing_limit: float = 0.005, tz: str = "America/Chicago"
) -> tuple[pd.Series, pd.DataFrame]:
    """Demand series choosing, month by month, the interchange-adjusted column where it is
    complete to within ``missing_limit`` and the series without interchange otherwise.

    Returns the series and a table of local months with the column used and its missing share.
    """
    local = system.index.tz_convert(tz)
    key = pd.PeriodIndex(local.tz_localize(None), freq="M")
    series = system["demand_mw"].copy()
    rows = []
    for period in key.unique():
        sel = np.asarray(key == period)
        share_x = float(system.loc[sel, "demand_mw"].isna().mean())
        if share_x <= missing_limit:
            used = "demand_mw"
            share = share_x
        else:
            used = "demand_no_interchange_mw"
            series[sel] = system.loc[sel, "demand_no_interchange_mw"]
            share = float(series[sel].isna().mean())
        rows.append({"month": period, "series": used, "share_missing": share})
    return series, pd.DataFrame(rows).set_index("month")
