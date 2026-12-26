"""Facility power profiles (framework §6.1).

P_t = PUE(T_t) * [P_idle + (P_max - P_idle) * u_t] + P_aux, PUE(T) = PUE0 + beta * (T - T0)^+.

Profiles are returned normalized to a 15-minute maximum of one, so that the non-coincident
peak relative to contracted peak demand (kappa = NCP / CPD) is applied as a separate scale.
Utilization patterns are scenario constructions spanning flat, diurnal, weekly, persistent
noise and on-off training-like operation; they are not estimates of any facility.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy import signal

__all__ = [
    "FacilityParams",
    "UTILIZATION_PROFILES",
    "facility_profile",
    "temperature_15min",
    "utilization",
]

TZ = "America/Chicago"

UTILIZATION_PROFILES: dict[str, dict[str, float]] = {
    "flat": {"mean": 0.90, "noise_sd": 0.01},
    "diurnal_low": {"mean": 0.75, "amplitude": 0.05},
    "diurnal_mid": {"mean": 0.65, "amplitude": 0.15},
    "diurnal_high": {"mean": 0.55, "amplitude": 0.30},
    "weekly": {"mean": 0.65, "amplitude": 0.15, "weekend_drop": 0.10},
    "noisy_low": {"mean": 0.80, "noise_sd": 0.05},
    "noisy_high": {"mean": 0.60, "noise_sd": 0.15},
    "on_off": {"high": 0.95, "low": 0.30, "mean_on_h": 72.0, "mean_off_h": 12.0},
}
NOISE_PHI = 0.995  # 15-minute persistence of utilization noise
DIURNAL_PEAK_HOUR = 15.0


@dataclass(frozen=True)
class FacilityParams:
    pue0: float
    beta: float
    idle_share: float
    utilization: str
    t0: float = 20.0
    aux_share: float = 0.0
    extra: dict[str, float] = field(default_factory=dict)


def utilization(index: pd.DatetimeIndex, name: str, rng: np.random.Generator) -> np.ndarray:
    """Utilization u_t in [0, 1] on a 15-minute UTC index."""
    p = UTILIZATION_PROFILES[name]
    local = index.tz_convert(TZ)
    hour = local.hour.to_numpy() + local.minute.to_numpy() / 60.0
    n = len(index)
    if name == "on_off":
        u = np.empty(n)
        i, on = 0, True
        while i < n:
            mean_h = p["mean_on_h"] if on else p["mean_off_h"]
            length = max(1, int(round(rng.exponential(mean_h) * 4)))
            u[i : i + length] = p["high"] if on else p["low"]
            i += length
            on = not on
        return np.asarray(u)
    u = np.full(n, p["mean"])
    if "amplitude" in p:
        u += p["amplitude"] * np.cos(2 * np.pi * (hour - DIURNAL_PEAK_HOUR) / 24.0)
    if "weekend_drop" in p:
        u -= p["weekend_drop"] * (local.day_of_week.to_numpy() >= 5)
    if "noise_sd" in p:
        xi = rng.standard_normal(n + 256)
        eta = signal.lfilter([np.sqrt(1 - NOISE_PHI**2)], [1.0, -NOISE_PHI], xi)[256:]
        u += p["noise_sd"] * eta
    return np.asarray(np.clip(u, 0.0, 1.0), dtype=float)


def facility_profile(temp_c: np.ndarray, util: np.ndarray, params: FacilityParams) -> np.ndarray:
    """Facility power shape normalized to a maximum of one."""
    pue = params.pue0 + params.beta * np.maximum(temp_c - params.t0, 0.0)
    it = params.idle_share + (1.0 - params.idle_share) * util
    power = pue * it + params.aux_share
    return np.asarray(power / np.nanmax(power))


def temperature_15min(hourly: pd.Series, index: pd.DatetimeIndex) -> np.ndarray:
    """Hourly temperature placed on a 15-minute index by time interpolation, with remaining
    gaps filled from the same local month and hour of day."""
    s = hourly.sort_index()
    grid = s.index.union(index)
    t = s.reindex(grid).interpolate(method="time", limit=8, limit_area="inside").reindex(index)
    if t.isna().any():
        local = index.tz_convert(TZ)
        clim = t.groupby([local.month, local.hour]).transform("mean")
        t = t.fillna(clim)
    return np.asarray(t, dtype=float)
