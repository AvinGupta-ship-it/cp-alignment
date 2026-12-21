"""Revenue-requirement allocation, wholesale billing demands and postage-stamp rates."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import pandas as pd

from cpalloc.errors import ReconciliationError, RuleSpecError


@dataclass(frozen=True)
class Allocation:
    """Annual charges of each billed entity under a single rate."""

    rate_usd_per_kw_yr: float
    billing_demand_kw: pd.Series
    charges_usd: pd.Series
    tcos_usd: float
    residual_usd: float

    @property
    def total_billing_demand_kw(self) -> float:
        return math.fsum(self.billing_demand_kw.to_numpy())


def dsp_billing_demand(dsp_cp_kw: float, covered: Iterable[tuple[float, float]] = ()) -> float:
    """DSP billing demand: DSP coincident demand plus LLMBD excess of covered customers.

    ``covered`` yields ``(highest LLMBD in the period, customer 12CP demand)`` pairs
    (§25.192(b)(4), (f)(2)(A)). An LLMBD below the customer's 12CP demand is inconsistent
    with §25.193(f)(2) and raises.
    """
    adds = []
    for llmbd_max, cp12 in covered:
        if llmbd_max < cp12 - 1e-9 * max(1.0, abs(cp12)):
            raise RuleSpecError("LLMBD below 12CP demand is inconsistent with 25.193(f)(2)")
        adds.append(llmbd_max - cp12)
    return math.fsum([dsp_cp_kw, *adds])


def allocate(
    billing_demand_kw: Mapping[str, float] | pd.Series,
    tcos_usd: float,
    *,
    rate_usd_per_kw_yr: float | None = None,
    tolerance_usd: float = 1.0,
) -> Allocation:
    """Allocate a revenue requirement in proportion to billing demand.

    Without ``rate_usd_per_kw_yr`` the rate is TCOS divided by total billing demand and the
    charges must reconcile to TCOS within ``tolerance_usd``. With a published (rounded or
    separately determined) rate, charges use that rate and the residual is reported, not
    forced to zero.
    """
    b = pd.Series(billing_demand_kw, dtype=float)
    if (b < 0).any():
        raise RuleSpecError("billing demands must be non-negative")
    total = math.fsum(b.to_numpy())
    if total <= 0:
        raise RuleSpecError("total billing demand must be positive")
    rate = tcos_usd / total if rate_usd_per_kw_yr is None else rate_usd_per_kw_yr
    if not math.isfinite(rate):
        raise RuleSpecError("rate is not finite; total billing demand is degenerate")
    charges = b * rate
    residual = math.fsum(charges.to_numpy()) - tcos_usd
    if rate_usd_per_kw_yr is None and abs(residual) > tolerance_usd:
        raise ReconciliationError(f"allocation residual {residual:.6f} USD exceeds tolerance")
    return Allocation(rate, b, charges, tcos_usd, residual)


def postage_stamp_rate(tsp_rates_usd_per_kw_yr: Iterable[float]) -> float:
    """ERCOT postage-stamp rate as the sum of TSP rates (§25.192(d)(1))."""
    return math.fsum(tsp_rates_usd_per_kw_yr)


def tsp_rates(tcos_by_tsp_usd: Mapping[str, float], denominator_kw: float) -> pd.Series:
    """Per-TSP rates when each TSP's TCOS is divided by the same ERCOT denominator."""
    if denominator_kw <= 0:
        raise RuleSpecError("denominator must be positive")
    return pd.Series(tcos_by_tsp_usd, dtype=float) / denominator_kw
