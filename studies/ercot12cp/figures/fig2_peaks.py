"""Fig. 2: when billing peaks occur, how separated they are, and when the grid is stressed.

(a) Local hour of each month's 12CP window, calendar years 2007-2026; lighter cells are windows
    identified with probability below 0.9 under proxy uncertainty; dots mark months whose
    official 4CP interval lies in the 12CP window.
(b) Separation g2 (gap between the highest and second-highest non-overlapping window, % of the
    peak) by month; class medians with 90 % bootstrap intervals.
(c) Days within 2 % of the month's peak window, by month.
(d) Share of measured intervals that coincide with each stress indicator, by rule and season,
    with 90 % Wilson intervals (indicators evaluated where observed).
Inputs: results/e02/event_catalog_12cp.csv, results/e03/stress_coincidence.csv.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common import FULL_WIDTH, OKABE_ITO, SEQUENTIAL, panel_label, save

CLASS = {6: "summer", 7: "summer", 8: "summer", 9: "summer", 12: "winter", 1: "winter", 2: "winter"}
INDICATORS = {
    "s_gross": "gross top 1 %",
    "s_net": "net load top 1 %",
    "s_adder": "adder > 0",
    "s_price": "price >= $1,000",
    "s_temp": "temp. extreme",
}
AVAIL = {"s_adder": "adder_available", "s_price": "price_available", "s_temp": "temp_available"}
SEED = 2026


def wilson(k: int, n: int, z: float = 1.645) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    den = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / den
    return (c - h, c + h)


def main(root: Path) -> list[Path]:
    cat = pd.read_csv(root / "results/e02/event_catalog_12cp.csv")
    cat["hour"] = (
        pd.to_datetime(cat["local_start"]).dt.hour
        + pd.to_datetime(cat["local_start"]).dt.minute / 60
    )
    st = pd.read_csv(root / "results/e03/stress_coincidence.csv")
    years = sorted(cat["calendar_year"].unique())

    fig = plt.figure(figsize=(FULL_WIDTH, 5.2))
    gs = fig.add_gridspec(
        2, 3, height_ratios=[1.2, 1.0], width_ratios=[1.0, 1.0, 1.15], hspace=0.7, wspace=0.75
    )

    # (a) window hour heat map
    ax = fig.add_subplot(gs[0, :])
    grid = np.full((len(years), 12), np.nan)
    pid = np.full((len(years), 12), np.nan)
    for r in cat.itertuples():
        i = years.index(r.calendar_year)
        grid[i, r.month - 1] = r.hour
        pid[i, r.month - 1] = r.p_identified
    im = ax.imshow(
        grid.T,
        aspect="auto",
        cmap=SEQUENTIAL,
        vmin=0,
        vmax=24,
        origin="lower",
        extent=(years[0] - 0.5, years[-1] + 0.5, 0.5, 12.5),
    )
    low = np.argwhere(pid.T < 0.9)
    for m, i in low:
        ax.add_patch(
            plt.Rectangle(
                (years[i] - 0.5, m + 0.5), 1, 1, fill=False, hatch="////", edgecolor="white", lw=0
            )
        )
    hit = cat[cat["official_4cp_in_window"].astype(str) == "True"]
    ax.scatter(
        hit["calendar_year"],
        hit["month"],
        s=5,
        color=OKABE_ITO["vermillion"],
        label="official 4CP interval in the window",
    )
    ax.set_yticks(
        range(1, 13),
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    )
    ax.set_xticks(years[::2])
    ax.set_xlabel("Calendar year")
    ax.set_title("Local start hour of each month's 12CP window")
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("Local hour")
    cb.set_ticks([0, 6, 12, 18, 24])
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, -0.15), handletextpad=0.2)
    ax.text(
        1.0,
        -0.21,
        "hatched cells: window identified with probability < 0.9",
        transform=ax.transAxes,
        ha="right",
        fontsize=6,
    )
    panel_label(ax, "a")

    # (d) stress coincidence
    ax = fig.add_subplot(gs[1, 2])
    rows = []
    for (rule, season), g in st.groupby(["rule", "season"]):
        for s in INDICATORS:
            ok = g[AVAIL[s]].astype(bool) if s in AVAIL else pd.Series(True, index=g.index)
            k, n = int(g.loc[ok, s].astype(bool).sum()), int(ok.sum())
            lo, hi = wilson(k, n)
            rows.append(
                {
                    "rule": rule,
                    "season": season,
                    "ind": s,
                    "p": k / n if n else np.nan,
                    "lo": lo,
                    "hi": hi,
                }
            )
    sc = pd.DataFrame(rows)
    groups = [
        ("4CP", "summer"),
        ("12CP", "summer"),
        ("12CP", "winter"),
        ("12CP", "spring"),
        ("12CP", "fall"),
    ]
    colors = [OKABE_ITO[c] for c in ("black", "blue", "sky", "green", "orange")]
    ypos = np.arange(len(INDICATORS))
    for j, ((rule, season), col) in enumerate(zip(groups, colors, strict=True)):
        g = (
            sc[(sc["rule"] == rule) & (sc["season"] == season)]
            .set_index("ind")
            .reindex(list(INDICATORS))
        )
        y = ypos + (j - 2) * 0.15
        ax.errorbar(
            g["p"],
            y,
            xerr=[g["p"] - g["lo"], g["hi"] - g["p"]],
            fmt="o",
            ms=2.5,
            color=col,
            elinewidth=0.7,
            capsize=0,
            label=f"{rule} {season}",
        )
    ax.set_yticks(ypos, list(INDICATORS.values()))
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of measured intervals in stress")
    ax.set_title("Coincidence with stress")
    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.3, -0.25),
        ncol=2,
        handletextpad=0.1,
        columnspacing=0.6,
    )
    panel_label(ax, "d")

    # (b) separation by month
    ax = fig.add_subplot(gs[1, 0])
    data = [cat.loc[cat["month"] == m, "g2_pct"].dropna().to_numpy() for m in range(1, 13)]
    ax.boxplot(
        data,
        positions=range(1, 13),
        widths=0.6,
        showfliers=False,
        medianprops={"color": OKABE_ITO["vermillion"]},
        boxprops={"linewidth": 0.6},
        whiskerprops={"linewidth": 0.6},
        capprops={"linewidth": 0.6},
    )
    ax.set_yscale("log")
    ax.set_ylim(0.005, 300)
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylabel("Separation g2 (% of peak)")
    ax.set_title("Peak separation")
    rng = np.random.default_rng(SEED)
    txt = []
    for cls in ("summer", "winter", "shoulder"):
        v = (
            cat.loc[cat["month"].map(lambda m: CLASS.get(m, "shoulder")) == cls, "g2_pct"]
            .dropna()
            .to_numpy()
        )
        boots = [np.median(rng.choice(v, len(v))) for _ in range(2000)]
        lo, hi = np.quantile(boots, [0.05, 0.95])
        txt.append(f"{cls}: {np.median(v):.2f} [{lo:.2f}, {hi:.2f}]")
    ax.text(
        0.02,
        0.98,
        "median g2 (%) [90 % interval]:\n" + "\n".join(txt),
        transform=ax.transAxes,
        fontsize=5.4,
        va="top",
    )
    panel_label(ax, "b")

    # (c) near-peak days
    ax = fig.add_subplot(gs[1, 1])
    q = cat.groupby("month")["near_2pct_days"].describe()
    ax.bar(q.index, q["mean"], color=OKABE_ITO["sky"], width=0.6)
    ax.errorbar(
        q.index,
        q["50%"],
        yerr=[q["50%"] - q["25%"], q["75%"] - q["50%"]],
        fmt="none",
        ecolor=OKABE_ITO["black"],
        elinewidth=0.7,
    )
    ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
    ax.set_ylim(0, 7.5)
    ax.set_ylabel("Days within 2 % of peak")
    ax.set_title("Near-peak days")
    ax.text(
        0.02,
        0.97,
        "bars: mean; lines: interquartile range",
        transform=ax.transAxes,
        fontsize=5.6,
        va="top",
    )
    panel_label(ax, "c")

    return save(fig, root, "fig2_peaks")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    main(ap.parse_args().root.resolve())
