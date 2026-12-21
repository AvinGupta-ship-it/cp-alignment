"""Retail transmission cost recovery factor for IOU DSPs (§25.193(d), framework §2.5)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

import pandas as pd

from cpalloc.errors import RuleSpecError


@dataclass(frozen=True)
class TCRFInputs:
    """Inputs to the semiannual TCRF computation of one DSP.

    ``ntsr_usd_per_kw_yr``: approved wholesale transmission rate of each TSP.
    ``dsp_billing_demand_kw``: the DSP's wholesale billing demand (DSPL).
    ``class_allocator``: class shares of the DSP's demand coincident with the most recent
    12CP intervals, loss-adjusted and including LLMBDs (sum to one).
    ``class_adjustment_usd``: true-up amounts by class.
    ``class_billing_determinants``: class billing units over the recovery period.
    """

    ntsr_usd_per_kw_yr: Mapping[str, float]
    dsp_billing_demand_kw: float
    class_allocator: Mapping[str, float]
    class_adjustment_usd: Mapping[str, float]
    class_billing_determinants: Mapping[str, float]


def tcrf_class_charges(inputs: TCRFInputs, *, allocator_tolerance: float = 1e-9) -> pd.DataFrame:
    """TCRF_c = ([sum_j NTSR_j * DSPL * 1/2 * ALLOC_c] + ADJ_c) / BD_c for each class c."""
    alloc = pd.Series(inputs.class_allocator, dtype=float)
    if abs(math.fsum(alloc.to_numpy()) - 1.0) > allocator_tolerance:
        raise RuleSpecError("class allocators must sum to one")
    classes = alloc.index
    adj = pd.Series(inputs.class_adjustment_usd, dtype=float).reindex(classes, fill_value=0.0)
    bd = pd.Series(inputs.class_billing_determinants, dtype=float).reindex(classes)
    if bd.isna().any() or (bd <= 0).any():
        raise RuleSpecError("every class needs positive billing determinants")
    wholesale = math.fsum(inputs.ntsr_usd_per_kw_yr.values()) * inputs.dsp_billing_demand_kw
    revenue = wholesale * 0.5 * alloc + adj
    return pd.DataFrame(
        {
            "allocator": alloc,
            "revenue_usd": revenue,
            "billing_determinant": bd,
            "tcrf": revenue / bd,
        }
    )
