"""Fig. 1: what each rule measures, and the incentive it places on each interval.

(a) The 2023 replay year: each month's 12CP window value and the official 4CP intervals.
(b) Perfect-foresight incentive density at the measured intervals (USD/MWh, log scale) at the
    2026 rate for 4CP and the revenue-neutral 2023 rate for 12CP (Table 1 ratio).
(c) The new-interconnection LLMBD per MW of contracted demand as a function of NCP, for two 12CP
    demands, with the region where an NCP cap lowers the bill.
Inputs: results/e02/event_catalog_12cp.csv, results/validation/e01_match_table.csv,
results/e04/table1.csv; the adopted floor from specs/rules/ercot_llmbd_2026.yaml.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, RULE_COLORS, panel_label, save
from matplotlib.lines import Line2D

import cpalloc

YEAR = 2023
RATE_2026 = 75_527.27  # USD per MW-yr, 2026 postage-stamp rate (Table 1)
DELTA_H = 0.25


def main(root: Path) -> list[Path]:
    cat = pd.read_csv(root / "results/e02/event_catalog_12cp.csv")
    cat = cat[cat["calendar_year"] == YEAR].sort_values("month")
    off = pd.read_csv(root / "results/validation/e01_match_table.csv")
    off = off[off["year"] == YEAR].sort_values("month")
    t1 = pd.read_csv(root / "results/e04/table1.csv").set_index("year")
    rate12 = RATE_2026 * float(t1.loc[YEAR, "rho_R"])
    floor = cpalloc.load_floor(root / "specs/rules/ercot_llmbd_2026.yaml")

    fig = plt.figure(figsize=(FULL_WIDTH, 2.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.2, 1.2, 1.0], wspace=0.45)

    # (a) what is measured
    ax = fig.add_subplot(gs[0])
    months = cat["month"].to_numpy()
    ax.bar(
        months,
        cat["value_mw"] / 1000,
        color=RULE_COLORS["12CP"],
        width=0.7,
        label="12CP window (30 min)",
    )
    ax.scatter(
        off["month"],
        off["official_mw"] / 1000,
        color=RULE_COLORS["4CP"],
        zorder=3,
        s=14,
        marker="D",
        label="4CP interval (15 min)",
    )
    for m, h in zip(months, pd.to_datetime(cat["local_start"]).dt.strftime("%H:%M"), strict=True):
        ax.text(m, 30.5, h, rotation=90, ha="center", va="bottom", fontsize=5.5, color="white")
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylim(30, 100)
    ax.set_ylabel("Demand at measured interval (GW)")
    ax.set_title(f"What is measured, {YEAR}")
    ax.legend(loc="upper left", handlelength=1.2, ncol=1)
    panel_label(ax, "a")

    # (b) incentive density
    ax = fig.add_subplot(gs[1])
    d4 = RATE_2026 / (4 * 1 * DELTA_H)
    d12 = rate12 / (12 * 2 * DELTA_H)
    ax.vlines(off["month"] + 0.15, 1, d4, color=RULE_COLORS["4CP"], lw=1.6)
    for m in months:
        ax.vlines([m - 0.2, m - 0.05], 1, d12, color=RULE_COLORS["12CP"], lw=1.0)
    handles = [
        Line2D([], [], color=RULE_COLORS["4CP"], lw=1.6, label="4CP"),
        Line2D([], [], color=RULE_COLORS["12CP"], lw=1.6, label="12CP (two intervals per window)"),
    ]
    ax.set_yscale("log")
    ax.set_ylim(1e3, 3e6)
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylabel(r"Incentive density $\pi_t$ (USD/MWh)")
    ax.set_title("Incentive at measured intervals")
    ax.text(
        0.02,
        0.97,
        f"4CP: {d4:,.0f} USD/MWh at 4 intervals\n12CP: {d12:,.0f} USD/MWh at 24 intervals\n"
        r"both sum to $R$ over the year ($\Sigma_t\,\pi_t\Delta = R$)",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=5.8,
    )
    ax.legend(handles=handles, loc="upper right", bbox_to_anchor=(1.0, 0.78), handlelength=1.0)
    panel_label(ax, "b")

    # (c) LLMBD
    ax = fig.add_subplot(gs[2])
    ncp = np.linspace(0.5, 1.0, 201)
    d12 = 0.70
    b = [
        cpalloc.llmbd_new_interconnection(
            floor, contracted_peak_demand=1.0, ncp=float(n), cp12=min(d12, float(n))
        ).value
        for n in ncp
    ]
    ax.plot(ncp, b, color=OKABE_ITO["black"], label="covered load (LLMBD)")
    ax.plot(
        ncp,
        np.minimum(d12, ncp),
        color=RULE_COLORS["12CP"],
        ls="--",
        label=f"ordinary load, 12CP demand {d12:.2f} CPD",
    )
    f = next(
        t.coefficient
        for t in floor.floors.new_interconnection.terms
        if t.basis == "contracted_peak_demand"
    )
    ax.axvspan(f, 1.0, color=OKABE_ITO["green"], alpha=0.12, lw=0)
    ax.text(
        (f + 1.0) / 2,
        0.52,
        "an NCP cap\nlowers the bill",
        ha="center",
        fontsize=5.8,
        color=OKABE_ITO["green"],
    )
    ax.text(0.67, f + 0.015, f"floor {f:.2f} CPD binds", ha="center", fontsize=5.8)
    ax.set_xlabel("NCP / CPD")
    ax.set_ylabel("Billing demand / CPD")
    ax.set_ylim(0.5, 1.15)
    ax.set_title("New large loads: LLMBD")
    ax.legend(loc="upper left", handlelength=1.6)
    panel_label(ax, "c")
    return save(fig, root, "fig1_rules")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
