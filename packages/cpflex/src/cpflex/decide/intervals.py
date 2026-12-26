"""Interval-level peak probabilities from hour-level forecasts.

Forecast models give q(D, h) = Pr(the month's peak window starts in local hour h of day D).
Within an hour the start is spread over that hour's 15-minute slots (four, or eight in the
repeated autumn hour) in proportion to slot weights, evenly by default:
Pr(start = t) = q(D(t), h(t)) * w_t / sum of w over the slots of (D(t), h(t)). An
interval belongs to the peak set when a peak window of k intervals starting at t - j,
0 <= j < k, covers it: Pr(t in P) = sum_j Pr(start = t - j). Starts before the first interval
of the array belong to another billing month and contribute nothing.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = ["interval_peak_probability", "month_intervals"]

TZ = "America/Chicago"


def month_intervals(year: int, month: int) -> pd.DatetimeIndex:
    """UTC starts of the 15-minute intervals of local calendar month (year, month)."""
    start = pd.Timestamp(year=year, month=month, day=1).tz_localize(TZ)
    end = (start.tz_localize(None) + pd.offsets.MonthBegin(1)).tz_localize(TZ)
    return pd.date_range(
        start.tz_convert("UTC"), end.tz_convert("UTC"), freq="15min", inclusive="left"
    )


def interval_peak_probability(
    starts: pd.DatetimeIndex,
    hour_prob: pd.DataFrame,
    k: int,
    slot_weight: np.ndarray | None = None,
) -> np.ndarray:
    """Pr(t in peak set) for each interval start in ``starts``.

    ``hour_prob`` is indexed by local day (naive midnight timestamps) with columns 0..23 holding
    the probability that the peak window starts in that local hour; missing days count as zero.
    ``slot_weight`` (one non-negative value per interval) shapes the spread within each hour.
    """
    if k < 1:
        raise ValueError("k must be at least 1")
    local = starts.tz_convert(TZ)
    day = local.tz_localize(None).normalize()
    hour = local.hour.to_numpy()
    keys = pd.MultiIndex.from_arrays([day, hour])
    w = np.ones(len(starts)) if slot_weight is None else np.asarray(slot_weight, dtype=float)
    if w.shape != (len(starts),) or (w < 0).any():
        raise ValueError("slot_weight needs one non-negative value per interval")
    total = pd.Series(w, index=keys).groupby(level=[0, 1]).transform("sum").to_numpy()
    q = hour_prob.reindex(columns=range(24)).reindex(pd.DatetimeIndex(day)).to_numpy()
    rows = np.arange(len(starts))
    share = np.divide(w, total, out=np.zeros_like(w), where=total > 0)
    p_start = np.nan_to_num(q[rows, hour]) * share
    out = np.zeros(len(starts))
    for j in range(k):
        out[j:] += p_start[: len(starts) - j]
    return out
