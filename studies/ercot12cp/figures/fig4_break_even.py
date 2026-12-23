"""Fig. 4: what values of lost computing make curtailment worthwhile.

(a) Net value per MW-year of a 1 MW interruptible load following the P6 rule, against the value
    of lost computing v, under 4CP and 12CP with perfect foresight and with public information
    (M2iso); triangles mark the break-even v (first v at which the curve's net value turns
    negative, E11), with 90 % intervals for public information.
(b) Covered loads capping their NCP under the LLMBD: break-even v* of each capping depth (E08
    profiles, median over billing periods), with the archetype ranges of v.
(c) Economically capturable slice of contracted demand at v = 250 USD/MWh (median W250, 15-minute
    NCP), by load factor and NCP/CPD.
Inputs: results/e11/fig4_curves.csv, results/e11/summary.json, results/e11/covered_capping.csv,
results/e05/table_s5.csv, results/e08/summary.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, RULE_COLORS, SEQUENTIAL, panel_label, save, summary

LF_ORDER = ["<0.6", "0.6-0.7", "0.7-0.8", "0.8-0.9", ">=0.9"]
N_YEARS = 9  # test years 2018-2026 in the E11 curves
PROFILE_COLORS = {
    "A1": OKABE_ITO["black"],
    "A2": OKABE_ITO["orange"],
    "A3": OKABE_ITO["sky"],
    "A4": OKABE_ITO["green"],
    "A5": OKABE_ITO["purple"],
}


def main(root: Path) -> list[Path]:
    f4 = pd.read_csv(root / "results/e11/fig4_curves.csv")
    be = pd.DataFrame(summary(root, "e11")["break_even"])
    cov = pd.read_csv(root / "results/e11/covered_capping.csv")
    s5 = pd.read_csv(root / "results/e05/table_s5.csv")
    arch = json.loads((root / "results/e08/summary.json").read_text())["config"]["archetypes"]
    vr = {
        a["name"].split("-")[0]: a["v_range"]
        for a in arch
        if a["name"] in ("A1", "A2", "A3-24h", "A4", "A5")
    }

    fig = plt.figure(figsize=(FULL_WIDTH, 2.7))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.1, 1.1, 0.9], wspace=0.5)

    ax = fig.add_subplot(gs[0])
    for rule in ("4CP", "12CP"):
        for info, ls, lab in (("PF", "-", "perfect foresight"), ("public_M2iso", "--", "public")):
            g = f4[(f4["rule"] == rule) & (f4["information"] == info)].sort_values("v")
            ax.plot(
                g["v"],
                g["net"] / N_YEARS / 1000,
                ls=ls,
                color=RULE_COLORS[rule],
                label=f"{rule}, {lab}",
            )
            b = be[(be["rule"] == rule) & (be["information"] == info)].iloc[0]
            ax.plot(
                b["break_even_v"],
                -6,
                marker="^",
                color=RULE_COLORS[rule],
                ms=4,
                mfc="white" if info == "PF" else RULE_COLORS[rule],
                clip_on=False,
            )
            if info != "PF":
                ax.hlines(
                    -6, b["break_even_lo90"], b["break_even_hi90"], color=RULE_COLORS[rule], lw=0.8
                )
    ax.set_xscale("log")
    ax.set_xlim(1, 1e5)
    ax.set_ylim(-10, 85)
    ax.set_xlabel("Value of lost computing v (USD/MWh)")
    ax.set_ylabel("Net value (thousand USD per MW-yr)")
    ax.set_title("Interruptible load, P6 rule")
    ax.legend(loc="upper right", fontsize=5.8)
    panel_label(ax, "a")

    ax = fig.add_subplot(gs[1])
    med = cov.groupby(["profile", "depth"], as_index=False)["v_star"].median()
    for prof, g in med.groupby("profile"):
        ax.plot(g["depth"] * 100, g["v_star"], color=PROFILE_COLORS[prof], label=prof)
    ax.set_yscale("log")
    ax.set_ylim(10, 2e5)
    ax.set_xlim(0, 14)
    for k, (prof, (lo, hi)) in enumerate(vr.items()):
        ax.vlines(10.8 + 0.7 * k, lo, hi, color=PROFILE_COLORS[prof], lw=2.0)
    ax.text(12.2, 13, "archetype\nranges of v", fontsize=5.4, ha="center")
    ax.set_xlabel("NCP cap depth (% of CPD)")
    ax.set_ylabel(r"Break-even $v^*$ (USD/MWh)")
    ax.set_title("Covered loads, NCP cap")
    ax.legend(loc="upper right", ncol=2, fontsize=5.8, handlelength=1.0)
    panel_label(ax, "b")

    ax = fig.add_subplot(gs[2])
    g = s5[s5["resolution"].astype(str) == "15"]
    share = (
        g.pivot_table(
            index="lf_bin", columns="kappa", values="median_w250_avg_cpd", aggfunc="median"
        ).reindex(LF_ORDER)
        * 100
    )
    arr = share.to_numpy()
    ax.imshow(arr, cmap=SEQUENTIAL, vmin=0, vmax=15, aspect="auto", origin="lower")
    ax.set_xticks(range(arr.shape[1]), [f"{k:.2f}" for k in share.columns], rotation=45)
    ax.set_yticks(range(len(LF_ORDER)), LF_ORDER)
    ax.set_xlabel("NCP / CPD")
    ax.set_ylabel("Load factor")
    ax.set_title("Capturable slice at\nv = 250 USD/MWh (% of CPD)")
    for i in range(arr.shape[0]):
        for j in range(arr.shape[1]):
            if np.isfinite(arr[i, j]):
                ax.text(
                    j,
                    i,
                    f"{arr[i, j]:.1f}",
                    ha="center",
                    va="center",
                    fontsize=5.6,
                    color="white" if arr[i, j] < 9 else "black",
                )
    panel_label(ax, "c")
    return save(fig, root, "fig4_break_even")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
