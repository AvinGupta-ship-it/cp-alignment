"""Unit constants and conversions.

Demand values are average power over an interval. Rates are annual charges per unit of
billing demand. Incentive densities are expressed per unit of energy (USD/MWh) so that they
can be compared directly with energy prices and the value of compute.
"""

from __future__ import annotations

INTERVAL_MIN = 15
INTERVAL_H = INTERVAL_MIN / 60.0
INTERVALS_PER_HOUR = 60 // INTERVAL_MIN
KW_PER_MW = 1000.0
MONTHS_PER_YEAR = 12


def rate_kw_to_mw(rate_usd_per_kw_yr: float) -> float:
    """Convert an annual rate from USD/kW-yr to USD/MW-yr."""
    return rate_usd_per_kw_yr * KW_PER_MW


def annual_to_monthly(rate_annual: float) -> float:
    """Convert an annual rate to the monthly rate used in TSP tariffs (§25.192(b)(1))."""
    return rate_annual / MONTHS_PER_YEAR


def peak_interval_value_usd_per_mwh(
    rate_usd_per_kw_yr: float, n_peaks: int, intervals_per_peak: int
) -> float:
    """Charge avoided per MWh by removing load in one interval of one selected peak window.

    Equals R_MW / (N k Δ) with R_MW in USD/MW-yr, N peaks per year, k intervals per window
    and Δ the interval length in hours (framework §3).
    """
    if n_peaks <= 0 or intervals_per_peak <= 0:
        raise ValueError("n_peaks and intervals_per_peak must be positive")
    return rate_kw_to_mw(rate_usd_per_kw_yr) / (n_peaks * intervals_per_peak * INTERVAL_H)
