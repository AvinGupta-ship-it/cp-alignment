"""Separation statistics of monthly peak windows (framework §4.3)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from cpalloc.timeclock import STEP

__all__ = ["month_statistics"]

GAP_RANKS = (2, 3, 5, 10)
NEAR_PCTS = (1.0, 2.0, 3.0)


def month_statistics(
    windows: pd.DataFrame, k: int, tz: str = "America/Chicago"
) -> dict[str, object]:
    """Peak window and separation statistics for one month's candidate windows.

    ``windows`` has columns ``start_utc`` and ``value`` for the complete candidate windows of
    one month. The peak is the earliest maximizer. ``g{k}`` is the peak minus the maximum
    window on the k-th highest distinct local day; ``near_{x}pct`` counts other days whose
    maximum lies within x % of the peak; ``delta`` is the peak minus the best window that does
    not overlap it, and ``delta_any`` the peak minus the best other window.
    """
    w = windows.sort_values("start_utc").reset_index(drop=True)
    starts = pd.DatetimeIndex(w["start_utc"])
    values = w["value"].to_numpy(dtype=float)
    pos = np.asarray((starts - starts[0]) // STEP, dtype=np.int64)
    vmax = values.max()
    tied = np.flatnonzero(values == vmax)
    i_peak = int(tied[0])
    peak = float(values[i_peak])
    day = starts.tz_convert(tz).tz_localize(None).normalize()
    day_max = pd.Series(values, index=day).groupby(level=0).max()
    peak_day = day[i_peak]
    others = day_max.drop(peak_day).sort_values(ascending=False)

    out: dict[str, object] = {
        "start_utc": starts[i_peak],
        "value_mw": peak,
        "n_tied": int(len(tied)),
        "n_windows": int(len(values)),
    }
    for r in GAP_RANKS:
        g = peak - float(others.iloc[r - 2]) if len(others) >= r - 1 else np.nan
        out[f"g{r}_mw"] = g
        out[f"g{r}_pct"] = g / peak * 100 if np.isfinite(g) else np.nan
    for x in NEAR_PCTS:
        out[f"near_{int(x)}pct_days"] = int((others >= peak * (1 - x / 100)).sum())
    non_overlap = np.abs(pos - pos[i_peak]) >= k
    other = np.arange(len(values)) != i_peak
    out["delta_mw"] = peak - float(values[non_overlap].max()) if non_overlap.any() else np.nan
    out["delta_any_mw"] = peak - float(values[other].max()) if other.any() else np.nan
    out["delta_pct"] = out["delta_mw"] / peak * 100  # type: ignore[operator]
    return out
