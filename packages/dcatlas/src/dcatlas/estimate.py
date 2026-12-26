"""Multiple-systems estimation of census coverage with log-linear capture-recapture models.

Each facility has a capture history over k sources. Counts of the 2^k - 1 observed histories are
modeled as Poisson with a log-linear mean in main effects and, optionally, two-source
interactions; the expected count of the unobserved history (all zeros) is exp(intercept). Models
are fitted by iteratively reweighted least squares and compared by AIC; intervals come from a
parametric bootstrap. Heterogeneous catchability that the model does not represent biases the
estimate downward, so results are reported with the size restrictions stated in the census.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

__all__ = ["MSEResult", "fit", "history_counts", "select"]


@dataclass(frozen=True)
class MSEResult:
    sources: tuple[str, ...]
    interactions: tuple[tuple[str, str], ...]
    observed: int
    unseen: float
    total: float
    aic: float
    interval: tuple[float, float]


def history_counts(captured: pd.DataFrame) -> pd.Series:
    """Counts of each observed capture history; ``captured`` has one boolean column per source."""
    k = captured.shape[1]
    hist = captured.astype(int).astype(str).agg("".join, axis=1)
    cells = ["".join(map(str, bits)) for bits in itertools.product([0, 1], repeat=k)][1:]
    return hist.value_counts().reindex(cells, fill_value=0)


def _design(
    cells: list[str], sources: tuple[str, ...], interactions: tuple[tuple[str, str], ...]
) -> np.ndarray:
    idx = {s: i for i, s in enumerate(sources)}
    rows = []
    for c in cells:
        bits = [int(b) for b in c]
        row = [1.0] + [float(b) for b in bits]
        row += [float(bits[idx[a]] * bits[idx[b]]) for a, b in interactions]
        rows.append(row)
    return np.array(rows)


def _fit(x: np.ndarray, y: np.ndarray, iters: int = 100) -> np.ndarray:
    beta = np.zeros(x.shape[1])
    beta[0] = np.log(max(y.mean(), 1e-3))
    for _ in range(iters):
        mu = np.exp(x @ beta)
        w = mu
        z = x @ beta + (y - mu) / mu
        xtw = x.T * w
        step = np.linalg.solve(xtw @ x + 1e-10 * np.eye(x.shape[1]), xtw @ z)
        if np.max(np.abs(step - beta)) < 1e-10:
            beta = step
            break
        beta = step
    return beta


def fit(
    counts: pd.Series,
    sources: tuple[str, ...],
    interactions: tuple[tuple[str, str], ...] = (),
    n_boot: int = 500,
    seed: int = 0,
) -> MSEResult:
    cells = list(counts.index)
    y = counts.to_numpy(dtype=float)
    x = _design(cells, sources, interactions)
    if x.shape[1] >= len(cells) + 1:
        raise ValueError("model has more parameters than identifiable from observed histories")
    beta = _fit(x, y)
    mu = np.exp(x @ beta)
    log_fact = np.array([math.lgamma(v + 1.0) for v in y])
    ll = float(np.sum(y * np.log(np.where(mu > 0, mu, 1e-300)) - mu - log_fact))
    unseen = float(np.exp(beta[0]))
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        yb = rng.poisson(mu)
        boots.append(float(np.exp(_fit(x, yb.astype(float))[0])) + yb.sum())
    lo, hi = np.percentile(boots, [2.5, 97.5])
    n = int(y.sum())
    return MSEResult(
        sources,
        interactions,
        n,
        unseen,
        n + unseen,
        2 * x.shape[1] - 2 * ll,
        (float(lo), float(hi)),
    )


def select(counts: pd.Series, sources: tuple[str, ...], n_boot: int = 500) -> list[MSEResult]:
    """Independence model and every single-interaction model, sorted by AIC."""
    pairs = list(itertools.combinations(sources, 2))
    models: list[tuple[tuple[str, str], ...]] = [()] + [(p,) for p in pairs]
    out = []
    for inter in models:
        try:
            out.append(fit(counts, sources, inter, n_boot=n_boot))
        except (ValueError, np.linalg.LinAlgError):
            continue
    return sorted(out, key=lambda r: r.aic)
