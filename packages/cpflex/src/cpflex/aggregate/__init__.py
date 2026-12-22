"""Component F: aggregation, endogenous peak displacement and grid alignment."""

from cpflex.aggregate.peaks import (
    MonthWindows,
    centralized_min_max,
    energy_floor,
    month_windows,
    p7_floor,
    recomputed_peak,
)

__all__ = [
    "MonthWindows",
    "centralized_min_max",
    "energy_floor",
    "month_windows",
    "p7_floor",
    "recomputed_peak",
]
