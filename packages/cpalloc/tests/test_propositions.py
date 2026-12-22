"""Propositions P1, P2', P4, P5 and P9 of the mathematical framework (§11) as identities.

P2 and P3 are in ``test_properties.py``; P6-P8 are in the cpflex test suite
(``test_propositions_flex.py``, ``test_decide.py``, ``test_aggregate.py``).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest
from conftest import utc_grid
from hypothesis import given, settings
from hypothesis import strategies as st

from cpalloc import allocate, coincident_demand, cp_charge, llmbd_expansion, select_peaks
from cpalloc.peaks import PeakSet
from cpalloc.rules import CoincidentPeakRule
from cpalloc.units import rate_kw_to_mw

YEAR_IDX = utc_grid("2023-10-01", "2024-10-02")
seeds = st.integers(min_value=0, max_value=2**32 - 1)


def seasonal_system(seed: int, summer_amplitude: float = 15_000.0) -> pd.Series:
    """Synthetic system demand (MW): annual cycle peaking in late July, a daily cycle and noise."""
    rng = np.random.default_rng(seed)
    local = YEAR_IDX.tz_convert("America/Chicago")
    doy = local.day_of_year.to_numpy()
    hod = local.hour.to_numpy() + local.minute.to_numpy() / 60.0
    base = (
        50_000.0
        + summer_amplitude * np.cos(2 * np.pi * (doy - 205) / 365.25)
        + 6_000.0 * np.cos(2 * np.pi * (hod - 17) / 24)
        + rng.normal(0.0, 1_500.0, len(YEAR_IDX))
    )
    return pd.Series(base, index=YEAR_IDX)


def peaks_for(system: pd.Series, rule: CoincidentPeakRule) -> PeakSet:
    return select_peaks(system, rule, 2024)


@settings(max_examples=50)  # each example selects a full year of peaks
@given(seeds, st.floats(min_value=0.1, max_value=50.0))
def test_p1_dilution_invariance(rule_4cp, rule_12cp, seed, mw):
    """Removing a constant MW from every peak interval saves R_MW per MW under any N and k."""
    system = seasonal_system(seed)
    load = pd.Series(np.random.default_rng(seed + 1).gamma(4.0, 25.0, len(YEAR_IDX)), YEAR_IDX)
    rate = 75.52727
    for rule in (rule_4cp, rule_12cp):
        peaks = peaks_for(system, rule)
        reduced = load.copy()
        reduced[peaks.interval_starts()] -= mw
        saving = cp_charge(load, peaks, rate) - cp_charge(reduced, peaks, rate)
        assert saving == pytest.approx(rate_kw_to_mw(rate) * mw, rel=1e-10)


@given(
    st.floats(min_value=0.0, max_value=500.0),
    st.floats(min_value=0.0, max_value=500.0),
    st.floats(min_value=1.0, max_value=800.0),
)
def test_p2prime_expansion_derivative(rule_llmbd, cp12, basis, tic):
    """Expansion LLMBD: slope 1 in the 12CP demand unless the TIC cap binds below TIC."""
    c = rule_llmbd.floors.expansion.cpd_coefficient
    eps = 1e-6
    gap_cap = tic - (cp12 + c * basis)
    if min(abs(gap_cap), abs(tic - cp12)) < 1e-3:
        return  # too close to a kink for a one-sided difference

    def value(d: float) -> float:
        return llmbd_expansion(
            rule_llmbd,
            cp12=d,
            contracted_peak_demand_basis=basis,
            total_interconnection_capacity=tic,
        ).value

    slope = (value(cp12 + eps) - value(cp12)) / eps
    if gap_cap > 0:
        assert slope == pytest.approx(1.0, abs=1e-6)
    elif cp12 < tic:
        assert slope == pytest.approx(0.0, abs=1e-6)
    else:
        assert slope == pytest.approx(1.0, abs=1e-6)


@settings(max_examples=50)  # each example selects a full year of peaks
@given(seeds, st.floats(min_value=1.0, max_value=5_000.0), st.floats(min_value=1e8, max_value=1e10))
def test_p4_revenue_neutral_rate_ratio(rule_4cp, rule_12cp, seed, flat_mw, tcos):
    """A flat load pays TCOS * l / sum B under each rule; 12CP costs it more when the monthly
    window peaks average below the summer interval peaks."""
    system = seasonal_system(seed)
    p4, p12 = peaks_for(system, rule_4cp), peaks_for(system, rule_12cp)
    flat = pd.Series(flat_mw, index=YEAR_IDX)
    rest = system - flat
    charges = {}
    totals = {}
    for name, peaks in (("4CP", p4), ("12CP", p12)):
        b = {"flat": coincident_demand(flat, peaks), "rest": coincident_demand(rest, peaks)}
        a = allocate(b, tcos, tolerance_usd=1e-6 * tcos)
        charges[name] = float(a.charges_usd["flat"])
        totals[name] = a.total_billing_demand_kw
        assert charges[name] == pytest.approx(tcos * flat_mw / totals[name], rel=1e-9)
    assert charges["12CP"] / charges["4CP"] == pytest.approx(totals["4CP"] / totals["12CP"])
    summer_interval_peaks = [system[w.interval_starts].mean() for w in p4.windows]
    window_peaks = [system[w.interval_starts].mean() for w in p12.windows]
    if np.mean(window_peaks) < np.mean(summer_interval_peaks):
        assert charges["12CP"] > charges["4CP"]
    # a 30-minute window mean never exceeds the month's 15-minute maximum
    local = system.index.tz_convert("America/Chicago")
    for w in p12.windows:
        m = w.interval_starts.tz_convert("America/Chicago")[0].month
        assert system[w.interval_starts].mean() <= system[local.month == m].max() + 1e-9


@given(
    st.lists(st.floats(min_value=10.0, max_value=1e5), min_size=2, max_size=20),
    st.floats(min_value=0.0, max_value=5e4),
    st.floats(min_value=1e8, max_value=1e10),
)
def test_p5_floors_in_denominator(demands, excess, tcos):
    """LLMBD excess A enters the denominator: non-covered charges fall by R0 B_k A/(D+A)."""
    names = [f"dsp{i}" for i in range(len(demands))]
    b0 = dict(zip(names, demands, strict=True))
    d = math.fsum(demands)
    r0 = tcos / d
    b1 = dict(b0)
    b1["dsp0"] = b0["dsp0"] + excess  # the covered customer's DSP carries its LLMBD excess
    a0 = allocate(b0, tcos, tolerance_usd=1e-6 * tcos)
    a1 = allocate(b1, tcos, tolerance_usd=1e-6 * tcos)
    assert a1.rate_usd_per_kw_yr == pytest.approx(tcos / (d + excess), rel=1e-12)
    h = max(1e-6 * (d + excess), 1e-3)
    fd = (tcos / (d + excess + h) - tcos / (d + excess)) / h
    assert fd == pytest.approx(-tcos / (d + excess) ** 2, rel=1e-4)
    for k in names[1:]:
        fall = a0.charges_usd[k] - a1.charges_usd[k]
        assert fall == pytest.approx(r0 * b0[k] * excess / (d + excess), rel=1e-9, abs=1e-6)
    assert math.fsum(a1.charges_usd.to_numpy()) == pytest.approx(tcos, rel=1e-12)
    # the covered customer pays R (LLMBD - 12CP demand) on top of its 12CP share at the new rate
    extra = a1.charges_usd["dsp0"] - a1.rate_usd_per_kw_yr * b0["dsp0"]
    assert extra == pytest.approx(a1.rate_usd_per_kw_yr * excess, rel=1e-9, abs=1e-6)


@settings(max_examples=50)  # each example selects a full year of peaks
@given(seeds, st.integers(min_value=2, max_value=12), st.floats(min_value=1e8, max_value=1e10))
def test_p9_transfer_neutrality(rule_4cp, rule_12cp, seed, n_customers, tcos):
    """With identical load paths, charge differences between rules are transfers summing to 0."""
    system = seasonal_system(seed)
    shares = np.random.default_rng(seed + 3).dirichlet(np.ones(n_customers))
    noise = np.random.default_rng(seed + 4).normal(0.0, 0.02, (n_customers, len(YEAR_IDX)))
    w = np.clip(shares[:, None] * (1.0 + noise), 0.0, None)
    w = w / w.sum(axis=0)
    loads = {f"c{i}": pd.Series(system.to_numpy() * w[i], index=YEAR_IDX) for i in range(len(w))}
    charges = []
    for rule in (rule_4cp, rule_12cp):
        peaks = peaks_for(system, rule)
        b = {name: coincident_demand(load, peaks) for name, load in loads.items()}
        charges.append(allocate(b, tcos, tolerance_usd=1e-6 * tcos).charges_usd)
    diff = charges[1] - charges[0]
    assert math.fsum(diff.to_numpy()) == pytest.approx(0.0, abs=1e-6 * tcos)
