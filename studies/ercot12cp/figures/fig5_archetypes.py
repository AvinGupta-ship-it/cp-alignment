"""Fig. 5: how facility archetypes differ under identical tariffs.

(a, b) Net value per MW of contracted demand per year under 4CP and 12CP with public information
    and each archetype's central value of lost computing, for a fixed-price contract (a) and
    real-time exposure (b); points are medians over test years 2018-2026, bars interquartile
    ranges.
(c) Energy per MW-year: work lost, work deferred, and rebound (fixed-price contract, public
    information; medians over years).
(d) Net value of deferral minus curtailment without recovery for the same facility (median and
    interquartile range over years, public information).
Inputs: results/e08/annual_values.csv, results/e10/table_deferral_vs_loss.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, RULE_COLORS, panel_label, save

ARCHS = ["A0", "A1", "A2", "A3-6h", "A3-24h", "A3-72h", "A4", "A5"]


def dotrange(ax: plt.Axes, df: pd.DataFrame, col: str, scale: float) -> None:
    x = np.arange(len(ARCHS))
    for k, rule in enumerate(("4CP", "12CP")):
        q = (
            df[df["rule"] == rule]
            .groupby("archetype")[col]
            .agg(q25=lambda v: v.quantile(0.25), q50="median", q75=lambda v: v.quantile(0.75))
            .reindex(ARCHS)
            / scale
        )
        q.columns = [0.25, 0.5, 0.75]
        xx = x + (k - 0.5) * 0.28
        ax.errorbar(
            xx,
            q[0.5],
            yerr=[q[0.5] - q[0.25], q[0.75] - q[0.5]],
            fmt="o",
            ms=3,
            color=RULE_COLORS[rule],
            elinewidth=0.9,
            capsize=0,
            label=rule,
        )
    ax.axhline(0, color=OKABE_ITO["black"], lw=0.5)
    ax.set_xticks(x, ARCHS, rotation=45)


def main(root: Path) -> list[Path]:
    av = pd.read_csv(root / "results/e08/annual_values.csv")
    av = av[
        (av["v_case"] == "central") & (av["information"] == "public") & av["archetype"].isin(ARCHS)
    ]
    dv = pd.read_csv(root / "results/e10/table_deferral_vs_loss.csv")
    dv = dv[dv["information"] == "public"]

    fig = plt.figure(figsize=(FULL_WIDTH, 4.6))
    gs = fig.add_gridspec(2, 2, hspace=0.7, wspace=0.3)
    for j, (contract, title) in enumerate(
        (("hedged", "Fixed-price contract"), ("exposed", "Real-time exposure"))
    ):
        ax = fig.add_subplot(gs[0, j])
        dotrange(ax, av[av["contract"] == contract], "net", 1000)
        ax.set_ylabel("Net value (k USD per MW-yr)")
        ax.set_title(title)
        ax.legend(loc="upper left")
        panel_label(ax, "ab"[j])

    ax = fig.add_subplot(gs[1, 0])
    h = av[av["contract"] == "hedged"]
    x = np.arange(len(ARCHS))
    for k, rule in enumerate(("4CP", "12CP")):
        m = (
            h[h["rule"] == rule]
            .groupby("archetype")[["lost_mwh", "deferred_mwh", "rebound_mwh"]]
            .median()
            .reindex(ARCHS)
        )
        xx = x + (k - 0.5) * 0.36
        ax.bar(
            xx,
            m["lost_mwh"],
            width=0.34,
            color=OKABE_ITO["vermillion"],
            edgecolor=RULE_COLORS[rule],
            lw=0.8,
            label="lost" if k == 0 else None,
        )
        ax.bar(
            xx,
            m["deferred_mwh"],
            bottom=m["lost_mwh"],
            width=0.34,
            color=OKABE_ITO["sky"],
            edgecolor=RULE_COLORS[rule],
            lw=0.8,
            label="deferred" if k == 0 else None,
        )
        ax.bar(
            xx,
            -m["rebound_mwh"],
            width=0.34,
            color=OKABE_ITO["yellow"],
            edgecolor=RULE_COLORS[rule],
            lw=0.8,
            label="rebound (negative)" if k == 0 else None,
        )
    ax.axhline(0, color=OKABE_ITO["black"], lw=0.5)
    ax.set_xticks(x, ARCHS, rotation=45)
    ax.set_ylabel("MWh per MW-yr")
    ax.set_title("Energy moved (left bar 4CP, right bar 12CP)")
    ax.legend(loc="lower left", ncol=3, fontsize=5.8)
    panel_label(ax, "c")

    ax = fig.add_subplot(gs[1, 1])
    order = ["A2", "A2-pause", "A3-6h", "A3-24h", "A3-72h"]
    x = np.arange(len(order))
    styles = {
        ("4CP", "hedged"): ("o", RULE_COLORS["4CP"]),
        ("12CP", "hedged"): ("o", RULE_COLORS["12CP"]),
        ("4CP", "exposed"): ("s", RULE_COLORS["4CP"]),
        ("12CP", "exposed"): ("s", RULE_COLORS["12CP"]),
    }
    for k, ((rule, contract), (marker, color)) in enumerate(styles.items()):
        g = (
            dv[(dv["rule"] == rule) & (dv["contract"] == contract)]
            .set_index("archetype")
            .reindex(order)
        )
        xx = x + (k - 1.5) * 0.17
        ax.errorbar(
            xx,
            g["diff_median"] / 1000,
            yerr=[
                (g["diff_median"] - g["diff_q25"]) / 1000,
                (g["diff_q75"] - g["diff_median"]) / 1000,
            ],
            fmt=marker,
            ms=3,
            color=color,
            mfc="white" if contract == "exposed" else color,
            elinewidth=0.8,
            capsize=0,
            label=f"{rule}, {contract}",
        )
    ax.axhline(0, color=OKABE_ITO["black"], lw=0.5)
    ax.set_xticks(x, order, rotation=45)
    ax.set_ylabel("Deferral minus loss (k USD/MW-yr)")
    ax.set_title("Value of recovering deferred work")
    ax.legend(loc="upper left", fontsize=5.8, ncol=2)
    panel_label(ax, "d")
    return save(fig, root, "fig5_archetypes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
