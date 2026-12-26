"""Deployment orderings for a required aggregate reduction (Proposition P14).

Each site offers up to ``cap_mw`` of reduction at a marginal damage ``damage_usd_per_mwh``
(constant over its range). A near-field limit on simultaneous engines enters as a lower cap.
With linear damages and independent sites, filling the requirement from the lowest damage per
MWh upward minimizes total damages (the fractional knapsack argument); ``lp_optimal`` solves the
same problem as a linear program for verification. ``pro_rata`` shares the requirement in
proportion to capacity, the comparison rule in H15.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

__all__ = ["Allocation", "Site", "damage_weighted", "lp_optimal", "pro_rata"]


@dataclass(frozen=True)
class Site:
    name: str
    capacity_mw: float
    damage_usd_per_mwh: float
    nearfield_cap_mw: float | None = None

    @property
    def cap_mw(self) -> float:
        cap = (
            self.capacity_mw
            if self.nearfield_cap_mw is None
            else min(self.capacity_mw, self.nearfield_cap_mw)
        )
        return max(cap, 0.0)


@dataclass(frozen=True)
class Allocation:
    mw: dict[str, float]
    damage_usd_per_h: float


def _check(sites: Sequence[Site], required_mw: float) -> None:
    if required_mw < 0:
        raise ValueError("required reduction must be non-negative")
    if required_mw > sum(s.cap_mw for s in sites) + 1e-9:
        raise ValueError("required reduction exceeds the sites' combined capacity")


def _allocation(sites: Sequence[Site], x: np.ndarray) -> Allocation:
    return Allocation(
        {s.name: float(v) for s, v in zip(sites, x, strict=True)},
        float(sum(s.damage_usd_per_mwh * v for s, v in zip(sites, x, strict=True))),
    )


def damage_weighted(sites: Sequence[Site], required_mw: float) -> Allocation:
    _check(sites, required_mw)
    x = np.zeros(len(sites))
    remaining = required_mw
    for i in sorted(range(len(sites)), key=lambda k: sites[k].damage_usd_per_mwh):
        take = min(sites[i].cap_mw, remaining)
        x[i] = take
        remaining -= take
        if remaining <= 0:
            break
    return _allocation(sites, x)


def pro_rata(sites: Sequence[Site], required_mw: float) -> Allocation:
    _check(sites, required_mw)
    caps = np.array([s.cap_mw for s in sites])
    total = caps.sum()
    x = caps * (required_mw / total) if total > 0 else caps
    return _allocation(sites, x)


def lp_optimal(sites: Sequence[Site], required_mw: float) -> Allocation:
    _check(sites, required_mw)
    c = np.array([s.damage_usd_per_mwh for s in sites])
    res = linprog(
        c,
        A_eq=np.ones((1, len(sites))),
        b_eq=[required_mw],
        bounds=[(0.0, s.cap_mw) for s in sites],
        method="highs",
    )
    if res.status != 0:
        raise RuntimeError(res.message)
    return _allocation(sites, res.x)
