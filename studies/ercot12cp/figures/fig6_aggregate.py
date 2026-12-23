"""Fig. 6: whether aggregate curtailment lowers the recomputed peak.

(a) Reduction of each month's recomputed 12CP window maximum when D GW of interruptible load
    follows the public P6 rule (open loop, baseline B0), by month class: median over months with
    interquartile band; dashed, the P7 load-duration bound; dotted, the centralized optimum.
(b) Aggregate efficiency gamma (reduction per MW curtailed in the originally identified window)
    with the P7 bound gamma*, medians over months.
(c) Response-aware fixed point: share of curtailed intervals still switching in the last ten
    iterations, for each capacity and initialization; no run converged within 200 iterations.
Inputs: results/e13/month_metrics.csv, results/e13/fixed_point_status.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, panel_label, save

CLASSES = {
    "summer": OKABE_ITO["vermillion"],
    "shoulder": OKABE_ITO["green"],
    "winter": OKABE_ITO["blue"],
}


def main(root: Path) -> list[Path]:
    m = pd.read_csv(root / "results/e13/month_metrics.csv")
    o = m[(m["mode"] == "open_loop") & (m["mix"] == "interruptible") & (m["baseline"] == "B0")]
    fp = pd.read_csv(root / "results/e13/fixed_point_status.csv")

    fig = plt.figure(figsize=(FULL_WIDTH, 2.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.2, 1.0, 0.9], wspace=0.45)

    ax = fig.add_subplot(gs[0])
    for cls, color in CLASSES.items():
        g = o[o["month_class"] == cls].groupby("d_gw")
        q = (
            g["reduction_mw"].agg(
                lo=lambda v: v.quantile(0.25), mid="median", hi=lambda v: v.quantile(0.75)
            )
            / 1000
        )
        q.columns = [0.25, 0.5, 0.75]
        ax.plot(q.index, q[0.5], "-o", ms=2.5, color=color, label=f"{cls}, achieved")
        ax.fill_between(q.index, q[0.25], q[0.75], color=color, alpha=0.15, lw=0)
        ax.plot(q.index, g["bound_reduction_mw"].median() / 1000, "--", color=color, lw=0.8)
        ax.plot(q.index, g["centralized_reduction_mw"].median() / 1000, ":", color=color, lw=0.8)
    ax.plot([], [], "--", color=OKABE_ITO["black"], lw=0.8, label="P7 bound")
    ax.plot([], [], ":", color=OKABE_ITO["black"], lw=0.8, label="centralized optimum")
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
    ax.set_xlabel("Flexible capacity D (GW)")
    ax.set_ylabel("Reduction of recomputed peak (GW)")
    ax.set_title("Open loop, interruptible, 12CP")
    ax.legend(loc="upper left", fontsize=5.6)
    panel_label(ax, "a")

    ax = fig.add_subplot(gs[1])
    for cls, color in CLASSES.items():
        g = o[o["month_class"] == cls].groupby("d_gw")
        ax.plot(
            g["gamma"].median().index, g["gamma"].median(), "-o", ms=2.5, color=color, label=cls
        )
        ax.plot(g["gamma_star"].median().index, g["gamma_star"].median(), "--", color=color, lw=0.8)
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Flexible capacity D (GW)")
    ax.set_ylabel(r"Efficiency $\gamma$ (dashed: $\gamma^*$)")
    ax.set_title("Reduction per MW curtailed")
    ax.legend(loc="upper right", fontsize=5.8)
    panel_label(ax, "b")

    ax = fig.add_subplot(gs[2])
    ax.scatter(fp["d_gw"], fp["flip_share"], s=10, color=OKABE_ITO["purple"], marker="x")
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20], ["1", "2", "5", "10", "20"])
    ax.set_ylim(0, None)
    ax.set_xlabel("Flexible capacity D (GW)")
    ax.set_ylabel("Switching / curtailed intervals")
    n_conv = int((fp["status"] == "converged").sum())
    ax.set_title(f"Fixed point: {n_conv} of {len(fp)} converged")
    panel_label(ax, "c")
    return save(fig, root, "fig6_aggregate")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
