"""cpalloc: clause-traceable coincident-peak transmission cost allocation."""

from cpalloc.allocate import Allocation, allocate, dsp_billing_demand, postage_stamp_rate
from cpalloc.calendars import federal_holidays, nerc_holidays
from cpalloc.determinants import coincident_demand, coincident_demand_range, ncp
from cpalloc.errors import (
    CpallocError,
    DataCompletenessError,
    ReconciliationError,
    RuleSpecError,
)
from cpalloc.floors import FloorResult, llmbd_expansion, llmbd_new_interconnection
from cpalloc.incentive import (
    cp_charge,
    expected_density,
    llmbd_ncp_density,
    perfect_foresight_density,
)
from cpalloc.peaks import (
    PeakSet,
    PeakWindow,
    candidate_windows,
    peakset_from_starts,
    select_peaks,
)
from cpalloc.rules import (
    CoincidentPeakRule,
    MinimumBillingDemandRule,
    RuleSpec,
    bundled,
    load,
    load_cp,
    load_floor,
)

__version__ = "0.1.0"

__all__ = [
    "Allocation",
    "CoincidentPeakRule",
    "CpallocError",
    "DataCompletenessError",
    "FloorResult",
    "MinimumBillingDemandRule",
    "PeakSet",
    "PeakWindow",
    "ReconciliationError",
    "RuleSpec",
    "RuleSpecError",
    "allocate",
    "bundled",
    "candidate_windows",
    "coincident_demand",
    "coincident_demand_range",
    "cp_charge",
    "dsp_billing_demand",
    "expected_density",
    "federal_holidays",
    "llmbd_expansion",
    "llmbd_new_interconnection",
    "llmbd_ncp_density",
    "load",
    "load_cp",
    "load_floor",
    "ncp",
    "nerc_holidays",
    "peakset_from_starts",
    "perfect_foresight_density",
    "postage_stamp_rate",
    "select_peaks",
]
