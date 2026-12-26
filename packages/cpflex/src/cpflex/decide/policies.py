"""Curtailment policies for an interruptible load without inter-temporal constraints.

Incentive density (manual §3.2): a load curtailing in interval t avoids R / (N k Delta) USD
per MW-hour if t lies in the peak set, so its expected value given information F is
Pi_t = R / (N k Delta) * Pr(t in P | F). Proposition P6: the optimal policy curtails at full
depth wherever Pi_t + p_t exceeds the value of computing v (p_t is the price of energy the
load is exposed to; zero under a fixed-price hedge) and not elsewhere.
"""

from __future__ import annotations

import numpy as np

__all__ = ["DELTA_H", "incentive_density", "myopic", "perfect_foresight"]

DELTA_H = 0.25


def incentive_density(
    prob: np.ndarray, rate_usd_per_mw_yr: float, n_peaks: int, k: int
) -> np.ndarray:
    """Expected incentive density in USD/MWh."""
    scale = rate_usd_per_mw_yr / (n_peaks * k * DELTA_H)
    return np.asarray(np.asarray(prob, dtype=float) * scale, dtype=float)


def myopic(
    density: np.ndarray, v: float, price: np.ndarray | None = None, depth: float = 1.0
) -> np.ndarray:
    """Curtailment (MW per MW of facility demand) of the P6 rule: full depth where the expected
    marginal benefit is strictly greater than v."""
    benefit = np.asarray(density, dtype=float)
    if price is not None:
        benefit = benefit + np.asarray(price, dtype=float)
    return np.where(benefit > v, depth, 0.0)


def perfect_foresight(
    peak_mask: np.ndarray,
    rate_usd_per_mw_yr: float,
    n_peaks: int,
    k: int,
    v: float,
    price: np.ndarray | None = None,
    depth: float = 1.0,
) -> np.ndarray:
    """P6 applied to the realized peak set (an unattainable benchmark)."""
    pi = incentive_density(np.asarray(peak_mask, dtype=float), rate_usd_per_mw_yr, n_peaks, k)
    return myopic(pi, v, price, depth)
