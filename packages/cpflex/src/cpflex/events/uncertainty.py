"""Proxy-error model and identification probabilities (framework §4.1-4.2).

The 15-minute proxy error is heteroskedastic AR(1) with Student-t innovations:

    eps_t = c * Lhat_t * eta_t,  eta_t = phi * eta_{t-1} + sqrt(1 - phi^2) * xi_t,

with xi_t unit-variance t(nu). The relative scale c comes from the dispersion of percentage
errors at official 4CP intervals; phi is the 15-minute coefficient whose hourly-mean process
reproduces the lag-1 autocorrelation of hourly residuals against the native-load archive; nu
maximizes the likelihood of the standardized official residuals over a grid. Because c also
contains month-level bias, which shifts every window of a month equally, the model overstates
within-month uncertainty and the identification probabilities are conservative.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import signal, stats

__all__ = [
    "ProxyErrorModel",
    "fit_error_model",
    "fit_nu",
    "hourly_lag1",
    "hourly_residual_lag1",
    "identification",
    "phi_from_hourly_lag1",
]

NU_GRID = (3.0, 4.0, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0)
BURN_IN = 64


def hourly_lag1(phi: float) -> float:
    """Lag-1 autocorrelation of hourly means of a unit-variance 15-minute AR(1)."""
    i = np.arange(8)
    cov = phi ** np.abs(i[:, None] - i[None, :])
    var_h = cov[:4, :4].mean()
    cov_h = cov[:4, 4:].mean()
    return float(cov_h / var_h)


def phi_from_hourly_lag1(rho_h: float, tol: float = 1e-10) -> float:
    """Invert :func:`hourly_lag1` by bisection on [0, 1)."""
    if rho_h <= hourly_lag1(0.0):
        return 0.0
    lo, hi = 0.0, 1.0 - 1e-9
    if rho_h >= hourly_lag1(hi):
        return hi
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if hourly_lag1(mid) < rho_h:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def fit_nu(z: np.ndarray, grid: tuple[float, ...] = NU_GRID) -> float:
    """Degrees of freedom maximizing the likelihood of unit-variance t for standardized z."""
    z = np.asarray(z, dtype=float)
    best, best_ll = grid[-1], -np.inf
    for nu in grid:
        scale = np.sqrt((nu - 2.0) / nu)
        ll = float(stats.t.logpdf(z / scale, df=nu).sum() - len(z) * np.log(scale))
        if ll > best_ll:
            best, best_ll = nu, ll
    return best


def hourly_residual_lag1(residual: pd.Series, tz: str = "America/Chicago") -> float:
    """Lag-1 autocorrelation of hourly residuals after removing each local month's mean."""
    local = residual.index.tz_convert(tz)
    month = pd.PeriodIndex(local.tz_localize(None), freq="M")
    demeaned = residual - residual.groupby(month).transform("mean")
    nxt = demeaned.shift(-1)
    consecutive = np.r_[(residual.index[1:] - residual.index[:-1]) == pd.Timedelta(hours=1), False]
    a = demeaned.to_numpy()[consecutive]
    b = nxt.to_numpy()[consecutive]
    return float(np.corrcoef(a, b)[0, 1])


@dataclass(frozen=True)
class ProxyErrorModel:
    rel_sd: float
    phi: float
    nu: float
    hourly_lag1: float
    n_official: int

    def to_dict(self) -> dict[str, float]:
        return asdict(self)

    def innovations(self, shape: tuple[int, int], rng: np.random.Generator) -> np.ndarray:
        if np.isinf(self.nu):
            return np.asarray(rng.standard_normal(shape))
        scale = np.sqrt((self.nu - 2.0) / self.nu)
        return np.asarray(rng.standard_t(self.nu, size=shape) * scale)

    def simulate(self, lhat: np.ndarray, n_draws: int, rng: np.random.Generator) -> np.ndarray:
        """Draws of the error process over ``lhat`` (shape ``(n_draws, len(lhat))``)."""
        n = len(lhat)
        xi = self.innovations((n_draws, n + BURN_IN), rng)
        eta = signal.lfilter([np.sqrt(1.0 - self.phi**2)], [1.0, -self.phi], xi, axis=1)
        eta = np.asarray(eta)[:, BURN_IN:]
        return np.asarray(self.rel_sd * lhat[None, :] * eta)


def fit_error_model(pct_errors: np.ndarray, hourly_residual: pd.Series) -> ProxyErrorModel:
    """Fit (c, phi, nu) from official-interval percentage errors and hourly residuals."""
    e = np.asarray(pct_errors, dtype=float) / 100.0
    e = e[np.isfinite(e)]
    rel_sd = float(np.std(e, ddof=1))
    z = (e - e.mean()) / rel_sd
    rho_h = hourly_residual_lag1(hourly_residual.dropna())
    return ProxyErrorModel(
        rel_sd=rel_sd,
        phi=phi_from_hourly_lag1(rho_h),
        nu=fit_nu(z),
        hourly_lag1=rho_h,
        n_official=len(e),
    )


def identification(
    lhat: np.ndarray,
    window_pos: np.ndarray,
    k: int,
    selected: int,
    model: ProxyErrorModel,
    *,
    n_draws: int,
    rng: np.random.Generator,
    same_day: np.ndarray | None = None,
) -> dict[str, float]:
    """Probability that the selected window remains the month's maximum under proxy error.

    ``lhat`` is the proxy over a contiguous grid; ``window_pos`` gives each candidate window's
    first grid position and ``selected`` the index (into ``window_pos``) of the point-estimate
    window. ``same_day`` optionally flags candidates on the selected window's local day.
    """
    draws = lhat[None, :] + model.simulate(lhat, n_draws, rng)
    win = np.zeros((n_draws, len(window_pos)))
    for j in range(k):
        win += draws[:, window_pos + j]
    win /= k
    arg = win.argmax(axis=1)
    p = float(np.mean(arg == selected))
    out = {
        "p_selected": p,
        "mc_se": float(np.sqrt(p * (1 - p) / n_draws)),
        "p_within_1": float(np.mean(np.abs(window_pos[arg] - window_pos[selected]) <= 1)),
    }
    if same_day is not None:
        out["p_same_day"] = float(np.mean(same_day[arg]))
    return out
