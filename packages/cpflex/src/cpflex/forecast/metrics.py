"""Scores for probabilistic peak forecasts and alert policies."""

from __future__ import annotations

import numpy as np
from scipy import optimize

__all__ = [
    "brier",
    "calibration_slope",
    "crps_from_quantiles",
    "isotonic_apply",
    "isotonic_fit",
    "log_score",
    "mape",
    "pinball",
]

EPS = 1e-6


def brier(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def log_score(p: np.ndarray, y: np.ndarray) -> float:
    """Mean negative log likelihood (lower is better), probabilities clipped to [1e-6, 1-1e-6]."""
    q = np.clip(p, EPS, 1 - EPS)
    return float(-np.mean(y * np.log(q) + (1 - y) * np.log(1 - q)))


def calibration_slope(p: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Intercept and slope of the logistic recalibration y ~ a + b * logit(p) (b = 1 ideal)."""
    q = np.clip(p, EPS, 1 - EPS)
    x = np.log(q / (1 - q))

    def nll(theta: np.ndarray) -> float:
        z = theta[0] + theta[1] * x
        return float(np.sum(np.logaddexp(0.0, z) - y * z))

    res = optimize.minimize(nll, np.array([0.0, 1.0]), method="BFGS")
    return float(res.x[0]), float(res.x[1])


def pinball(qhat: np.ndarray, y: np.ndarray, qs: np.ndarray) -> float:
    """Mean pinball loss; ``qhat`` has shape (n, len(qs))."""
    d = y[:, None] - qhat
    return float(np.mean(np.maximum(qs * d, (qs - 1) * d)))


def crps_from_quantiles(qhat: np.ndarray, y: np.ndarray, qs: np.ndarray) -> float:
    """CRPS approximated as twice the pinball loss averaged over a dense quantile grid."""
    return 2.0 * pinball(qhat, y, qs)


def mape(f: np.ndarray, y: np.ndarray) -> float:
    ok = np.isfinite(f) & np.isfinite(y) & (y > 0)
    return float(np.mean(np.abs(f[ok] - y[ok]) / y[ok]) * 100)


def isotonic_fit(p: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pool-adjacent-violators fit of y on p; returns knots (p sorted) and fitted values."""
    order = np.argsort(p, kind="mergesort")
    x, t = p[order], y[order].astype(float)
    values, weights, ends = [], [], []
    for i in range(len(t)):
        values.append(t[i])
        weights.append(1.0)
        ends.append(i)
        while len(values) > 1 and values[-2] > values[-1]:
            w = weights[-2] + weights[-1]
            v = (values[-2] * weights[-2] + values[-1] * weights[-1]) / w
            values[-2:] = [v]
            weights[-2:] = [w]
            ends[-2:] = [ends[-1]]
    fitted = np.empty(len(t))
    start = 0
    for v, e in zip(values, ends, strict=True):
        fitted[start : e + 1] = v
        start = e + 1
    return x, fitted


def isotonic_apply(knots: tuple[np.ndarray, np.ndarray], p: np.ndarray) -> np.ndarray:
    x, f = knots
    return np.asarray(np.interp(p, x, f, left=f[0], right=f[-1]), dtype=float)
