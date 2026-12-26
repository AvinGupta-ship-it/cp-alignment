"""Fig. X7: what happens at the fence line.

(a) Hourly maximum modeled 1-hour NO2 beyond each receptor ring for the archetype campus in the
    catalog's shortage hours, 2015-2023 (AERMOD 26135, ARM2, PRIME downwash; primary
    configuration): median (solid) and 90th percentile (dashed) by meteorological site, with the
    1-hour standard (188 ug/m3).
(b) Share of shortage hours above the standard beyond a 75 m property line, by configuration and
    meteorological site; dotted line, the H13 threshold (50 %).
Inputs: results/e28/aermod_ring_quantiles.csv, results/e28/aermod_summary.csv.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, ROOT, panel_label, plt, save

SITE_COLORS = {"DFW": OKABE_ITO["blue"], "SAT": OKABE_ITO["vermillion"]}
SITE_LABELS = {"DFW": "Dallas-Fort Worth", "SAT": "San Antonio"}
CONFIGS = {
    "primary": "primary",
    "stack_6m": "6 m stacks",
    "half_load": "half load",
    "urban": "urban dispersion",
}


def main() -> list[Path]:
    q = pd.read_csv(ROOT / "results/e28/aermod_ring_quantiles.csv")
    s = pd.read_csv(ROOT / "results/e28/aermod_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6))
    ax = axes[0]
    for site, color in SITE_COLORS.items():
        g = q[(q["config"] == "primary") & (q["site"] == site)].sort_values("ring_m")
        ax.plot(
            g["ring_m"], g["median_ug_m3"], color=color, marker="o", ms=3, label=SITE_LABELS[site]
        )
        ax.plot(g["ring_m"], g["p90_ug_m3"], color=color, ls="--", lw=0.8)
    ax.axhline(188, color="black", lw=0.8, ls=":")
    ax.annotate(
        "1-hour standard (188)",
        (1000, 188),
        xytext=(0, 3),
        textcoords="offset points",
        fontsize=6.5,
        ha="right",
    )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_ylim(100, 10_000)
    ax.set_yticks([100, 300, 1000, 3000, 10_000], ["100", "300", "1,000", "3,000", "10,000"])
    ax.minorticks_off()
    ax.set_xticks([30, 75, 150, 300, 600, 1000], ["30", "75", "150", "300", "600", "1,000"])
    ax.set_xlabel("distance beyond hall and engine yard (m)")
    ax.set_ylabel("modeled hourly maximum NO$_2$ (µg/m$^3$)")
    ax.plot([], [], color="#555555", label="median")
    ax.plot([], [], color="#555555", ls="--", lw=0.8, label="90th percentile")
    ax.legend(loc="upper right", fontsize=6.5)
    ax = axes[1]
    x = np.arange(len(CONFIGS))
    w = 0.36
    for j, (site, color) in enumerate(SITE_COLORS.items()):
        g = s[(s["site"] == site) & (s["fence_m"] == 75.0)].set_index("config").loc[list(CONFIGS)]
        ax.bar(
            x + (j - 0.5) * w,
            100 * g["share_above"],
            width=w - 0.03,
            color=color,
            label=SITE_LABELS[site],
        )
    ax.axhline(50, color="#777777", ls=":", lw=0.8, zorder=3)  # H13 threshold
    ax.set_xticks(x, list(CONFIGS.values()))
    ax.set_ylabel("shortage hours above standard,\nmodeled (%)")
    ax.set_ylim(0, 100)
    panel_label(axes[0], "a")
    panel_label(axes[1], "b")
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx7_fenceline")
    return out


if __name__ == "__main__":
    print(main())
