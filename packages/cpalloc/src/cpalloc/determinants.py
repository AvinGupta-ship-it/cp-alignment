"""Coincident and non-coincident billing determinants."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

from cpalloc.errors import DataCompletenessError
from cpalloc.peaks import PeakSet
from cpalloc.timeclock import STEP, validate_index

NCPResolution = Literal["15", "30r", "30c", "60"]


def _aligned(load: pd.Series) -> pd.Series:
    return pd.Series(load.to_numpy(dtype=float), index=validate_index(load.index))


def window_means(load: pd.Series, peaks: PeakSet, *, tied: bool = False) -> list[np.ndarray]:
    """Mean load over each selected window, or over each tied window when ``tied`` is set."""
    s = _aligned(load)
    out: list[np.ndarray] = []
    for w in peaks.windows:
        starts = w.tie_starts_utc if tied else (w.start_utc,)
        vals = []
        for st in starts:
            idx = pd.date_range(st, periods=w.n_intervals, freq=STEP)
            seg = s.reindex(idx).to_numpy()
            if np.isnan(seg).any():
                raise DataCompletenessError(f"load missing in window starting {st}")
            vals.append(seg.mean())
        out.append(np.asarray(vals))
    return out


def coincident_demand(load: pd.Series, peaks: PeakSet) -> float:
    """Mean of the load's window means over the selected peaks (framework §2.2)."""
    return float(np.mean([m[0] for m in window_means(load, peaks)]))


def coincident_demand_range(load: pd.Series, peaks: PeakSet) -> tuple[float, float]:
    """Range of the coincident demand over all tie-consistent peak selections.

    The determinant is a mean of per-window terms, so the extremes are attained by taking the
    per-window extremes independently.
    """
    means = window_means(load, peaks, tied=True)
    return float(np.mean([m.min() for m in means])), float(np.mean([m.max() for m in means]))


def coincident_demands(loads: pd.DataFrame, peaks: PeakSet) -> pd.Series:
    """Coincident demand of each column of ``loads``."""
    return pd.Series({c: coincident_demand(loads[c], peaks) for c in loads.columns}, dtype=float)


def ncp(
    load: pd.Series,
    resolution: NCPResolution,
    *,
    start_utc: pd.Timestamp | None = None,
    stop_utc: pd.Timestamp | None = None,
    local_timezone: str = "America/Chicago",
) -> float:
    """Non-coincident peak demand at a metering resolution (framework §2.3).

    ``"15"``: maximum 15-minute demand. ``"30r"``: maximum rolling 30-minute mean of two
    consecutive intervals. ``"30c"`` and ``"60"``: maximum mean over clock-aligned local
    half-hour or hour blocks with all intervals present.
    """
    s = _aligned(load)
    if start_utc is not None:
        s = s[s.index >= start_utc]
    if stop_utc is not None:
        s = s[s.index < stop_utc]
    s = s.dropna()
    if s.empty:
        raise DataCompletenessError("no load values in the NCP period")
    if resolution == "15":
        return float(s.max())
    if resolution == "30r":
        nxt = s.shift(-1)
        consecutive = (s.index[1:] - s.index[:-1]) == STEP
        pair = ((s + nxt) / 2.0).iloc[:-1][consecutive]
        if pair.empty:
            raise DataCompletenessError("no consecutive interval pairs in the NCP period")
        return float(pair.max())
    block_min = 30 if resolution == "30c" else 60
    k = block_min // 15
    wall = s.index.tz_convert(local_timezone).tz_localize(None)
    offsets_s = (wall - s.index.tz_localize(None)).total_seconds().to_numpy()
    if (offsets_s % (block_min * 60)).any():
        raise DataCompletenessError("local UTC offset is not a multiple of the block length")
    # With whole-hour offsets, local clock blocks coincide with UTC clock blocks.
    grouped = s.groupby(s.index.floor(f"{block_min}min").asi8)
    means = grouped.mean()[grouped.count() == k]
    if means.empty:
        raise DataCompletenessError("no complete clock-aligned blocks in the NCP period")
    return float(means.max())
