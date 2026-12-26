"""Fig. X3: how complete public records are.

(a) Recall of each record source on the known population (13 distinct CyrusOne Texas pages),
    place level, with Clopper-Pearson 95 % intervals (E21).
(b) Multiple-systems estimates of the number of facilities, by log-linear model (independence
    and single two-way interactions), with bootstrap 95 % intervals; the dotted line is the
    number observed (census version 1).
Inputs: results/e21/recall_v1.csv, results/e21/mse_v1.csv.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, ROOT, panel_label, plt, save

LABELS = {
    "tabs": "building registrations",
    "tceq_psei": "emissions inventory",
    "icis_air": "ICIS-Air",
    "tceq_title_v": "Title V permits",
    "any_source": "any source",
}


def main() -> list[Path]:
    rec = pd.read_csv(ROOT / "results/e21/recall_v1.csv")
    mse = pd.read_csv(ROOT / "results/e21/mse_v1.csv").sort_values("aic").head(8)
    fig, axes = plt.subplots(1, 2, figsize=(FULL_WIDTH, 2.6))
    ax = axes[0]
    y = np.arange(len(rec))[::-1]
    ax.barh(y, rec["recall"], color=OKABE_ITO["blue"], height=0.6)
    ax.errorbar(
        rec["recall"],
        y,
        xerr=[rec["recall"] - rec["lo95"], rec["hi95"] - rec["recall"]],
        fmt="none",
        color="black",
        capsize=2,
        lw=0.8,
    )
    ax.set_yticks(y, [LABELS[s] for s in rec["source"]])
    ax.set_xlim(0, 1.02)
    ax.axvline(0.95, color="#777777", ls=":", lw=0.8)
    ax.set_xlabel("recall on the known population")
    ax = axes[1]
    yy = np.arange(len(mse))[::-1]
    ax.errorbar(
        mse["total"],
        yy,
        xerr=[mse["total"] - mse["interval_low"], mse["interval_high"] - mse["total"]],
        fmt="o",
        color=OKABE_ITO["vermillion"],
        capsize=2,
        ms=3.5,
        lw=0.8,
    )
    ax.axvline(float(mse["observed"].iloc[0]), color="black", ls=":", lw=0.8)
    names = [
        s.replace("tceq_title_v", "Title V")
        .replace("tceq_psei", "inventory")
        .replace("icis_air", "ICIS-Air")
        .replace("tabs", "TABS")
        .replace("x", " × ")
        .replace("none", "independence")
        for s in mse["interactions"]
    ]
    ax.set_yticks(yy, names)
    ax.set_xlabel("estimated facilities (observed: dotted)")
    panel_label(axes[0], "a", dx=-90)
    panel_label(axes[1], "b", dx=-110)
    fig.tight_layout()
    out: list[Path] = save(fig, ROOT, "figx3_recall")
    return out


if __name__ == "__main__":
    print(main())
