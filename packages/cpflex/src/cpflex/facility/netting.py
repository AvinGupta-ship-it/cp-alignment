"""Netting algebra for co-located load (Proposition P13).

A load L co-located with a host generator G_c is metered either gross (its own consumption) or
net of the host's output. With D_W(x) the mean of x over the 12CP windows W, the determinant is
D_W(L) gross and D_W(max(0, L - G_c)) net. Because L - max(0, L - G) = min(L, G) pointwise for
L, G >= 0, the determinant removed by netting is exactly D_W(min(L, G_c)), which is bounded by
min(D_W(L), D_W(G_c)) and equals D_W(L) when G_c >= L in every window interval. Under revenue
neutrality the network rate rises by the factor sum(D) / (sum(D) - shifted).

Loads are interval demands (MW); ``windows`` is a list of index arrays, one per window.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

__all__ = ["NettingShift", "netting_shift", "rate_factor", "window_mean"]


def window_mean(x: np.ndarray, windows: Sequence[np.ndarray]) -> float:
    """D_W(x): mean over windows of the window-mean of x."""
    if not windows:
        raise ValueError("at least one window is required")
    return float(np.mean([np.asarray(x, dtype=float)[w].mean() for w in windows]))


@dataclass(frozen=True)
class NettingShift:
    """Determinants (MW) of a co-located load under gross and net metering."""

    gross: float
    net: float
    shifted: float
    bound: float

    @property
    def share(self) -> float:
        """Fraction of the gross determinant removed by netting."""
        return self.shifted / self.gross if self.gross > 0 else 0.0


def netting_shift(
    load: np.ndarray, host: np.ndarray, windows: Sequence[np.ndarray]
) -> NettingShift:
    """P13 quantities for interval loads and host output (both >= 0, same length)."""
    load = np.asarray(load, dtype=float)
    host = np.asarray(host, dtype=float)
    if load.shape != host.shape:
        raise ValueError("load and host output must have the same shape")
    if (load < 0).any() or (host < 0).any():
        raise ValueError("load and host output must be non-negative")
    gross = window_mean(load, windows)
    net = window_mean(np.maximum(0.0, load - host), windows)
    shifted = window_mean(np.minimum(load, host), windows)
    return NettingShift(gross, net, shifted, min(gross, window_mean(host, windows)))


def rate_factor(total_determinant: float, shifted: float) -> float:
    """Revenue-neutral rate multiplier sum(D) / (sum(D) - shifted)."""
    if not 0 <= shifted < total_determinant:
        raise ValueError("shifted determinant must lie in [0, total)")
    return total_determinant / (total_determinant - shifted)
