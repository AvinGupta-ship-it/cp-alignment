"""Fig. 3: how much of the incentive can be captured with public information.

(a) Out-of-sample capture-burden curves: share of monthly billing peaks captured against alerts
    per month, at alert budgets of 5, 10, 20 and 40 hours, by rule and month class, for the
    climatology (M0), logistic (M1) and scenario (M2) models (09:00 day-of decision, EIA-930
    forecast, test years 2018-2026).
(b) Attainability alpha (public-information value / perfect-foresight value) by rule and month
    class for a fixed-price contract at three values of lost computing, with 90 %
    year-stratified block-bootstrap intervals (E07 confirmatory configuration).
Inputs: results/e06/table_s7_by_class.csv, results/e07/table_s8.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, panel_label, save

MODELS = {
    "M0": ("climatology (M0)", OKABE_ITO["black"]),
    "M1": ("logistic (M1)", OKABE_ITO["sky"]),
    "M2": ("scenario (M2)", OKABE_ITO["vermillion"]),
}
PANELS = [("4CP", "summer"), ("12CP", "summer"), ("12CP", "winter"), ("12CP", "shoulder")]
V_STYLE = {
    100.0: ("o", OKABE_ITO["blue"]),
    1000.0: ("s", OKABE_ITO["orange"]),
    5000.0: ("^", OKABE_ITO["purple"]),
}


def main(root: Path) -> list[Path]:
    cb = pd.read_csv(root / "results/e06/table_s7_by_class.csv")
    cb = cb[(cb["config"] == "eia930_full") & (cb["decision"] == "day_of_0900")]
    s8 = pd.read_csv(root / "results/e07/table_s8.csv")
    s8 = s8[
        (s8["config"] == "eia930_full")
        & (s8["rates"] == "common")
        & (s8["slots"] == "even")
        & (s8["contract"] == "hedged")
    ]

    fig = plt.figure(figsize=(FULL_WIDTH, 4.3))
    gs = fig.add_gridspec(2, 4, height_ratios=[1.0, 1.05], hspace=0.65, wspace=0.35)
    for j, (rule, cls) in enumerate(PANELS):
        ax = fig.add_subplot(gs[0, j])
        for m, (label, color) in MODELS.items():
            g = cb[(cb["rule"] == rule) & (cb["month_class"] == cls) & (cb["model"] == m)]
            g = g.sort_values("budget")
            ax.plot(g["alerts_per_month"], g["recall"], "-o", ms=2.5, color=color, label=label)
        ax.set_title(f"{rule}, {cls}")
        ax.set_ylim(0, 1)
        ax.set_xlim(0, None)
        ax.set_xlabel("Alerts per month (h)")
        if j == 0:
            ax.set_ylabel("Peaks captured")
            panel_label(ax, "a")
        else:
            ax.set_yticklabels([])
        if (rule, cls) == ("12CP", "winter"):
            ax.legend(loc="upper left", handlelength=1.2)

    ax = fig.add_subplot(gs[1, :])
    cats = [
        ("4CP", "", "alpha_4"),
        ("12CP", "all months", "alpha_12"),
        ("12CP", "summer", "alpha_12_summer"),
        ("12CP", "winter", "alpha_12_winter"),
        ("12CP", "shoulder", "alpha_12_shoulder"),
    ]
    x = np.arange(len(cats))
    for k, (v, (marker, color)) in enumerate(V_STYLE.items()):
        row = s8[s8["v"] == v].iloc[0]
        vals = np.array([row[c] for _, _, c in cats])
        lo = np.array([row[f"{c}_lo90"] for _, _, c in cats])
        hi = np.array([row[f"{c}_hi90"] for _, _, c in cats])
        ax.errorbar(
            x + (k - 1) * 0.18,
            vals,
            yerr=[vals - lo, hi - vals],
            fmt=marker,
            ms=3.5,
            color=color,
            elinewidth=0.8,
            capsize=0,
            label=f"v = {v:,.0f} USD/MWh",
        )
    ax.axhline(0, color=OKABE_ITO["black"], lw=0.5)
    ax.set_xticks(x, [f"{r}\n{c}" if c else f"{r}\nsummer (all)" for r, c, _ in cats])
    ax.set_ylabel(r"Attainability $\alpha$")
    ax.set_ylim(-0.25, 1.05)
    ax.set_title(
        "Share of the perfect-foresight value captured with public information "
        "(fixed-price contract)"
    )
    ax.legend(loc="upper right", ncol=3)
    panel_label(ax, "b")
    return save(fig, root, "fig3_attainability")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
