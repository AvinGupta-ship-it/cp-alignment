"""Fig. 9: comparison of allocation designs under equal revenue recovery.

Means over periods 2019-2026 with 90 % intervals from bootstrap draws of periods (10 GW of new
large loads; only they respond; open loop).
(a) Charge of a flat 100 MW load against the charge of the summer-peaking residual class.
(b) Private value per MW of flexible capacity against stress relief (reduction of mean net load
    over the top 1 % of intervals).
(c) Share of bootstrap draws in which the row design dominates the column design on all four
    outcomes; robust dominance requires at least 0.80.
Designs other than 4CP and the adopted 12CP+LLMBD are hypothetical.
Inputs: results/e16/table_s16.csv, results/e16/dominance.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, SEQUENTIAL, panel_label, save

DESIGNS = [
    "4CP",
    "12CP",
    "12CP+LLMBD",
    "12CP-net",
    "stress-weighted",
    "LLMBD-carve-out",
    "LLMBD-100",
    "1CP",
]
COLORS = dict(
    zip(
        DESIGNS,
        [
            OKABE_ITO[c]
            for c in ("orange", "blue", "green", "sky", "vermillion", "purple", "black", "yellow")
        ],
        strict=True,
    )
)
SEED = 2026
N_DRAWS = 2000


def boot(t: pd.DataFrame, col: str) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    rows = []
    for d in DESIGNS:
        v = t[t["design"] == d].sort_values("period")[col].to_numpy()
        draws = v[rng.integers(0, len(v), (N_DRAWS, len(v)))].mean(axis=1)
        lo, hi = np.quantile(draws, [0.05, 0.95])
        rows.append({"design": d, "mean": v.mean(), "lo": lo, "hi": hi})
    return pd.DataFrame(rows).set_index("design")


def scatter(ax: plt.Axes, xs: pd.DataFrame, ys: pd.DataFrame, sx: float, sy: float) -> None:
    for d in DESIGNS:
        x, y = xs.loc[d], ys.loc[d]
        ax.errorbar(
            x["mean"] / sx,
            y["mean"] / sy,
            xerr=[[(x["mean"] - x["lo"]) / sx], [(x["hi"] - x["mean"]) / sx]],
            yerr=[[(y["mean"] - y["lo"]) / sy], [(y["hi"] - y["mean"]) / sy]],
            fmt="o",
            ms=4,
            color=COLORS[d],
            mec=OKABE_ITO["black"],
            mew=0.3,
            elinewidth=0.7,
            capsize=0,
            label=d,
        )


def main(root: Path) -> list[Path]:
    t = pd.read_csv(root / "results/e16/table_s16.csv")
    dom = pd.read_csv(root / "results/e16/dominance.csv")

    fig = plt.figure(figsize=(FULL_WIDTH, 2.9))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.0, 1.05], wspace=0.7)
    ax = fig.add_subplot(gs[0])
    scatter(ax, boot(t, "o3_flat_charge"), boot(t, "o4_residual_charge"), 1e6, 1e9)
    ax.set_xlabel("Flat 100 MW load charge (M USD/yr)")
    ax.set_ylabel("Residual class charge (B USD/yr)")
    ax.set_title("Steady vs summer-peaking load")
    ax.text(0.03, 0.03, "lower is better on both axes", transform=ax.transAxes, fontsize=5.6)
    panel_label(ax, "a")

    ax = fig.add_subplot(gs[1])
    scatter(ax, boot(t, "o1_private_value"), boot(t, "o2_stress_reduction_mw"), 1e3, 1.0)
    ax.axvline(0, color=OKABE_ITO["black"], lw=0.5)
    ax.set_xlabel("Private value (k USD per MW flexible)")
    ax.set_ylabel("Stress relief (MW)")
    ax.set_title("Flexibility value vs stress relief")
    ax.text(
        0.97,
        0.03,
        "higher is better on both axes",
        transform=ax.transAxes,
        fontsize=5.6,
        ha="right",
    )
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(-0.02, -0.2),
        ncol=4,
        fontsize=5.6,
        columnspacing=0.6,
        handletextpad=0.1,
    )
    panel_label(ax, "b")

    ax = fig.add_subplot(gs[2])
    mat = dom.pivot_table(index="design", columns="over", values="share_of_draws").reindex(
        index=DESIGNS, columns=DESIGNS
    )
    arr = mat.to_numpy()
    ax.imshow(arr, cmap=SEQUENTIAL, vmin=0, vmax=1)
    for i in range(len(DESIGNS)):
        for j in range(len(DESIGNS)):
            if i != j:
                ax.text(
                    j, i, f"{arr[i, j]:.2f}", ha="center", va="center", fontsize=4.8, color="white"
                )
    short = ["4CP", "12CP", "12CP+L", "12CP-net", "stress", "carve", "L-100", "1CP"]
    ax.set_xticks(range(len(DESIGNS)), short, rotation=60, fontsize=5.6)
    ax.set_yticks(range(len(DESIGNS)), short, fontsize=5.6)
    ax.set_xlabel("dominated design")
    ax.set_ylabel("dominating design")
    ax.set_title("Dominance frequency")
    panel_label(ax, "c", dx=-40)
    return save(fig, root, "fig9_designs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
