"""Fig. X8: who pays when generation sits behind the meter.

(a) Output of the Thad Hill units (ERCOT 60-day SCED disclosures) at each reconstructed 12CP
    window, February 2024 to October 2026, against a 400 MW co-located load (E29).
(b) Share of a 400 MW load's 12CP determinant removed by netting, by month (E29, E30).
(c) Annual transmission cost shifted to other customers and the rate increase, by size of the
    net-metered co-location pipeline, at the 2026 posted rate and the revenue-neutral 12CP rate
    (E30).
Inputs: results/e29/host_output_12cp_windows.csv, results/e30/*.csv.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, ROOT, panel_label, plt, save


def main() -> list[Path]:
    w = pd.read_csv(
        ROOT / "results/e29/host_output_12cp_windows.csv", parse_dates=["window_start_local"]
    )
    fm = pd.read_csv(ROOT / "results/e30/netting_share_by_month.csv")
    cs = pd.read_csv(ROOT / "results/e30/cost_shift_by_pipeline.csv")
    fig, axes = plt.subplots(
        1, 3, figsize=(FULL_WIDTH, 2.4), gridspec_kw={"width_ratios": [1.4, 1, 1]}
    )
    ax = axes[0]
    ax.bar(w["window_start_local"], w["host_output_mw"], width=20, color=OKABE_ITO["green"])
    ax.axhline(400, color="black", lw=0.8, ls="--")
    ax.annotate(
        "400 MW load",
        (w["window_start_local"].iloc[0], 400),
        xytext=(0, 3),
        textcoords="offset points",
        fontsize=6.5,
    )
    ax.set_ylabel("host output at 12CP window (MW)")
    ax.tick_params(axis="x", rotation=30)
    ax = axes[1]
    ax.bar(fm["month"], 100 * fm["f_m_400mw"], color=OKABE_ITO["green"], width=0.75)
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylabel("determinant removed (%)")
    ax.set_ylim(0, 105)
    ax = axes[2]
    for basis, color, label in (
        ("posted_2026", OKABE_ITO["blue"], "2026 posted rate"),
        ("revenue_neutral_12cp", OKABE_ITO["orange"], "revenue-neutral 12CP rate"),
    ):
        g = cs[cs["rate_basis"] == basis]
        ax.plot(
            g["pipeline_gw"],
            g["cost_shift_musd_per_yr"],
            color=color,
            marker="o",
            ms=3,
            label=label,
        )
    ax.set_xlabel("net-metered co-located load (GW)")
    ax.set_ylabel("cost shifted (million USD per year)")
    ax.legend(loc="lower right")
    top = cs[cs["rate_basis"] == "revenue_neutral_12cp"]
    for gw, pct in zip(top["pipeline_gw"], top["rate_increase_pct"], strict=True):
        if gw in (1.0, 5.0, 10.0):
            y = float(top.loc[top["pipeline_gw"] == gw, "cost_shift_musd_per_yr"].iloc[0])
            ax.annotate(
                f"+{pct:.1f} %",
                (gw, y),
                xytext=(-6, 5),
                textcoords="offset points",
                fontsize=6,
                ha="right",
            )
    for a_, letter in zip(axes, "abc", strict=True):
        panel_label(a_, letter)
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx8_colocation")
    return out


if __name__ == "__main__":
    print(main())
