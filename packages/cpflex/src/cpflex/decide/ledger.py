"""Value ledger of a curtailment path within one billing month.

Each dollar flow appears once: transmission savings from the month's peak window, energy
expenditure avoided at the prices the load is exposed to, and the value of computing
forgone. Rebound and program payments are zero for interruptible loads without programs.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cpflex.decide.policies import DELTA_H

__all__ = ["MonthLedger", "evaluate"]


@dataclass(frozen=True)
class MonthLedger:
    determinant_reduction_mw: float
    curtailed_mwh: float
    transmission_savings: float
    energy_savings: float
    compute_cost: float

    @property
    def net(self) -> float:
        return self.transmission_savings + self.energy_savings - self.compute_cost


def evaluate(
    x: np.ndarray,
    peak_mask: np.ndarray,
    rate_usd_per_mw_yr: float,
    n_peaks: int,
    k: int,
    v: float,
    price: np.ndarray | None = None,
) -> MonthLedger:
    """Ledger for curtailment ``x`` (MW per MW) against the realized peak window
    (``peak_mask`` marks its k intervals; all False for months without a peak under the
    rule)."""
    x = np.asarray(x, dtype=float)
    mask = np.asarray(peak_mask, dtype=bool)
    if int(mask.sum()) not in (0, k):
        raise ValueError(f"peak mask marks {int(mask.sum())} intervals, expected 0 or {k}")
    reduction = float(x[mask].sum() / k)
    energy = float(x.sum() * DELTA_H)
    return MonthLedger(
        determinant_reduction_mw=reduction,
        curtailed_mwh=energy,
        transmission_savings=rate_usd_per_mw_yr / n_peaks * reduction,
        energy_savings=float((x * price).sum() * DELTA_H) if price is not None else 0.0,
        compute_cost=v * energy,
    )
