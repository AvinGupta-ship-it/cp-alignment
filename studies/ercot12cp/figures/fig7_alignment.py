"""Fig. 7: whether incentive-induced reductions are aligned with grid stress.

Alignment index A(s): share of curtailed MWh falling in stress intervals of indicator s divided
by the share of all intervals that are stress intervals (1 = no alignment), with 90 %
year-stratified month-bootstrap intervals, test years 2018-2026.
(a) Interruptible (A4, P6 at 100 USD/MWh, public information) and deferrable (A3, 24-hour
    deadline; deferred MWh) schedules under 4CP and 12CP, and the rebound of deferred work.
(b) Covered loads capping their own NCP under the LLMBD (E08 profiles A1-A5).
Inputs: results/e14/table_s14.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, RULE_COLORS, panel_label, save

INDICATORS = {
    "s_gross": "gross load\ntop 1 %",
    "s_net": "net load\ntop 1 %",
    "s_adder": "reserve\nadder > 0",
    "s_price": "price\n>= $1,000",
    "s_emergency": "conservation /\nemergency",
    "s_temp": "temperature\nextreme",
}


def plot(ax: plt.Axes, t: pd.DataFrame, series: list[tuple[str, str, str, str]]) -> None:
    x = np.arange(len(INDICATORS))
    n = len(series)
    for k, (sched, label, color, marker) in enumerate(series):
        g = t[t["schedule"] == sched].set_index("indicator").reindex(list(INDICATORS))
        xx = x + (k - (n - 1) / 2) * 0.8 / n
        ax.errorbar(
            xx,
            g["A"],
            yerr=[g["A"] - g["A_lo90"], g["A_hi90"] - g["A"]],
            fmt=marker,
            ms=3,
            color=color,
            elinewidth=0.8,
            capsize=0,
            label=label,
        )
    ax.axhline(1, color=OKABE_ITO["black"], lw=0.5, ls="--")
    ax.set_yscale("log")
    ax.set_xticks(x, list(INDICATORS.values()))
    ax.set_ylabel("Alignment index A (log)")


def main(root: Path) -> list[Path]:
    t = pd.read_csv(root / "results/e14/table_s14.csv")
    fig = plt.figure(figsize=(FULL_WIDTH, 4.4))
    gs = fig.add_gridspec(2, 1, hspace=0.55)
    ax = fig.add_subplot(gs[0])
    plot(
        ax,
        t,
        [
            ("4CP/interruptible", "4CP, interruptible", RULE_COLORS["4CP"], "o"),
            ("12CP/interruptible", "12CP, interruptible", RULE_COLORS["12CP"], "o"),
            ("4CP/deferrable", "4CP, deferrable", RULE_COLORS["4CP"], "s"),
            ("12CP/deferrable", "12CP, deferrable", RULE_COLORS["12CP"], "s"),
            ("12CP/deferrable_rebound", "12CP, rebound", OKABE_ITO["purple"], "v"),
        ],
    )
    ax.set_title("Existing loads responding to the transmission incentive (public information)")
    ax.legend(loc="upper right", ncol=3, fontsize=5.8)
    panel_label(ax, "a")
    ax = fig.add_subplot(gs[1])
    colors = [OKABE_ITO[c] for c in ("black", "orange", "sky", "green", "purple")]
    plot(ax, t, [(f"covered/A{i}", f"A{i}", colors[i - 1], "D") for i in range(1, 6)])
    ax.set_title("New covered loads capping their own NCP under the LLMBD")
    ax.legend(loc="upper right", ncol=5, fontsize=5.8)
    panel_label(ax, "b")
    return save(fig, root, "fig7_alignment")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
