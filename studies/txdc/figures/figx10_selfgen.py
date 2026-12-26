"""Fig. X10: does the reform change the incentive to self-generate at coincident peaks.

(a) Transmission value per MWh of coincident-peak self-generation for a non-covered site under
    4CP and 12CP, with the selected out-of-sample policy, at marginal generation costs of $100 and
    $1,000 per MWh (E32, from the parent program's E07 ledgers).
(b) Ratio of 12CP to 4CP value with 90 % year-block bootstrap intervals; the dotted line is the
    H16 threshold of 0.5.
(c) Self-generation hours per MW-year induced by the selected policies.
Input: results/e32/selfgen_value_by_v.csv.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, ROOT, panel_label, plt, save

RULE = {"4cp": ("4CP", OKABE_ITO["orange"]), "12cp": ("12CP", OKABE_ITO["blue"])}


def main() -> list[Path]:
    d = pd.read_csv(ROOT / "results/e32/selfgen_value_by_v.csv")
    d = d[d["v_usd_per_mwh"].isin([100.0, 1000.0])].reset_index(drop=True)
    x = np.arange(len(d))
    labels = [f"v = ${int(v):,}" for v in d["v_usd_per_mwh"]]
    fig, axes = plt.subplots(1, 3, figsize=(FULL_WIDTH, 2.3))
    w = 0.36
    for j, (key, (name, color)) in enumerate(RULE.items()):
        axes[0].bar(
            x + (j - 0.5) * w, d[f"value_per_mwh_{key}"], width=w - 0.03, color=color, label=name
        )
        axes[2].bar(
            x + (j - 0.5) * w,
            d[f"selfgen_hours_per_mw_yr_{key}"],
            width=w - 0.03,
            color=color,
            label=name,
        )
    axes[0].set_ylabel("value per MWh self-generated (USD)")
    axes[0].legend(loc="upper left")
    axes[2].set_ylabel("hours per MW-year")
    err = np.vstack([d["ratio_12_to_4"] - d["ratio_lo90"], d["ratio_hi90"] - d["ratio_12_to_4"]])
    axes[1].errorbar(x, d["ratio_12_to_4"], yerr=err, fmt="o", color="black", capsize=3, ms=4)
    axes[1].axhline(0.5, color="#777777", ls=":", lw=0.8)
    axes[1].set_ylabel("12CP / 4CP value")
    axes[1].set_ylim(0, 1.05)
    for ax, letter in zip(axes, "abc", strict=True):
        ax.set_xticks(x, labels)
        ax.set_xlim(-0.6, len(d) - 0.4)
        panel_label(ax, letter)
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx10_selfgen")
    return out


if __name__ == "__main__":
    print(main())
