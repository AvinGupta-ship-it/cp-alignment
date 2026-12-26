"""Fig. X9: which deployment rule causes the least damage for the same megawatts.

(a) Median reduction in damages relative to pro rata deployment, over 639 catalog episodes and
    2,000 Monte Carlo draws, for damage-weighted (filled) and cleanest-technology-first (open)
    deployment, by model and fleet total (E31).
(b) February 2021 replay with fuel limits: damages per MWh of avoided firm load shed by rule and
    model for a 71 GW fleet, the planned diesel backup reported to ERCOT (E26).
Inputs: results/e31/h15_decision.csv, results/e26/uri_replay_summary.csv.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from common import FULL_WIDTH, MODEL_COLORS, MODEL_LABELS, ROOT, panel_label, plt, save

FLEETS = ["2GW", "5GW", "10GW", "20GW", "71GW"]
RULES = {
    "pro_rata": "pro rata",
    "cleanest_technology_first": "cleanest\ntechnology",
    "damage_weighted": "damage-\nweighted",
}


def main() -> list[Path]:
    h = pd.read_csv(ROOT / "results/e31/h15_decision.csv")
    u = pd.read_csv(ROOT / "results/e26/uri_replay_summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6))
    ax = axes[0]
    x = np.arange(len(FLEETS))
    for model, color in MODEL_COLORS.items():
        g = h[h["model"] == model].set_index("fleet").loc[FLEETS]
        ax.plot(x, 100 * g["median_reduction"], color=color, marker="o", ms=3.5)
        ax.plot(
            x,
            100 * g["median_reduction_cleanest_tech"],
            color=color,
            marker="o",
            ms=3.5,
            mfc="white",
            ls="--",
            lw=0.8,
        )
        ax.annotate(
            MODEL_LABELS[model],
            (x[-1], 100 * g["median_reduction"].iloc[-1]),
            xytext=(4, 0),
            textcoords="offset points",
            va="center",
            fontsize=6.5,
        )
    ax.axhline(30, color="#777777", ls=":", lw=0.8)
    ax.plot([], [], color="#555555", marker="o", ms=3.5, label="damage-weighted")
    ax.plot(
        [],
        [],
        color="#555555",
        marker="o",
        ms=3.5,
        mfc="white",
        ls="--",
        lw=0.8,
        label="cleanest technology first",
    )
    ax.legend(loc="center right", bbox_to_anchor=(1.0, 0.62))
    ax.set_xticks(x, [f.replace("GW", " GW") for f in FLEETS])
    ax.set_xlabel("fleet backup capacity")
    ax.set_ylabel("damage reduction vs pro rata (%)")
    ax.set_ylim(0, 100)
    ax.set_xlim(-0.3, len(FLEETS) - 0.3)
    ax = axes[1]
    w = 0.26
    v = u[u["fleet"] == "71GW"]
    for i, model in enumerate(MODEL_COLORS):
        g = v[v["model"] == model].set_index("rule").loc[list(RULES)]
        ax.bar(
            np.arange(3) + (i - 1) * w,
            g["damages_per_avoided_mwh"],
            width=w - 0.02,
            color=MODEL_COLORS[model],
            label=MODEL_LABELS[model],
        )
    ax.set_xticks(range(3), list(RULES.values()))
    ax.set_ylabel("damages per avoided MWh (2024 USD)")
    ax.legend(loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.13))
    panel_label(axes[0], "a")
    panel_label(axes[1], "b")
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx9_rules")
    return out


if __name__ == "__main__":
    print(main())
