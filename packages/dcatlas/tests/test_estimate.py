"""Capture-recapture estimation recovers a known population under independence."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from dcatlas import estimate


def test_independent_sources_recover_population() -> None:
    rng = np.random.default_rng(1)
    n_true = 2000
    p = {"a": 0.5, "b": 0.4, "c": 0.3}
    cap = pd.DataFrame({k: rng.random(n_true) < v for k, v in p.items()})
    seen = cap[cap.any(axis=1)]
    counts = estimate.history_counts(seen)
    assert counts.sum() == len(seen) and len(counts) == 7
    res = estimate.fit(counts, ("a", "b", "c"), n_boot=200)
    assert res.total == pytest.approx(n_true, rel=0.08)
    assert res.interval[0] < n_true < res.interval[1]


def test_model_selection_and_identifiability() -> None:
    counts = pd.Series(
        [5, 0, 1, 40, 2, 0, 1], index=["001", "010", "011", "100", "101", "110", "111"]
    )
    models = estimate.select(counts, ("a", "b", "c"), n_boot=50)
    assert models and models[0].aic <= models[-1].aic
    with pytest.raises(ValueError):
        estimate.fit(
            counts, ("a", "b", "c"), (("a", "b"), ("a", "c"), ("b", "c"), ("a", "b")), n_boot=10
        )
