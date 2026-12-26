"""Month decision problems solved with HiGHS (MF §7).

``solve_month_lp`` maximizes sum_t c_t x_t Delta over 0 <= x_t <= u_t with optional ramp and
energy-budget constraints; with neither, its optimum is the P6 rule, which the tests check.
``solve_month_milp`` curtails at fixed depth on a binary schedule with an optional cap on the
number of curtailed intervals and a minimum episode length; the tests check it against
exhaustive enumeration. Non-optimal solves raise.
"""

from __future__ import annotations

from dataclasses import dataclass

import highspy
import numpy as np

from cpflex.decide.policies import DELTA_H

__all__ = [
    "MIP_REL_GAP",
    "PRIMAL_DUAL_TOL",
    "SolveError",
    "SolveRecord",
    "solve_month_lp",
    "solve_month_milp",
]

PRIMAL_DUAL_TOL = 1e-7
MIP_REL_GAP = 1e-4


class SolveError(RuntimeError):
    pass


@dataclass(frozen=True)
class SolveRecord:
    status: str
    objective: float
    bound: float
    iterations: int
    seconds: float


def _model(n: int) -> highspy.Highs:
    h = highspy.Highs()  # type: ignore[no-untyped-call]
    h.setOptionValue("output_flag", False)
    h.setOptionValue("primal_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.setOptionValue("dual_feasibility_tolerance", PRIMAL_DUAL_TOL)
    h.setOptionValue("mip_rel_gap", MIP_REL_GAP)
    return h


def _add_rows(h: highspy.Highs, rows: list[tuple[float, float, list[int], list[float]]]) -> None:
    if not rows:
        return
    lower = np.array([r[0] for r in rows], dtype=float)
    upper = np.array([r[1] for r in rows], dtype=float)
    starts: list[int] = []
    idx: list[int] = []
    val: list[float] = []
    for r in rows:
        starts.append(len(idx))
        idx.extend(r[2])
        val.extend(r[3])
    h.addRows(
        len(rows),
        lower,
        upper,
        len(idx),
        np.array(starts, dtype=np.int32),
        np.array(idx, dtype=np.int32),
        np.array(val, dtype=float),
    )


def _solve(h: highspy.Highs, n: int, mip: bool) -> tuple[np.ndarray, SolveRecord]:
    h.changeObjectiveSense(highspy.ObjSense.kMaximize)
    h.run()
    status = h.getModelStatus()
    name = h.modelStatusToString(status)
    if status != highspy.HighsModelStatus.kOptimal:
        raise SolveError(f"solve ended with status {name}")
    info = h.getInfo()
    x = np.asarray(h.getSolution().col_value[:n], dtype=float)
    rec = SolveRecord(
        status=name,
        objective=float(info.objective_function_value),
        bound=float(info.mip_dual_bound) if mip else float(info.objective_function_value),
        iterations=int(info.mip_node_count if mip else info.simplex_iteration_count),
        seconds=float(h.getRunTime()),
    )
    return x, rec


def solve_month_lp(
    coef: np.ndarray,
    upper: np.ndarray | float,
    ramp: float | None = None,
    energy_budget: float | None = None,
) -> tuple[np.ndarray, SolveRecord]:
    """Continuous curtailment; ``coef`` in USD/MWh (benefit minus v), ``upper`` in MW."""
    c = np.asarray(coef, dtype=float)
    n = len(c)
    u = np.broadcast_to(np.asarray(upper, dtype=float), (n,)).copy()
    h = _model(n)
    h.addVars(n, np.zeros(n), u)
    h.changeColsCost(n, np.arange(n, dtype=np.int32), c * DELTA_H)
    rows: list[tuple[float, float, list[int], list[float]]] = []
    if ramp is not None:
        rows += [(-ramp, ramp, [t, t - 1], [1.0, -1.0]) for t in range(1, n)]
    if energy_budget is not None:
        rows.append((-np.inf, energy_budget, list(range(n)), [DELTA_H] * n))
    _add_rows(h, rows)
    return _solve(h, n, mip=False)


def solve_month_milp(
    coef: np.ndarray,
    depth: float,
    max_intervals: int | None = None,
    min_run: int = 1,
) -> tuple[np.ndarray, SolveRecord]:
    """Binary schedule z_t; curtailment x_t = depth * z_t. A curtailment episode that starts at
    t (z_t = 1, z_{t-1} = 0) lasts at least ``min_run`` intervals or until the horizon ends."""
    c = np.asarray(coef, dtype=float)
    n = len(c)
    h = _model(n)
    h.addVars(n, np.zeros(n), np.ones(n))
    h.changeColsIntegrality(
        n, np.arange(n, dtype=np.int32), np.array([highspy.HighsVarType.kInteger] * n)
    )
    h.changeColsCost(n, np.arange(n, dtype=np.int32), c * depth * DELTA_H)
    rows: list[tuple[float, float, list[int], list[float]]] = []
    if max_intervals is not None:
        rows.append((-np.inf, float(max_intervals), list(range(n)), [1.0] * n))
    for t in range(n):
        for tau in range(t + 1, min(t + min_run, n)):
            # z_tau >= z_t - z_{t-1}
            if t == 0:
                rows.append((0.0, np.inf, [tau, t], [1.0, -1.0]))
            else:
                rows.append((0.0, np.inf, [tau, t, t - 1], [1.0, -1.0, 1.0]))
    _add_rows(h, rows)
    z, rec = _solve(h, n, mip=True)
    return depth * np.round(z), rec
