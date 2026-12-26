"""Recomputed monthly peaks, the load-duration bound (P7) and the centralized benchmark.

Windows come from the rule's candidate set (``windows_table``), so a recomputed peak is the
maximizer over exactly those windows of the baseline window mean plus the window mean of the
aggregate change. Curtailment x >= 0 lowers demand; rebound and added load raise it.

P7: with curtailment at most D in any interval and energy E in the month, no schedule brings
the month's window maximum below theta* = max(mean of the original peak window - D,
theta_lb(E)), where theta_lb is the smallest theta such that, for every partition of the month
into non-overlapping windows, sum over windows of k Delta (window mean - theta)^+ <= E.
The centralized benchmark solves min theta subject to every window mean minus curtailment
<= theta, 0 <= x_t <= D and sum x_t Delta <= E.
"""

from __future__ import annotations

from dataclasses import dataclass

import highspy
import numpy as np
import pandas as pd
from scipy import sparse

from cpflex.decide.lp import PRIMAL_DUAL_TOL, SolveError

__all__ = [
    "DELTA_H",
    "MonthWindows",
    "centralized_min_max",
    "energy_floor",
    "month_windows",
    "p7_floor",
    "recomputed_peak",
    "window_means",
]

DELTA_H = 0.25


@dataclass(frozen=True)
class MonthWindows:
    """Candidate windows of one billing month on an analysis axis."""

    year: int
    month: int
    k: int
    start_pos: np.ndarray  # axis position of each window's first interval
    value: np.ndarray  # baseline window mean (MW)
    peak: int  # index of the baseline month peak window (earliest maximizer)

    @property
    def peak_value(self) -> float:
        return float(self.value[self.peak])


def month_windows(windows: pd.DataFrame, ax: pd.DatetimeIndex, k: int) -> list[MonthWindows]:
    """Group a windows table by month, keeping months whose windows all lie on the axis."""
    out = []
    pos_all = ax.get_indexer(pd.DatetimeIndex(windows["start_utc"]))
    w = windows.assign(_pos=pos_all)
    for (y, m), g in w.groupby(["year", "month"]):
        g = g.sort_values("start_utc")
        pos = g["_pos"].to_numpy()
        if (pos < 0).any() or (pos + k > len(ax)).any():
            continue
        value = g["value"].to_numpy(dtype=float)
        out.append(MonthWindows(int(y), int(m), k, pos, value, int(np.argmax(value))))
    return out


def window_means(change: np.ndarray, mw: MonthWindows) -> np.ndarray:
    """Window mean of an axis-length change for every window of the month."""
    return np.asarray(np.mean([change[mw.start_pos + j] for j in range(mw.k)], axis=0), dtype=float)


def recomputed_peak(mw: MonthWindows, change: np.ndarray) -> tuple[int, float]:
    """Index and value of the month's peak window after adding ``change`` (axis array)."""
    v = mw.value + window_means(change, mw)
    i = int(np.argmax(v))
    return i, float(v[i])


def energy_floor(window_values: np.ndarray, k: int, energy_mwh: float) -> float:
    """theta_lb of P7 for one month's consecutive window means (stride one interval)."""
    vals = np.asarray(window_values, dtype=float)
    if energy_mwh <= 0:
        return float(vals.max())
    parts = [vals[off::k] for off in range(k)]  # non-overlapping partitions

    def need(theta: float) -> float:
        return max(float((k * DELTA_H * np.maximum(p - theta, 0.0)).sum()) for p in parts)

    lo, hi = float(vals.min()) - 1.0, float(vals.max())
    if need(lo) <= energy_mwh:
        return lo
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if need(mid) <= energy_mwh:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-6:
            break
    return hi


def p7_floor(mw: MonthWindows, capacity_mw: float, energy_mwh: float) -> float:
    """theta* of P7: no curtailment within (capacity, energy) gets the maximum below it."""
    return max(mw.peak_value - capacity_mw, energy_floor(mw.value, mw.k, energy_mwh))


def centralized_min_max(mw: MonthWindows, capacity_mw: float, energy_mwh: float) -> float:
    """Lowest attainable month window maximum (LP) with curtailment at most ``capacity_mw``
    per interval and ``energy_mwh`` in the month."""
    lo, hi = int(mw.start_pos.min()), int(mw.start_pos.max()) + mw.k
    n = hi - lo
    n_w = len(mw.start_pos)
    rel = mw.start_pos - lo
    # variables: x_0..x_{n-1}, theta ; minimize theta
    rows = np.concatenate([np.repeat(np.arange(n_w), mw.k), np.arange(n_w), np.full(n, n_w)])
    cols = np.concatenate(
        [
            np.concatenate([rel[:, None] + j for j in range(mw.k)], axis=1).ravel(order="C")
            if mw.k > 1
            else rel,
            np.full(n_w, n),
            np.arange(n),
        ]
    )
    vals = np.concatenate(
        [np.full(n_w * mw.k, -1.0 / mw.k), np.full(n_w, -1.0), np.full(n, DELTA_H)]
    )
    a = sparse.coo_matrix((vals, (rows, cols)), shape=(n_w + 1, n + 1)).tocsc()
    a.sort_indices()
    inf = highspy.kHighsInf
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = n + 1, n_w + 1
    lp.col_cost_ = np.r_[np.zeros(n), 1.0]
    lp.col_lower_ = np.r_[np.zeros(n), -inf]
    lp.col_upper_ = np.r_[np.full(n, capacity_mw), inf]
    lp.row_lower_ = np.r_[np.full(n_w, -inf), -inf]
    lp.row_upper_ = np.r_[-mw.value, energy_mwh]
    lp.sense_ = highspy.ObjSense.kMinimize
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = a.indptr
    lp.a_matrix_.index_ = a.indices
    lp.a_matrix_.value_ = a.data
    h = highspy.Highs()  # type: ignore[no-untyped-call]
    h.setOptionValue("output_flag", False)
    h.setOptionValue("primal_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.setOptionValue("dual_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.passModel(lp)
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        raise SolveError(f"min-max solve ended with {h.modelStatusToString(h.getModelStatus())}")
    return float(h.getInfo().objective_function_value)
