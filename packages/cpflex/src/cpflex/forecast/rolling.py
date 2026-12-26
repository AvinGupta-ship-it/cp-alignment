"""Rolling-origin fits of the peak-probability models (Component C).

For each test year, models are fitted on days before 1 January of that year: climatology on
the full history (it uses no forecast) and the scenario model on days from ``train_start``.
Isotonic recalibration of the scenario model uses only out-of-sample predictions of earlier
test years, so the first test year has none.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import pandas as pd

from cpflex.forecast.daily import Decision
from cpflex.forecast.metrics import isotonic_apply, isotonic_fit
from cpflex.forecast.models import Climatology, ScenarioModel

__all__ = ["YearFit", "budget_threshold", "hour_score_matrix", "rolling_fits"]


@dataclass
class YearFit:
    year: int
    cutoff: pd.Timestamp
    train: pd.DataFrame
    train_f: pd.DataFrame
    test: pd.DataFrame
    m0: Climatology
    m2: ScenarioModel
    knots: tuple[np.ndarray, np.ndarray] | None


def rolling_fits(
    table: pd.DataFrame,
    decision: Decision,
    test_years: range,
    train_start: pd.Timestamp,
    targets_day: bool,
) -> Iterator[YearFit]:
    """Yield one fit per test year; ``test`` carries p_m0, p_m2 and p_m2_iso (NaN without
    recalibration data)."""
    prior: list[pd.DataFrame] = []
    for ty in test_years:
        cutoff = pd.Timestamp(f"{ty}-01-01")
        train = table[table["day"] < cutoff].copy()
        train_f = train[train["day"] >= train_start]
        test = table[table["year"] == ty].copy()
        if test.empty or train["outcome"].sum() == 0:
            continue
        m0 = Climatology().fit(train, decision.hour, decision.offset_days)
        m2 = ScenarioModel().fit(
            train_f, decision.hour, decision.offset_days, cutoff, relative_hours=targets_day
        )
        test["p_m0"] = [m0.prob(r) for _, r in test.iterrows()]
        test["p_m2"] = [m2.prob(r) for _, r in test.iterrows()]
        knots = None
        if prior:
            pr = pd.concat(prior).dropna(subset=["p_m2"])
            knots = isotonic_fit(pr["p_m2"].to_numpy(), pr["y"].to_numpy())
            test["p_m2_iso"] = isotonic_apply(knots, test["p_m2"].to_numpy())
        else:
            test["p_m2_iso"] = np.nan
        prior.append(test[["p_m2", "y"]])
        yield YearFit(ty, cutoff, train, train_f, test, m0, m2, knots)


def hour_score_matrix(model, rows: pd.DataFrame, p: np.ndarray | None = None) -> np.ndarray:  # type: ignore[no-untyped-def]
    """Hour scores (n_rows x 24) of a model; ``p`` overrides the day probabilities (for
    recalibrated variants)."""
    if not len(rows):
        return np.zeros((0, 24))
    if p is None:
        return np.vstack([model.hour_scores(r) for _, r in rows.iterrows()])
    return np.vstack(
        [model.hour_scores(r, p=pi) for (_, r), pi in zip(rows.iterrows(), p, strict=True)]
    )


def budget_threshold(train_scores: np.ndarray, n_months: int, budget: float) -> float:
    """Score threshold that alerts ``budget`` hours per month on average in training: hours
    scoring strictly above it are alerted."""
    flat = np.sort(np.asarray(train_scores, dtype=float).ravel())[::-1]
    n_alert = int(round(budget * n_months))
    if n_alert <= 0 or len(flat) == 0:
        return float("inf")
    return float(flat[min(n_alert, len(flat) - 1)])
