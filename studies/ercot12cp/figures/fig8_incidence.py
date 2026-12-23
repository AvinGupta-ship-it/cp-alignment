"""Fig. 8: who pays for transmission under each rule.

TCOS held at its 2026 value; revenue-neutral rates by rule and period (4CP summer of year p,
12CP period ending September p).
(a) Annual charge of a flat 100 MW load, without new covered loads (solid) and with 10 GW of new
    covered loads (dashed; 12CP with the LLMBD in green).
(b) Shares of TCOS with 10 GW of new covered loads: covered loads, a flat 10 GW high-load-factor
    block, the flat 100 MW load and the rest of existing load (summer-peaking residual), medians
    over periods; "capping" adds the covered loads' NCP caps at 250 USD/MWh.
(c) DSP shares in 2026: bounds on the change from the published 4CP share to the 12CP share
    under the weather-zone-shape assumption, for the 15 largest DSPs. Bounds are identified
    sets, not confidence intervals.
Inputs: results/e17/table_s17.csv, results/e17/residual_shares.csv, results/e17/dsp_shares.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, RULE_COLORS, panel_label, save

H_GW = 10.0
ACRONYMS = {
    "Aep": "AEP",
    "Cps": "CPS",
    "Llc": "LLC",
    "Co Op": "Co-op",
    "Centerpoint": "CenterPoint",
    "City Of": "City of",
}


def short_name(raw: str) -> str:
    """Readable DSP name: drop the TDSP tag, any d/b/a clause, and corporate suffixes."""
    name = raw.replace(" (TDSP)", "").split(" DBA ")[0].split(" ACTING ")[0]
    name = name.title()
    for k, v in ACRONYMS.items():
        name = name.replace(k, v)
    for suffix in (" Company LLC", " LLC", " Inc", " Company", " Services", " Electric"):
        name = name.removesuffix(suffix)
    return name


def main(root: Path) -> list[Path]:
    s17 = pd.read_csv(root / "results/e17/table_s17.csv")
    res = pd.read_csv(root / "results/e17/residual_shares.csv")
    dsp = pd.read_csv(root / "results/e17/dsp_shares.csv")

    fig = plt.figure(figsize=(FULL_WIDTH, 4.8))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.0], hspace=0.75, wspace=0.85)

    ax = fig.add_subplot(gs[0, 0])
    flat = s17[s17["entity"] == "flat_100mw"]
    for scen, ls in (("base", "-"), ("covered_10gw", "--")):
        for design in ("4CP", "12CP", "12CP+LLMBD"):
            g = flat[(flat["scenario"] == scen) & (flat["design"] == design)].sort_values("period")
            if g.empty:
                continue
            ax.plot(
                g["period"],
                g["charge_usd"] / 1e6,
                ls=ls,
                marker="o",
                ms=2.5,
                color=RULE_COLORS[design],
                label=f"{design}{', 10 GW covered' if scen != 'base' else ''}",
            )
    ax.set_xlabel("Period (year p)")
    ax.set_ylabel("Flat 100 MW charge (M USD/yr)")
    ax.set_ylim(3.4, 10.4)
    ax.set_yticks([4, 6, 8, 10])
    ax.set_title("Flat 100 MW load")
    ax.legend(loc="lower left", fontsize=5.3, ncol=2, columnspacing=0.8, frameon=False)
    panel_label(ax, "a")

    ax = fig.add_subplot(gs[1, 0])
    cases = [
        ("covered_10gw", "4CP", "4CP"),
        ("covered_10gw", "12CP", "12CP"),
        ("covered_10gw", "12CP+LLMBD", "12CP\n+LLMBD"),
        ("covered_10gw_capping", "12CP+LLMBD", "12CP\n+LLMBD\n+capping"),
    ]
    parts: dict[str, list[float]] = {"covered": [], "block": [], "flat": [], "residual": []}
    for scen, design, _ in cases:
        g = s17[(s17["scenario"] == scen) & (s17["design"] == design)]
        cov = g[g["entity"] == "covered"].groupby("period")["share"].first()
        fl = g[g["entity"] == "flat_100mw"].groupby("period")["share"].first()
        r = res[(res["scenario"] == scen) & (res["design"] == design) & (res["h_gw"] == H_GW)]
        parts["covered"].append(float(cov.median()))
        parts["flat"].append(float(fl.median()))
        parts["block"].append(float(r["block_share"].median()))
        parts["residual"].append(float(r["residual_share"].median()))
    x = np.arange(len(cases))
    bottom = np.zeros(len(cases))
    colors = {
        "residual": OKABE_ITO["sky"],
        "block": OKABE_ITO["orange"],
        "flat": OKABE_ITO["black"],
        "covered": OKABE_ITO["green"],
    }
    labels = {
        "residual": "rest of existing load",
        "block": f"flat {H_GW:g} GW block",
        "flat": "flat 100 MW",
        "covered": "new covered loads",
    }
    for key in ("residual", "block", "flat", "covered"):
        vals = np.array(parts[key]) * 100
        ax.bar(x, vals, bottom=bottom, color=colors[key], width=0.6, label=labels[key])
        bottom += vals
    for i, v in enumerate(parts["covered"]):
        ax.text(
            i,
            bottom[i] - v * 50,
            f"{v * 100:.1f}",
            ha="center",
            va="center",
            fontsize=5.6,
            color="white",
        )
    ax.set_xticks(x, [c[2] for c in cases], fontsize=6)
    ax.set_ylim(0, 132)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel("Share of TCOS (%)")
    ax.set_title("Shares with 10 GW of new covered loads")
    ax.legend(
        loc="upper center", ncol=2, fontsize=5.3, columnspacing=0.8, handlelength=1.0, frameon=False
    )
    panel_label(ax, "b")

    ax = fig.add_subplot(gs[:, 1])
    latest = int(dsp["year"].max())
    d = dsp[dsp["year"] == latest].nlargest(15, "share_4cp").iloc[::-1]
    y = np.arange(len(d))
    ax.hlines(
        y,
        d["change_lo"] * 100,
        d["change_hi"] * 100,
        color=RULE_COLORS["12CP"],
        lw=3,
        alpha=0.7,
        label="bounds on the change",
    )
    ax.axvline(0, color=OKABE_ITO["black"], lw=0.6)
    names = [
        f"{short_name(n)} ({s4 * 100:.1f} %)"
        for n, s4 in zip(d["name"], d["share_4cp"], strict=True)
    ]
    ax.set_yticks(y, names, fontsize=5.6)
    ax.set_xlabel("12CP share minus 4CP share (pp)")
    ax.set_title(f"DSP shares, {latest}\n(published 4CP share in brackets)")
    ax.legend(loc="lower right", fontsize=5.8, frameon=False)
    panel_label(ax, "c", dx=-118)
    return save(fig, root, "fig8_incidence")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
