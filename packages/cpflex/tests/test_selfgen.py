"""Proposition P11 property tests against the bundled LLMBD rule."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from cpalloc.rules import bundled, load_floor
from cpflex.facility.selfgen import billing_demand, selfgen_value_mw

RULE = load_floor(bundled("ercot_llmbd_2026"))
N, MONTHS, WIN = 12 * 40, 12, 2


def _windows(starts: list[int]) -> list[np.ndarray]:
    return [np.arange(s, s + WIN) for s in starts]


@st.composite
def cases(draw: st.DrawFn) -> tuple[np.ndarray, list[np.ndarray], np.ndarray, float]:
    seed = draw(st.integers(0, 2**31 - 1))
    rng = np.random.default_rng(seed)
    load = rng.uniform(50.0, 100.0, N)
    starts = [m * 40 + int(rng.integers(0, 40 - WIN)) for m in range(MONTHS)]
    windows = _windows(starts)
    mask = np.zeros(N, dtype=bool)
    for w in windows:
        mask[w] = True
    frac = draw(st.floats(0.0, 1.0))
    gen = np.where(mask, frac * load, 0.0)
    cpd = draw(st.floats(10.0, 130.0))
    return load, windows, gen, cpd


@settings(max_examples=10_000, deadline=None)
@given(cases())
def test_p11_window_generation_acts_only_through_ncp(
    case: tuple[np.ndarray, list[np.ndarray], np.ndarray, float],
) -> None:
    load, windows, gen, cpd = case
    assert selfgen_value_mw(RULE, load, gen, windows, cpd, "gross") == 0.0
    v = selfgen_value_mw(RULE, load, gen, windows, cpd, "net")
    peak_idx = np.flatnonzero(load == load.max())
    covers_every_peak = bool(np.all(gen[peak_idx] > 0))
    if not covers_every_peak or load.max() <= 0.85 * cpd:
        assert v == pytest.approx(0.0, abs=1e-9)
    else:
        floor_after = max(0.85 * cpd, float(np.max(load - gen)))
        assert v == pytest.approx(max(load.max(), 0.85 * cpd) - floor_after, abs=1e-9)


def test_peak_inside_window_gives_ncp_value() -> None:
    load = np.full(N, 80.0)
    windows = _windows([m * 40 + 5 for m in range(MONTHS)])
    load[5] = 100.0
    gen = np.zeros(N)
    gen[5] = 30.0
    assert billing_demand(RULE, load, windows, 50.0) == 100.0
    assert selfgen_value_mw(RULE, load, gen, windows, 50.0, "net") == pytest.approx(20.0)
    with pytest.raises(ValueError):
        selfgen_value_mw(RULE, load, load + 1.0, windows, 50.0, "net")
