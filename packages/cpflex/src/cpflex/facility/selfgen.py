"""Transmission value of on-site self-generation under the LLMBD (Proposition P11).

For a covered new interconnection, billing demand is the large-load minimum billing demand
max(0.85 CPD, NCP, 12CP) (16 TAC §25.193(f)(2); the bundled ``ercot_llmbd_2026`` rule). Whether
self-generation lowers it depends on the metering basis of NCP and 12CP:

* gross metering (demand measured before netting on-site generation): self-generation changes
  neither term, so its transmission value is zero;
* net metering (demand at the grid interface): self-generation lowers the 12CP term only through
  the windows it covers, and that term never binds at 15-minute or rolling 30-minute NCP metering
  (parent Proposition P2). Its value therefore equals its effect on the NCP term, which is
  positive only if it lowers the load in every interval that attains the annual NCP and the NCP
  term binds (NCP above 0.85 CPD).

Loads here are interval demands (MW) at the NCP resolution; ``windows`` is a list of index arrays,
one per monthly 12CP window, whose means form the 12CP determinant.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np

from cpalloc.floors import llmbd_new_interconnection
from cpalloc.rules import MinimumBillingDemandRule

__all__ = ["billing_demand", "cp12", "selfgen_value_mw"]

Metering = Literal["gross", "net"]


def cp12(load: np.ndarray, windows: Sequence[np.ndarray]) -> float:
    """Mean over months of the window-mean demand."""
    return float(np.mean([load[w].mean() for w in windows]))


def billing_demand(
    rule: MinimumBillingDemandRule,
    load: np.ndarray,
    windows: Sequence[np.ndarray],
    contracted_peak_demand: float,
) -> float:
    result = llmbd_new_interconnection(
        rule,
        contracted_peak_demand=contracted_peak_demand,
        ncp=float(np.max(load)),
        cp12=cp12(load, windows),
    )
    return float(result.value)


def selfgen_value_mw(
    rule: MinimumBillingDemandRule,
    load: np.ndarray,
    generation: np.ndarray,
    windows: Sequence[np.ndarray],
    contracted_peak_demand: float,
    metering: Metering,
) -> float:
    """Reduction in billing demand (MW) caused by on-site generation ``generation``."""
    if np.any(generation < 0) or np.any(generation > load):
        raise ValueError("generation must lie between zero and the load in every interval")
    base = billing_demand(rule, load, windows, contracted_peak_demand)
    if metering == "gross":
        return 0.0
    return base - billing_demand(rule, load - generation, windows, contracted_peak_demand)
