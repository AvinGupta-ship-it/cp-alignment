"""Shared fixtures for the cpalloc test suite."""

from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, settings

from cpalloc import rules

settings.register_profile("dev", max_examples=200, deadline=None)
settings.register_profile(
    "full", max_examples=10_000, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))

TZ = "America/Chicago"


def _find_specs() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "specs" / "rules"
        if candidate.is_dir():
            return candidate
    return rules.BUNDLED_DIR if rules.BUNDLED_DIR.is_dir() else None


SPECS = _find_specs()


@pytest.fixture(scope="session")
def specs_dir() -> Path:
    if SPECS is None:
        pytest.skip("repository rule specifications not available")
    return SPECS


@pytest.fixture(scope="session")
def rule_12cp(specs_dir: Path) -> rules.CoincidentPeakRule:
    return rules.load_cp(specs_dir / "ercot_12cp_2026.yaml")


@pytest.fixture(scope="session")
def rule_4cp(specs_dir: Path) -> rules.CoincidentPeakRule:
    return rules.load_cp(specs_dir / "ercot_4cp.yaml")


@pytest.fixture(scope="session")
def rule_llmbd(specs_dir: Path) -> rules.MinimumBillingDemandRule:
    return rules.load_floor(specs_dir / "ercot_llmbd_2026.yaml")


def one_month_rule(month: int = 7, length_min: int = 30, straddle: str = "month_of_window_start"):
    """A hypothetical single-month rolling-window rule used for fast property tests."""
    return rules.parse(
        {
            "rule_id": f"test_{length_min}min_m{month}",
            "status": "hypothetical",
            "jurisdiction": "test",
            "title": "test rule",
            "citations": [{"register_id": "T", "clause": "test", "status": "test"}],
            "billing_period": {"months": [month], "local_timezone": TZ},
            "interval": {"length_min": length_min, "rolling_step_min": 15, "alignment": "rolling"},
            "peak_selection": {
                "months": [month],
                "quantity": "system demand",
                "measurement_basis": {"value": "test", "interpretation": "test"},
                "tie_rule": {"value": "earliest", "interpretation": "test"},
                "straddle_rule": {"value": straddle, "interpretation": "test"},
            },
            "determinant": {"level": "customer", "aggregation": "mean"},
            "rate": {"numerator": "tcos", "denominator": "sum_dsp_billing_demand"},
        }
    )


def utc_grid(start_local: str, end_local: str) -> pd.DatetimeIndex:
    """UTC interval starts covering local [start, end)."""
    lo = pd.Timestamp(start_local).tz_localize(TZ).tz_convert("UTC")
    hi = pd.Timestamp(end_local).tz_localize(TZ).tz_convert("UTC")
    return pd.date_range(lo, hi, freq="15min", inclusive="left")


def random_series(index: pd.DatetimeIndex, seed: int, scale: float = 100.0) -> pd.Series:
    rng = np.random.default_rng(seed)
    return pd.Series(rng.gamma(2.0, scale / 2.0, size=len(index)), index=index)
