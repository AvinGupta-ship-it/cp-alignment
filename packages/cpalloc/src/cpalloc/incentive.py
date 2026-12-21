"""Temporal incentive density of coincident-peak and minimum-billing-demand charges.

The incentive density at interval t is the charge avoided per MWh of load removed in t,
holding everything else fixed (framework §3). It is the subgradient of a piecewise-linear
charge function, so the closed forms below are cross-checked against finite differences of
:func:`cp_charge` in the test suite.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from cpalloc.determinants import NCPResolution, coincident_demand, ncp
from cpalloc.errors import RuleSpecError
from cpalloc.peaks import PeakSet
from cpalloc.timeclock import STEP, validate_index
from cpalloc.units import INTERVAL_H, peak_interval_value_usd_per_mwh, rate_kw_to_mw


def cp_charge(load_mw: pd.Series, peaks: PeakSet, rate_usd_per_kw_yr: float) -> float:
    """Annual coincident-peak charge (USD) of a load at fixed system peaks."""
    return rate_kw_to_mw(rate_usd_per_kw_yr) * coincident_demand(load_mw, peaks)


def perfect_foresight_density(
    index: pd.DatetimeIndex, peaks: PeakSet, rate_usd_per_kw_yr: float
) -> pd.Series:
    """Incentive density (USD/MWh) when the peak windows are known in advance."""
    idx = validate_index(index)
    value = peak_interval_value_usd_per_mwh(
        rate_usd_per_kw_yr, peaks.n_peaks, peaks.intervals_per_window
    )
    out = pd.Series(0.0, index=idx)
    for w in peaks.windows:
        hit = w.interval_starts.intersection(idx)
        out.loc[hit] += value
    return out


def expected_density(
    peak_probability: pd.Series,
    rate_usd_per_kw_yr: float,
    *,
    n_peaks: int,
    intervals_per_peak: int,
) -> pd.Series:
    """Expected incentive density given interval peak-membership probabilities.

    ``peak_probability[t]`` is Pr(t belongs to the realized peak set | information). The
    integral of the result over the year equals R_MW times the expected number of peak
    intervals divided by N k, so it equals R_MW when probabilities are coherent (P3).
    """
    p = peak_probability.astype(float)
    if ((p < 0) | (p > 1)).any():
        raise RuleSpecError("probabilities must lie in [0, 1]")
    return p * peak_interval_value_usd_per_mwh(rate_usd_per_kw_yr, n_peaks, intervals_per_peak)


def llmbd_ncp_density(
    load_mw: pd.Series,
    rate_usd_per_kw_yr: float,
    *,
    floor_without_ncp_mw: float,
    resolution: NCPResolution = "15",
) -> pd.Series:
    """Incentive density of the NCP term of a new-interconnection LLMBD.

    Nonzero only when the NCP exceeds every other floor term (``floor_without_ncp_mw``,
    the larger of 0.85 CPD and 12CP demand). At 15-minute resolution the density is R_MW/Δ at
    the NCP interval; at rolling 30-minute resolution R_MW/(2Δ) on both intervals of the
    maximizing pair. Ties are reported by assigning the density to the earliest maximizer.
    """
    s = pd.Series(load_mw.to_numpy(dtype=float), index=validate_index(load_mw.index))
    out = pd.Series(0.0, index=s.index)
    peak = ncp(s, resolution)
    if peak <= floor_without_ncp_mw:
        return out
    r_mw = rate_kw_to_mw(rate_usd_per_kw_yr)
    if resolution == "15":
        out.iloc[int(np.argmax(s.to_numpy()))] = r_mw / INTERVAL_H
        return out
    if resolution == "30r":
        pair = ((s + s.shift(-1)) / 2.0).iloc[:-1]
        consecutive = (s.index[1:] - s.index[:-1]) == STEP
        pair = pair[consecutive]
        t0 = pair.idxmax()
        out.loc[[t0, t0 + STEP]] = r_mw / (2 * INTERVAL_H)
        return out
    raise RuleSpecError(f"closed-form density not implemented for resolution {resolution}")
