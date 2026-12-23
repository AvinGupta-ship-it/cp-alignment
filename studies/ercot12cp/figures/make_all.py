"""Draw every figure from the result files into paper/figures/."""

from __future__ import annotations

import argparse
import importlib
from pathlib import Path

FIGURES = (
    "fig1_rules",
    "fig2_peaks",
    "fig3_attainability",
    "fig4_break_even",
    "fig5_archetypes",
    "fig6_aggregate",
    "fig7_alignment",
    "fig8_incidence",
    "fig9_designs",
)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args().root.resolve()
    for name in FIGURES:
        for path in importlib.import_module(name).main(root):
            print(path.relative_to(root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
