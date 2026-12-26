"""Fig. X4: what responds when the operator curtails without the tenant.

(a) Substitution share sigma (share of operator-supplied reduction met by on-site combustion)
    against instruction duration for instructions of 25, 50 and 100 % of facility demand:
    medians and 5-95 % ranges over campus twins and envelope draws (E24). The dotted line is
    the H11 threshold of 0.9.
(b) Share of draws in which sigma reaches 0.9.
Input: results/e24/envelopes.parquet.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, ROOT, panel_label, plt, save

SHARES = {0.25: OKABE_ITO["sky"], 0.5: OKABE_ITO["blue"], 1.0: OKABE_ITO["black"]}


def main() -> list[Path]:
    e = pd.read_parquet(ROOT / "results/e24/envelopes.parquet")
    fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.5))
    for share, color in SHARES.items():
        g = e[e["share"] == share].groupby("duration_h")["sigma"]
        q = (
            g.quantile([0.05, 0.5, 0.95])
            .reset_index()
            .pivot_table(index="duration_h", columns="level_1", values="sigma")
        )
        axes[0].fill_between(q.index, q[0.05], q[0.95], color=color, alpha=0.15, lw=0)
        axes[0].plot(q.index, q[0.5], color=color, marker="o", ms=3)
        hit = (
            e[e["share"] == share]
            .groupby("duration_h")["sigma"]
            .apply(lambda s: float(np.mean(s >= 0.9)))
        )
        axes[1].plot(
            hit.index,
            hit.to_numpy(),
            color=color,
            marker="o",
            ms=3,
            label=f"{int(share * 100)} % of demand",
        )
    for ax in axes:
        ax.set_xscale("log", base=2)
        ax.set_xticks([0.25, 0.5, 1, 2, 4, 8], ["0.25", "0.5", "1", "2", "4", "8"])
        ax.set_xlabel("instruction duration (h)")
    axes[0].axhline(0.9, color="#777777", ls=":", lw=0.8)
    axes[0].set_ylabel("substitution share σ")
    axes[0].set_ylim(0, 1.02)
    axes[1].set_ylabel("share of draws with σ ≥ 0.9")
    axes[1].set_ylim(0, 1.02)
    axes[1].legend(loc="lower right")
    panel_label(axes[0], "a")
    panel_label(axes[1], "b")
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx4_substitution")
    return out


if __name__ == "__main__":
    print(main())
