"""Style and output helpers for the extension figures, shared with the parent program.

The palette, fonts and widths are the parent program's (``studies/ercot12cp/figures/common.py``).
Models in the damage ensemble keep one color each across figures.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "parent_figure_common", ROOT / "studies" / "ercot12cp" / "figures" / "common.py"
)
assert _spec is not None and _spec.loader is not None
_parent = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_parent)

FULL_WIDTH = _parent.FULL_WIDTH
HALF_WIDTH = _parent.HALF_WIDTH
OKABE_ITO = _parent.OKABE_ITO
SEQUENTIAL = _parent.SEQUENTIAL
panel_label = _parent.panel_label
plt = _parent.plt


def save(fig: object, root: Path, name: str) -> list[Path]:
    """Write ``name`` as PDF and SVG under paper/figures (the parent program's settings)."""
    return [Path(x) for x in _parent.save(fig, root, name)]


MODEL_COLORS = {
    "EASIUR": OKABE_ITO["blue"],
    "InMAP-ISRM": OKABE_ITO["vermillion"],
    "EPA-BPT-ICE": OKABE_ITO["green"],
}
MODEL_LABELS = {"EASIUR": "EASIUR", "InMAP-ISRM": "InMAP", "EPA-BPT-ICE": "EPA BPT"}

__all__ = [
    "FULL_WIDTH",
    "HALF_WIDTH",
    "MODEL_COLORS",
    "MODEL_LABELS",
    "OKABE_ITO",
    "ROOT",
    "SEQUENTIAL",
    "panel_label",
    "plt",
    "save",
]
