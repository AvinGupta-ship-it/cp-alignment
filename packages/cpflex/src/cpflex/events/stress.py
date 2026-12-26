"""Grid stress indicators at 15-minute resolution (Component B, method 5).

Each indicator is reported separately; none is combined into an index, and demand magnitude
is never treated as a reliability outcome.

- ``s_gross``: system demand in the top 1 % of intervals of its local calendar year.
- ``s_net``: demand less wind and solar generation in the top 1 % of its local year.
- ``s_adder``: a real-time reserve or reliability deployment price adder above zero.
- ``s_price``: hub-average real-time price at or above USD 1,000/MWh.
- ``s_temp``: load-weighted temperature beyond the 2nd or 98th percentile of the hourly
  distribution for the same calendar month over all years.

- ``s_emergency`` (``emergency_flag``): ERCOT conservation requests and emergency operations,
  from the compiled DS-09 period table.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = [
    "ZONES",
    "emergency_flag",
    "indicator_table",
    "load_weighted_temperature",
    "window_percentile",
]

TZ = "America/Chicago"
TOP_SHARE = 0.01
PRICE_THRESHOLD = 1000.0
TEMP_TAILS = (0.02, 0.98)
ZONES = ("COAST", "EAST", "FWEST", "NCENT", "NORTH", "SCENT", "SOUTH", "WEST")


def load_weighted_temperature(zone_temp: pd.DataFrame, native: pd.DataFrame) -> pd.Series:
    """Hourly temperature weighted by each weather zone's share of native load.

    Weights are annual mean load shares of each local year; years after the native-load
    archive use the last available year's shares.
    """
    loads = native[list(ZONES)]
    year = loads.index.tz_convert(TZ).year
    shares = loads.groupby(year).mean()
    shares = shares.div(shares.sum(axis=1), axis=0)
    t_year = zone_temp.index.tz_convert(TZ).year
    w = shares.reindex(sorted(set(t_year))).ffill().bfill().reindex(t_year).to_numpy()
    temps = zone_temp[list(ZONES)].to_numpy()
    valid = ~np.isnan(temps)
    num = np.nansum(temps * w, axis=1)
    den = np.sum(np.where(valid, w, 0.0), axis=1)
    out = np.where(den >= 0.9, num / np.where(den > 0, den, np.nan), np.nan)
    return pd.Series(out, index=zone_temp.index, name="temp_lw")


def _top_share_flag(values: pd.Series, share: float = TOP_SHARE) -> pd.Series:
    year = values.index.tz_convert(TZ).year
    threshold = values.groupby(year).transform(lambda s: s.quantile(1.0 - share))
    return (values >= threshold) & values.notna()


def indicator_table(
    demand: pd.Series,
    fuel_mix: pd.DataFrame,
    prices: pd.DataFrame,
    adders: pd.DataFrame,
    temp_lw: pd.Series,
) -> pd.DataFrame:
    """Continuous quantities and binary stress flags on the demand series' 15-minute index."""
    idx = demand.index
    wind = fuel_mix["Wind"].reindex(idx)
    solar = fuel_mix["Solar"].reindex(idx).fillna(0.0)
    net = demand - wind - solar
    price = prices["HB_HUBAVG"].reindex(idx)
    adder_cols = [c for c in ("rtrsvpor", "rtrdp", "rtrdpa") if c in adders.columns]
    adder = adders[adder_cols].reindex(idx)
    adder_max = adder.max(axis=1, skipna=True).where(adder.notna().any(axis=1))
    temp = temp_lw.reindex(idx.floor("h")).to_numpy()
    temp = pd.Series(temp, index=idx)
    month = temp_lw.index.tz_convert(TZ).month
    lo = temp_lw.groupby(month).quantile(TEMP_TAILS[0])
    hi = temp_lw.groupby(month).quantile(TEMP_TAILS[1])
    m15 = idx.tz_convert(TZ).month
    t_lo = lo.reindex(m15).to_numpy()
    t_hi = hi.reindex(m15).to_numpy()
    med = temp_lw.groupby(month).median().reindex(m15).to_numpy()
    return pd.DataFrame(
        {
            "demand_mw": demand,
            "net_load_mw": net,
            "price": price,
            "adder_max": adder_max,
            "temp_lw": temp,
            "temp_abs_anomaly": (temp - med).abs(),
            "s_gross": _top_share_flag(demand),
            "s_net": _top_share_flag(net),
            "s_adder": (adder_max > 0).fillna(False).astype(bool),
            "s_price": (price >= PRICE_THRESHOLD).fillna(False).astype(bool),
            "s_temp": ((temp <= t_lo) | (temp >= t_hi)).fillna(False).astype(bool),
            "has_price": price.notna(),
            "has_adder": adder_max.notna(),
            "has_temp": temp.notna(),
        },
        index=idx,
    )


def window_percentile(month_values: pd.Series, window_value: float) -> float:
    """Share (percent) of the month's intervals whose value is at least the window's value:
    a small number means the window sits near the top of the month's distribution."""
    v = month_values.dropna().to_numpy()
    if v.size == 0 or not np.isfinite(window_value):
        return float("nan")
    return float(np.mean(v >= window_value) * 100.0)


def emergency_flag(index: pd.DatetimeIndex, periods: pd.DataFrame) -> pd.Series:
    """Conservation-request and emergency-operations intervals (DS-09).

    ``periods`` has columns date, start_local and end_local (HH:MM, end exclusive; 24:00 for
    the end of the day), all in local time.
    """
    local = index.tz_convert(TZ)
    day = local.tz_localize(None).normalize()
    minutes = local.hour * 60 + local.minute
    flag = np.zeros(len(index), dtype=bool)
    for row in periods.itertuples():
        d = pd.Timestamp(row.date)
        h0, m0 = (int(x) for x in str(row.start_local).split(":"))
        h1, m1 = (int(x) for x in str(row.end_local).split(":"))
        flag |= (day == d) & (minutes >= h0 * 60 + m0) & (minutes < h1 * 60 + m1)
    return pd.Series(flag, index=index, name="s_emergency")
