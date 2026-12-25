"""E28: near-field 1-hour NO2 screening for simultaneous operation of a campus engine fleet (H13).

Fleet: 68 diesel generators of 2,250 kW each, as published for a Houston campus (register PR-13).
Layout, release height and distance to the property line are not public, so they are envelopes
of an archetype engine yard. NOx emission rate is the Tier 2 limit for NOx plus NMHC (6.4 g/kWh,
register LL-20), an upper bound at rated load. NO2 is NOx times a conversion ratio: 1.0 (EPA Tier 1
full conversion) and 0.5 (the lower bound of the ambient ratio method's range). The background
concentration is not added. Plume rise is either neglected (an upper bound when building downwash is
ignored) or computed with Briggs buoyant rise from the exhaust of a 2,250 ekW Tier 2 generator set
(471.3 C and 507.9 m3/min at the 2,250 ekW rating, Cat 3516C specification sheet LEHE2680-02),
with buoyancy flux scaled by load fraction as an approximation. Downwash from adjacent buildings is
not modeled. Results are screening values (EXTENSION_MANUAL.md, H13): an exceedance
of the 1-hour NO2 standard (100 ppb, 188 ug/m3) in these results means one cannot be excluded.

Usage: python studies/txdc/e28_nearfield_screening.py
"""

from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.externality import buoyancy_flux, ground_concentration_array

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "e28"
UNITS, RATING_KW, EF_G_PER_KWH = 68, 2250.0, 6.4
NAAQS_UG_M3 = 188.0
ROWS, SPACING_M = 4, 8.0
STACK_HEIGHTS_M = (6.0, 12.0)
FENCE_DISTANCES_M = (30.0, 75.0, 150.0)
LOAD_FRACTIONS = (0.5, 1.0)
NO2_RATIOS = (1.0, 0.5)
STABILITIES = ("A", "C", "D", "E", "F")
WIND_SPEEDS = (1.0, 2.0, 4.0)
DIRECTIONS = np.arange(0.0, 360.0, 10.0)
EXHAUST_M3_S, EXHAUST_K, AMBIENT_K = 507.9 / 60.0, 471.3 + 273.15, 303.15
RISE = ("none", "briggs")


def yard(height_m: float, load: float, rise: str) -> np.ndarray:
    per_row = int(np.ceil(UNITS / ROWS))
    pts = [(c * SPACING_M, r * SPACING_M) for r in range(ROWS) for c in range(per_row)][:UNITS]
    xy = np.array(pts) - np.array(pts).mean(axis=0)
    rate = RATING_KW * load * EF_G_PER_KWH / 3600.0
    flux = buoyancy_flux(EXHAUST_M3_S, EXHAUST_K, AMBIENT_K) * load if rise == "briggs" else 0.0
    return np.column_stack(
        [xy, np.full(UNITS, height_m), np.full(UNITS, rate), np.full(UNITS, flux)]
    )


def boundary(src: np.ndarray, offset_m: float, n: int = 240) -> np.ndarray:
    """Receptors on a rectangle ``offset_m`` outside the engine yard and on two outer rings."""
    xmin, ymin = src[:, :2].min(axis=0)
    xmax, ymax = src[:, :2].max(axis=0)
    out = []
    for extra in (0.0, 100.0, 400.0):
        o = offset_m + extra
        t = np.linspace(0, 1, n // 4, endpoint=False)
        x0, x1, y0, y1 = xmin - o, xmax + o, ymin - o, ymax + o
        out += [
            np.column_stack([x0 + (x1 - x0) * t, np.full_like(t, y0)]),
            np.column_stack([np.full_like(t, x1), y0 + (y1 - y0) * t]),
            np.column_stack([x1 - (x1 - x0) * t, np.full_like(t, y1)]),
            np.column_stack([np.full_like(t, x0), y1 - (y1 - y0) * t]),
        ]
    return np.vstack(out)


def main() -> None:
    rows = []
    for h, fence, load, urban, rise in itertools.product(
        STACK_HEIGHTS_M, FENCE_DISTANCES_M, LOAD_FRACTIONS, (True, False), RISE
    ):
        src = yard(h, load, rise)
        rec = boundary(src, fence)
        best: tuple[float, tuple[str, float, float] | None] = (0.0, None)
        exceed_cases = cases = 0
        for st, u, d in itertools.product(STABILITIES, WIND_SPEEDS, DIRECTIONS):
            c = ground_concentration_array(src, rec, u, float(d), st, urban, AMBIENT_K).max()
            cases += 1
            exceed_cases += int(c > NAAQS_UG_M3)
            if c > best[0]:
                best = (float(c), (st, u, float(d)))
        for ratio in NO2_RATIOS:
            no2 = best[0] * ratio
            rows.append(
                {
                    "stack_height_m": h,
                    "fence_distance_m": fence,
                    "load_fraction": load,
                    "dispersion": "urban" if urban else "rural",
                    "plume_rise": rise,
                    "no2_to_nox": ratio,
                    "max_nox_ug_m3": best[0],
                    "max_no2_ug_m3": no2,
                    "exceeds_1h_no2_naaqs": no2 > NAAQS_UG_M3,
                    "worst_stability": best[1][0] if best[1] else "",
                    "worst_wind_m_s": best[1][1] if best[1] else float("nan"),
                    "share_met_cases_nox_above_188": exceed_cases / cases,
                }
            )
    df = pd.DataFrame(rows)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(RESULTS / "screening.csv", index=False)
    summary = {
        "configurations": len(df),
        "configurations_exceeding": int(df["exceeds_1h_no2_naaqs"].sum()),
        "min_max_no2_ug_m3": df["max_no2_ug_m3"].min(),
        "max_max_no2_ug_m3": df["max_no2_ug_m3"].max(),
        "total_nox_g_s_full_load": UNITS * RATING_KW * EF_G_PER_KWH / 3600.0,
    }
    pd.Series(summary).to_csv(RESULTS / "summary.csv", header=["value"])
    print(pd.Series(summary).to_string())
    print(
        df.groupby(["fence_distance_m", "no2_to_nox"])["max_no2_ug_m3"].agg(["min", "max"]).round(0)
    )


if __name__ == "__main__":
    main()
