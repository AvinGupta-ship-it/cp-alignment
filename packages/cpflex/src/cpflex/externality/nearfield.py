"""Gaussian-plume screening of short-term ground-level concentrations from engine arrays.

Concentrations follow the steady-state Gaussian plume with ground reflection,

    C(x, y) = Q / (2 pi u sy sz) * exp(-y^2 / (2 sy^2)) * 2 exp(-H^2 / (2 sz^2)),

with Briggs (1973) dispersion coefficients for open-country (rural) or urban terrain and
Pasquill stability classes A-F. Plume rise is neglected (H equals the release height), which
raises ground-level concentrations near the source; building downwash is not modeled, which can
lower or raise them. Results are therefore screening values, labeled as such: they can show that
an exceedance cannot be excluded, not that one occurs (EXTENSION_MANUAL.md, H13).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

__all__ = [
    "Source",
    "Worst",
    "briggs_rise",
    "briggs_sigmas",
    "buoyancy_flux",
    "ground_concentration",
    "ground_concentration_array",
    "max_offsite",
]

_RURAL_Y = {"A": 0.22, "B": 0.16, "C": 0.11, "D": 0.08, "E": 0.06, "F": 0.04}
_URBAN_Y = {"A": 0.32, "B": 0.32, "C": 0.22, "D": 0.16, "E": 0.11, "F": 0.11}


def briggs_sigmas(x_m: np.ndarray, stability: str, urban: bool) -> tuple[np.ndarray, np.ndarray]:
    """Horizontal and vertical dispersion coefficients (m) at downwind distance ``x_m`` > 0."""
    x = np.asarray(x_m, dtype=float)
    s = stability.upper()
    if s not in _RURAL_Y:
        raise ValueError(f"unknown stability class {stability!r}")
    if urban:
        sy = _URBAN_Y[s] * x * (1 + 0.0004 * x) ** -0.5
        if s in "AB":
            sz = 0.24 * x * (1 + 0.001 * x) ** 0.5
        elif s == "C":
            sz = 0.20 * x
        elif s == "D":
            sz = 0.14 * x * (1 + 0.0003 * x) ** -0.5
        else:
            sz = 0.08 * x * (1 + 0.0015 * x) ** -0.5
        return sy, sz
    sy = _RURAL_Y[s] * x * (1 + 0.0001 * x) ** -0.5
    sz = {
        "A": 0.20 * x,
        "B": 0.12 * x,
        "C": 0.08 * x * (1 + 0.0002 * x) ** -0.5,
        "D": 0.06 * x * (1 + 0.0015 * x) ** -0.5,
        "E": 0.03 * x / (1 + 0.0003 * x),
        "F": 0.016 * x / (1 + 0.0003 * x),
    }[s]
    return sy, sz


@dataclass(frozen=True)
class Source:
    """A point release: position (m), release height (m) and emission rate (g/s)."""

    x_m: float
    y_m: float
    height_m: float
    rate_g_s: float


def ground_concentration(
    sources: list[Source],
    receptors_xy: np.ndarray,
    wind_speed_m_s: float,
    wind_to_deg: float,
    stability: str,
    urban: bool,
) -> np.ndarray:
    """Ground-level concentration (ug/m3) at each receptor from all sources.

    ``wind_to_deg`` is the direction the wind blows toward, measured counterclockwise from the
    +x axis. Receptors upwind of a source receive nothing from it.
    """
    if wind_speed_m_s <= 0:
        raise ValueError("wind speed must be positive")
    rx = np.asarray(receptors_xy, dtype=float)
    theta = np.radians(wind_to_deg)
    ux, uy = np.cos(theta), np.sin(theta)
    total = np.zeros(len(rx))
    for src in sources:
        dx, dy = rx[:, 0] - src.x_m, rx[:, 1] - src.y_m
        down = dx * ux + dy * uy
        cross = -dx * uy + dy * ux
        ok = down > 1.0
        if not ok.any():
            continue
        sy, sz = briggs_sigmas(down[ok], stability, urban)
        c = (
            src.rate_g_s
            / (2 * np.pi * wind_speed_m_s * sy * sz)
            * np.exp(-(cross[ok] ** 2) / (2 * sy**2))
            * 2
            * np.exp(-(src.height_m**2) / (2 * sz**2))
        )
        total[ok] += c * 1e6
    return total


STABLE_DTHETA_DZ = {"E": 0.020, "F": 0.035}
"""Potential-temperature gradients (K/m) for stable classes used with Briggs stable rise."""


def buoyancy_flux(exhaust_m3_s: float, exit_temp_k: float, ambient_k: float) -> float:
    """Briggs buoyancy flux F = g * V * (Ts - Ta) / (pi * Ts), m4/s3, for volume flow V."""
    if exit_temp_k <= ambient_k:
        return 0.0
    return 9.81 * exhaust_m3_s * (exit_temp_k - ambient_k) / (np.pi * exit_temp_k)


def briggs_rise(
    x_m: np.ndarray, flux: np.ndarray, wind_speed_m_s: float, stability: str, ambient_k: float
) -> np.ndarray:
    """Buoyant plume rise (m): the transitional rise 1.6 F^(1/3) x^(2/3) / u, capped at the final
    rise (neutral or unstable: 21.425 F^(3/4)/u for F < 55, else 38.71 F^(3/5)/u; stable classes
    E and F: 2.6 (F / (u s))^(1/3) with s = g / Ta * dtheta/dz). Momentum rise is neglected."""
    f = np.asarray(flux, dtype=float)
    x = np.asarray(x_m, dtype=float)
    u = wind_speed_m_s
    trans = 1.6 * np.cbrt(f) * np.power(np.maximum(x, 0.0), 2.0 / 3.0) / u
    final = np.where(f < 55.0, 21.425 * f**0.75 / u, 38.71 * f**0.6 / u)
    st = stability.upper()
    if st in STABLE_DTHETA_DZ:
        s = 9.81 / ambient_k * STABLE_DTHETA_DZ[st]
        final = np.minimum(final, 2.6 * np.cbrt(f / (u * s)))
    out: np.ndarray = np.minimum(trans, final)
    return out


def ground_concentration_array(
    src_xyhq: np.ndarray,
    receptors_xy: np.ndarray,
    wind_speed_m_s: float,
    wind_to_deg: float,
    stability: str,
    urban: bool,
    ambient_k: float = 298.15,
) -> np.ndarray:
    """Vectorized ``ground_concentration`` for sources given as rows (x, y, height, rate) or
    (x, y, height, rate, buoyancy flux); with a flux column, Briggs buoyant rise is added."""
    if wind_speed_m_s <= 0:
        raise ValueError("wind speed must be positive")
    src = np.asarray(src_xyhq, dtype=float)
    rx = np.asarray(receptors_xy, dtype=float)
    flux = src[:, 4] if src.shape[1] > 4 else np.zeros(len(src))
    theta = np.radians(wind_to_deg)
    ux, uy = np.cos(theta), np.sin(theta)
    dx = rx[None, :, 0] - src[:, None, 0]
    dy = rx[None, :, 1] - src[:, None, 1]
    down = dx * ux + dy * uy
    cross = -dx * uy + dy * ux
    ok = down > 1.0
    d = np.where(ok, down, 1.0)
    sy, sz = briggs_sigmas(d, stability, urban)
    h = src[:, 2][:, None] + briggs_rise(d, flux[:, None], wind_speed_m_s, stability, ambient_k)
    q = src[:, 3][:, None]
    c = (
        q
        / (2 * np.pi * wind_speed_m_s * sy * sz)
        * np.exp(-(cross**2) / (2 * sy**2))
        * 2
        * np.exp(-(h**2) / (2 * sz**2))
    )
    out: np.ndarray = np.where(ok, c, 0.0).sum(axis=0) * 1e6
    return out


@dataclass(frozen=True)
class Worst:
    """Largest off-property concentration and the meteorology that produced it."""

    concentration_ug_m3: float
    wind_speed_m_s: float
    direction_deg: float
    stability: str


def max_offsite(
    sources: list[Source],
    inside: Callable[[float, float], bool],
    receptors_xy: np.ndarray,
    wind_speeds: list[float],
    directions_deg: np.ndarray,
    stabilities: list[str],
    urban: bool,
) -> Worst:
    """Largest concentration at receptors outside the property over the meteorology grid."""
    rx = np.asarray(receptors_xy, dtype=float)
    off = rx[~np.array([bool(inside(float(x), float(y))) for x, y in rx])]
    best = Worst(0.0, float("nan"), float("nan"), "")
    for u in wind_speeds:
        for st in stabilities:
            for d in directions_deg:
                c = ground_concentration(sources, off, u, float(d), st, urban)
                if c.size and float(c.max()) > best.concentration_ug_m3:
                    best = Worst(float(c.max()), u, float(d), st)
    return best
