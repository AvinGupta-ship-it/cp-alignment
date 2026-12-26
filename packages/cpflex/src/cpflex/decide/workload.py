"""Deferrable workload decisions (framework §6.2, §7.2).

Within a decision horizon of n intervals the load chooses, per interval, deferred facility
demand x_t (0 <= x_t <= phi l0_t), rebound demand y_t (0 <= y_t <= CPD - l0_t) and abandoned
work z_t >= 0. Deferred work is served by rebound at a facility-energy factor kappa >= 1 or
abandoned at the value of computing v. With cumulative deferred work X and cumulative served
or abandoned work Y (both carried from before the horizon),

    Y_t <= X_t,    Y_t >= X_{t - T_d},    Y_{n-1} = X_{n-1}  (nothing left at horizon end),

so every deferral is settled within the deadline T_d (in intervals). The objective maximizes

    sum_t [ b_t (x_t - y_t) - c_d x_t - v z_t ] Delta,

with b_t the decision value of withholding a MWh in t (expected incentive density plus the
energy price the load faces) and c_d a per-MWh deferral cost. Cumulative quantities are
variables, which keeps the constraint matrix sparse (about ten entries per interval).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import highspy
import numpy as np
from scipy import sparse

from cpflex.decide.lp import MIP_REL_GAP, PRIMAL_DUAL_TOL, SolveError
from cpflex.decide.policies import DELTA_H

__all__ = [
    "DeferralLedger",
    "DeferralSolution",
    "deferral_ledger",
    "solve_deferral",
    "solve_deferral_pauses",
]


@dataclass(frozen=True)
class DeferralSolution:
    x: np.ndarray
    y: np.ndarray
    z: np.ndarray
    objective: float


@lru_cache(maxsize=64)
def _structure(n: int, deadline: int, kappa: float) -> tuple[sparse.csc_matrix, int]:
    """Constraint matrix for variables [x, y, z, X, Y] (5n) and rows R1..R4."""
    t = np.arange(n)
    rows, cols, vals = [], [], []

    def add(r: np.ndarray, c: np.ndarray, v: float | np.ndarray) -> None:
        rows.append(r)
        cols.append(c)
        vals.append(np.broadcast_to(np.asarray(v, dtype=float), r.shape))

    x0, y0, z0, cx0, cy0 = 0, n, 2 * n, 3 * n, 4 * n
    r1, r2, r3, r4 = 0, n, 2 * n, 3 * n
    # R1: X_t - X_{t-1} - x_t = (X0 at t = 0, else 0)
    add(r1 + t, cx0 + t, 1.0)
    add(r1 + t[1:], cx0 + t[:-1], -1.0)
    add(r1 + t, x0 + t, -1.0)
    # R2: Y_t - Y_{t-1} - y_t / kappa - z_t = (Y0 at t = 0, else 0)
    add(r2 + t, cy0 + t, 1.0)
    add(r2 + t[1:], cy0 + t[:-1], -1.0)
    add(r2 + t, y0 + t, -1.0 / kappa)
    add(r2 + t, z0 + t, -1.0)
    # R3: Y_t - X_t <= 0 (= 0 at the end)
    add(r3 + t, cy0 + t, 1.0)
    add(r3 + t, cx0 + t, -1.0)
    # R4: Y_t - X_{t - deadline} >= 0 for t >= deadline
    td = t[deadline:]
    add(r4 + td - deadline, cy0 + td, 1.0)
    add(r4 + td - deadline, cx0 + td - deadline, -1.0)
    n_rows = 3 * n + len(td)
    a = sparse.coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
        shape=(n_rows, 5 * n),
    ).tocsc()
    a.sort_indices()
    return a, n_rows


def solve_deferral(
    benefit: np.ndarray,
    defer_cap: np.ndarray,
    rebound_cap: np.ndarray,
    deadline: int,
    kappa: float,
    v: float,
    defer_cost: float,
    deferred_before: float,
    settled_before: float,
    due_history: np.ndarray,
    defer_floor: np.ndarray | None = None,
) -> DeferralSolution:
    """Solve one horizon. ``due_history[t]`` (t < deadline) is the cumulative work deferred up
    to interval t - deadline, before the horizon, that must be settled by t; use the value of
    ``deferred_before`` at the moment of that interval (non-decreasing). ``defer_floor``
    (optional, per interval) forces at least that much deferral, for instructed
    deployments."""
    b = np.asarray(benefit, dtype=float)
    n = len(b)
    if len(defer_cap) != n or len(rebound_cap) != n:
        raise ValueError("benefit and capacity arrays differ in length")
    if deadline < 1:
        raise ValueError("deadline must be at least one interval; use the closed form for 0")
    a, n_rows = _structure(n, deadline, float(kappa))
    inf = highspy.kHighsInf
    cost = np.concatenate(
        [(b - defer_cost) * DELTA_H, -b * DELTA_H, np.full(n, -v * DELTA_H), np.zeros(2 * n)]
    )
    y_lower = np.zeros(n)
    k = min(deadline, n)
    y_lower[:k] = np.asarray(due_history[:k], dtype=float)
    x_cap = np.maximum(np.asarray(defer_cap, dtype=float), 0.0)
    x_lower = (
        np.zeros(n)
        if defer_floor is None
        else np.minimum(np.maximum(np.asarray(defer_floor, dtype=float), 0.0), x_cap)
    )
    col_lower = np.concatenate([x_lower, np.zeros(2 * n), np.zeros(n), y_lower])
    col_upper = np.concatenate(
        [
            x_cap,
            np.maximum(np.asarray(rebound_cap, dtype=float), 0.0),
            np.full(n, inf),
            np.full(2 * n, inf),
        ]
    )
    row_lower = np.zeros(n_rows)
    row_upper = np.zeros(n_rows)
    row_lower[0] = row_upper[0] = deferred_before
    row_lower[n] = row_upper[n] = settled_before
    row_lower[2 * n : 3 * n - 1] = -inf  # R3 inequality except at the horizon end
    row_upper[3 * n :] = inf  # R4
    lp = highspy.HighsLp()
    lp.num_col_ = 5 * n
    lp.num_row_ = n_rows
    lp.col_cost_ = cost
    lp.col_lower_ = col_lower
    lp.col_upper_ = col_upper
    lp.row_lower_ = row_lower
    lp.row_upper_ = row_upper
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = a.indptr
    lp.a_matrix_.index_ = a.indices
    lp.a_matrix_.value_ = a.data
    h = highspy.Highs()  # type: ignore[no-untyped-call]
    h.setOptionValue("output_flag", False)
    h.setOptionValue("primal_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.setOptionValue("dual_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.setOptionValue("mip_rel_gap", MIP_REL_GAP)
    h.passModel(lp)
    h.run()
    status = h.getModelStatus()
    if status != highspy.HighsModelStatus.kOptimal:
        raise SolveError(f"deferral solve ended with status {h.modelStatusToString(status)}")
    sol = np.asarray(h.getSolution().col_value, dtype=float)
    clean = np.where(np.abs(sol) < 1e-9, 0.0, sol)
    return DeferralSolution(
        x=clean[:n],
        y=clean[n : 2 * n],
        z=clean[2 * n : 3 * n],
        objective=float(h.getInfo().objective_function_value),
    )


@dataclass(frozen=True)
class DeferralLedger:
    determinant_reduction_mw: float
    deferred_mwh: float
    rebound_mwh: float
    lost_mwh: float
    transmission_savings: float
    energy_savings: float
    deferral_cost: float
    lost_value: float

    @property
    def net(self) -> float:
        return (
            self.transmission_savings + self.energy_savings - self.deferral_cost - self.lost_value
        )


def deferral_ledger(
    x: np.ndarray,
    y: np.ndarray,
    z: np.ndarray,
    peak_mask: np.ndarray,
    rate_usd_per_mw_yr: float,
    n_peaks: int,
    k: int,
    v: float,
    defer_cost: float,
    price: np.ndarray | None = None,
) -> DeferralLedger:
    """Realized ledger of a month: rebound inside the peak window raises the determinant and
    is netted against deferral there; energy is valued at the prices the load faces (none
    under a fixed-price hedge); deferral cost per deferred MWh; abandoned work at v."""
    x, y, z = (np.asarray(a, dtype=float) for a in (x, y, z))
    mask = np.asarray(peak_mask, dtype=bool)
    if int(mask.sum()) not in (0, k):
        raise ValueError(f"peak mask marks {int(mask.sum())} intervals, expected 0 or {k}")
    reduction = float((x[mask] - y[mask]).sum() / k)
    net_withheld = x - y
    return DeferralLedger(
        determinant_reduction_mw=reduction,
        deferred_mwh=float(x.sum() * DELTA_H),
        rebound_mwh=float(y.sum() * DELTA_H),
        lost_mwh=float(z.sum() * DELTA_H),
        transmission_savings=rate_usd_per_mw_yr / n_peaks * reduction,
        energy_savings=float((net_withheld * price).sum() * DELTA_H) if price is not None else 0.0,
        deferral_cost=defer_cost * float(x.sum() * DELTA_H),
        lost_value=v * float(z.sum() * DELTA_H),
    )


def solve_deferral_pauses(
    benefit: np.ndarray,
    flex_cap: np.ndarray,
    rebound_cap: np.ndarray,
    deadline: int,
    v: float,
    defer_cost: float,
    deferred_before: float,
    settled_before: float,
    due_history: np.ndarray,
    restart_work: float,
    min_pause_h: int,
    paused_before: bool,
    pause_cost: float = 0.0,
    steps_per_hour: int = 4,
    pausable_hours: int | None = None,
) -> tuple[DeferralSolution, bool]:
    """Pause schedule with hourly binary decisions (MILP).

    In a paused hour the whole flexible share pauses (x_t = flex_cap_t); a pause lasts at least
    ``min_pause_h`` hours (or to the horizon end) and each pause start adds ``restart_work``
    (MW x intervals, the work redone after a restart) to the deferred work that must be served
    by rebound within the deadline or abandoned at v. Only the first ``pausable_hours`` hours
    may be paused (all by default); later hours of the horizon serve rebound only. Returns the
    solution and whether the last pausable hour is paused. Rebound energy factor is one;
    restart work carries the overhead.
    """
    b = np.asarray(benefit, dtype=float)
    n = len(b)
    if n % steps_per_hour:
        raise ValueError("horizon must be a whole number of hours")
    if len(flex_cap) != n or len(rebound_cap) != n:
        raise ValueError("benefit and capacity arrays differ in length")
    n_h = n // steps_per_hour
    t = np.arange(n)
    hour_of = t // steps_per_hour
    # variables: x, y, z, X, Y (5n), p (n_h binary), s (n_h start indicators)
    ix, iy, iz, icx, icy = 0, n, 2 * n, 3 * n, 4 * n
    ip, is_ = 5 * n, 5 * n + n_h
    n_col = 5 * n + 2 * n_h
    rows: list[np.ndarray] = []
    cols: list[np.ndarray] = []
    vals: list[np.ndarray] = []
    lower: list[np.ndarray] = []
    upper: list[np.ndarray] = []
    inf = highspy.kHighsInf
    r = 0

    def block(r_idx: np.ndarray, c_idx: np.ndarray, v_: float | np.ndarray) -> None:
        rows.append(r_idx)
        cols.append(c_idx)
        vals.append(np.broadcast_to(np.asarray(v_, dtype=float), r_idx.shape).copy())

    # R1: X_t - X_{t-1} - x_t - restart_work * s_h [first interval of hour h] = X0 / 0
    block(r + t, icx + t, 1.0)
    block(r + t[1:], icx + t[:-1], -1.0)
    block(r + t, ix + t, -1.0)
    first = t[t % steps_per_hour == 0]
    block(r + first, is_ + hour_of[first], -restart_work)
    lo = np.zeros(n)
    lo[0] = deferred_before
    lower.append(lo)
    upper.append(lo.copy())
    r += n
    # R2: Y_t - Y_{t-1} - y_t - z_t = Y0 / 0
    block(r + t, icy + t, 1.0)
    block(r + t[1:], icy + t[:-1], -1.0)
    block(r + t, iy + t, -1.0)
    block(r + t, iz + t, -1.0)
    lo = np.zeros(n)
    lo[0] = settled_before
    lower.append(lo)
    upper.append(lo.copy())
    r += n
    # R3: Y_t - X_t <= 0, = 0 at the end
    block(r + t, icy + t, 1.0)
    block(r + t, icx + t, -1.0)
    lo = np.full(n, -inf)
    lo[-1] = 0.0
    lower.append(lo)
    upper.append(np.zeros(n))
    r += n
    # R4: Y_t - X_{t - deadline} >= 0
    td = t[deadline:]
    block(r + td - deadline, icy + td, 1.0)
    block(r + td - deadline, icx + td - deadline, -1.0)
    lower.append(np.zeros(len(td)))
    upper.append(np.full(len(td), inf))
    r += len(td)
    # R5: x_t - flex_cap_t * p_h = 0
    block(r + t, ix + t, 1.0)
    block(r + t, ip + hour_of, -np.asarray(flex_cap, dtype=float))
    lower.append(np.zeros(n))
    upper.append(np.zeros(n))
    r += n
    # R6: s_h - p_h + p_{h-1} >= 0 ; s_0 - p_0 >= -paused_before
    h = np.arange(n_h)
    block(r + h, is_ + h, 1.0)
    block(r + h, ip + h, -1.0)
    block(r + h[1:], ip + h[:-1], 1.0)
    lo = np.zeros(n_h)
    lo[0] = -float(paused_before)
    lower.append(lo)
    upper.append(np.full(n_h, inf))
    r += n_h
    # R6b: s_h - p_h <= 0 and s_h + p_{h-1} <= 1 (s_0 <= 1 - paused_before), so s marks
    # actual pause starts only and cannot create restart work to absorb cheap energy
    block(r + h, is_ + h, 1.0)
    block(r + h, ip + h, -1.0)
    lower.append(np.full(n_h, -inf))
    upper.append(np.zeros(n_h))
    r += n_h
    block(r + h, is_ + h, 1.0)
    block(r + h[1:], ip + h[:-1], 1.0)
    up = np.ones(n_h)
    up[0] = 1.0 - float(paused_before)
    lower.append(np.full(n_h, -inf))
    upper.append(up)
    r += n_h
    # R7: p_tau - s_h >= 0 for tau in (h, h + min_pause_h)
    pairs = [(hh, tau) for hh in range(n_h) for tau in range(hh + 1, min(hh + min_pause_h, n_h))]
    if pairs:
        pr = np.arange(len(pairs))
        block(r + pr, ip + np.array([p[1] for p in pairs]), 1.0)
        block(r + pr, is_ + np.array([p[0] for p in pairs]), -1.0)
        lower.append(np.zeros(len(pairs)))
        upper.append(np.full(len(pairs), inf))
        r += len(pairs)
    a = sparse.coo_matrix(
        (np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(r, n_col)
    ).tocsc()
    a.sort_indices()
    y_lower = np.zeros(n)
    k = min(deadline, n)
    y_lower[:k] = np.asarray(due_history[:k], dtype=float)
    col_lower = np.concatenate([np.zeros(4 * n), y_lower, np.zeros(2 * n_h)])
    n_pausable = n_h if pausable_hours is None else max(0, min(pausable_hours, n_h))
    p_upper = np.zeros(n_h)
    p_upper[:n_pausable] = 1.0
    col_upper = np.concatenate(
        [
            np.maximum(np.asarray(flex_cap, dtype=float), 0.0),
            np.maximum(np.asarray(rebound_cap, dtype=float), 0.0),
            np.full(3 * n, inf),
            p_upper,
            np.ones(n_h),
        ]
    )
    cost = np.concatenate(
        [
            (b - defer_cost) * DELTA_H,
            -b * DELTA_H,
            np.full(n, -v * DELTA_H),
            np.zeros(2 * n),
            np.zeros(n_h),
            np.full(n_h, -pause_cost),
        ]
    )
    lp = highspy.HighsLp()
    lp.num_col_ = n_col
    lp.num_row_ = r
    lp.col_cost_ = cost
    lp.col_lower_ = col_lower
    lp.col_upper_ = col_upper
    lp.row_lower_ = np.concatenate(lower)
    lp.row_upper_ = np.concatenate(upper)
    lp.sense_ = highspy.ObjSense.kMaximize
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = a.indptr
    lp.a_matrix_.index_ = a.indices
    lp.a_matrix_.value_ = a.data
    integrality = [highspy.HighsVarType.kContinuous] * n_col
    for j in range(ip, ip + n_h):
        integrality[j] = highspy.HighsVarType.kInteger
    lp.integrality_ = integrality
    hs = highspy.Highs()  # type: ignore[no-untyped-call]
    hs.setOptionValue("output_flag", False)
    hs.setOptionValue("primal_feasibility_tolerance", PRIMAL_DUAL_TOL)
    hs.setOptionValue("dual_feasibility_tolerance", PRIMAL_DUAL_TOL)
    hs.setOptionValue("mip_rel_gap", MIP_REL_GAP)
    hs.passModel(lp)
    hs.run()
    status = hs.getModelStatus()
    if status != highspy.HighsModelStatus.kOptimal:
        raise SolveError(f"pause solve ended with status {hs.modelStatusToString(status)}")
    sol = np.asarray(hs.getSolution().col_value, dtype=float)
    clean = np.where(np.abs(sol) < 1e-9, 0.0, sol)
    p = np.round(clean[ip : ip + n_h])
    x = np.asarray(flex_cap, dtype=float) * p[hour_of]
    out = DeferralSolution(
        x=x,
        y=clean[n : 2 * n],
        z=clean[2 * n : 3 * n],
        objective=float(hs.getInfo().objective_function_value),
    )
    return out, bool(n_pausable > 0 and p[n_pausable - 1] > 0.5)
