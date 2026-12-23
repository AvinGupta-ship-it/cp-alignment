"""Shared style and input/output helpers for the figure scripts.

Every figure is drawn from result files under ``results/`` and written as vector PDF and SVG to
``paper/figures/``. Categories use the Okabe-Ito palette; sequential scales use cividis.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OKABE_ITO = {
    "black": "#000000",
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
}
RULE_COLORS = {
    "4CP": OKABE_ITO["orange"],
    "12CP": OKABE_ITO["blue"],
    "12CP+LLMBD": OKABE_ITO["green"],
}
SEQUENTIAL = "cividis"
FULL_WIDTH = 7.2  # inches (183 mm)
HALF_WIDTH = 3.5

mpl.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 7.5,
        "axes.titlesize": 8,
        "axes.labelsize": 7.5,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 6.5,
        "legend.frameon": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "lines.linewidth": 1.1,
        "pdf.fonttype": 42,
        "svg.fonttype": "none",
        "figure.dpi": 150,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    }
)


def summary(root: Path, experiment: str) -> dict[str, Any]:
    """The ``results`` block of an experiment's run record."""
    path = root / "results" / experiment / "summary.json"
    return json.loads(path.read_text())["results"]


def panel_label(ax: plt.Axes, letter: str, dx: float = -30.0) -> None:
    """Bold panel letter a fixed distance (points) left of and above the axes corner."""
    ax.annotate(
        letter,
        xy=(0, 1),
        xycoords="axes fraction",
        xytext=(dx, 7),
        textcoords="offset points",
        fontweight="bold",
        fontsize=9,
        va="bottom",
        ha="left",
    )


def save(fig: plt.Figure, root: Path, name: str) -> list[Path]:
    out = root / "paper" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"{name}.pdf", out / f"{name}.svg"]
    fig.savefig(paths[0], metadata={"Creator": None, "Producer": None, "CreationDate": None})
    fig.savefig(paths[1], metadata={"Creator": None, "Date": None})
    plt.close(fig)
    return paths
