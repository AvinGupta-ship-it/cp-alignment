"""Minimum-billing-demand regimes and the economics of capping a facility's own peak.

All functions work on a facility profile normalized so that its 15-minute maximum is one;
results scale linearly with the facility's NCP (kappa * CPD), and break-even values, being
ratios, do not depend on scale.
"""

from __future__ import annotations

import numpy as np

from cpalloc.units import INTERVAL_H

__all__ = [
    "binding_term",
    "block_means",
    "capping_curve",
    "capping_energy_block",
    "capping_energy_rolling",
    "capturable_depth",
    "expansion_derivative",
    "ncp",
]

RESOLUTION_BLOCK = {"15": 1, "30c": 2, "60": 4}


def block_means(p: np.ndarray, k: int) -> np.ndarray:
    """Means over consecutive non-overlapping blocks of k intervals (aligned to the start)."""
    n = len(p) // k * k
    return np.asarray(p[:n].reshape(-1, k).mean(axis=1), dtype=float)


def ncp(p: np.ndarray, resolution: str) -> float:
    if resolution == "30r":
        return float(((p[:-1] + p[1:]) / 2.0).max())
    return float(block_means(p, RESOLUTION_BLOCK[resolution]).max())


def capping_energy_block(p: np.ndarray, caps: np.ndarray, k: int) -> np.ndarray:
    """Minimal curtailed energy (in units of max-power hours) to bring every block mean of k
    intervals down to each cap; curtailment can be placed anywhere inside the block."""
    m = np.sort(block_means(p, k))
    csum = np.r_[0.0, np.cumsum(m[::-1])]  # sums of the largest j block means
    above = len(m) - np.searchsorted(m, caps, side="right")
    excess = csum[above] - above * caps
    return np.asarray(excess * k * INTERVAL_H, dtype=float)


def capping_energy_rolling(p: np.ndarray, cap: float) -> float:
    """Minimal curtailed energy so that every rolling two-interval mean is at most ``cap``.

    Greedy along the path is optimal for these covering constraints: each violation of pair
    (t, t+1) is removed by reducing interval t+1 first, which also relieves pair (t+1, t+2).
    """
    e = p[:-1] + p[1:] - 2.0 * cap
    viol = np.flatnonzero(e > 0)
    r: dict[int, float] = {}
    for t in (int(v) for v in viol):
        need = e[t] - r.get(t, 0.0) - r.get(t + 1, 0.0)
        if need <= 0:
            continue
        room = p[t + 1] - r.get(t + 1, 0.0)
        add = min(need, room)
        r[t + 1] = r.get(t + 1, 0.0) + add
        if need > add:
            r[t] = r.get(t, 0.0) + (need - add)
    return float(sum(r.values()) * INTERVAL_H)


def capping_curve(p: np.ndarray, resolution: str, depths: np.ndarray) -> np.ndarray:
    """Curtailed energy needed to lower the NCP at a resolution by each depth (in NCP units)."""
    peak = ncp(p, resolution)
    caps = peak - depths
    if resolution == "30r":
        return np.array([capping_energy_rolling(p, c) for c in caps])
    return capping_energy_block(p, caps, RESOLUTION_BLOCK[resolution])


def capturable_depth(ncp_cpd: float, floor_share: float = 0.85) -> float:
    """Largest NCP reduction (fraction of CPD) that still lowers the new-interconnection LLMBD.

    A cap at level c applies to every interval, so it lowers the 12CP demand with the NCP (by P2
    the 12CP demand stays at or below the capped NCP) and the LLMBD falls to max(0.85 CPD, c).
    The capturable depth is therefore NCP - 0.85 CPD, whatever the 12CP demand.
    """
    return max(0.0, ncp_cpd - floor_share)


def binding_term(ncp_cpd: float, cp12_cpd: float, floor_share: float = 0.85) -> str:
    terms = {"contracted_peak_demand": floor_share, "ncp": ncp_cpd, "cp12": cp12_cpd}
    return max(terms, key=lambda k: (terms[k], k == "contracted_peak_demand"))


def expansion_derivative(cp12: float, basis: float, tic: float, c: float = 0.85) -> float:
    """d(billing demand)/d(12CP demand) for an expansion: max(cp12, min(TIC, cp12 + c * basis))."""
    if cp12 >= tic:
        return 1.0
    return 1.0 if cp12 + c * basis < tic else 0.0
