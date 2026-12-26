"""The 1.0.0 public API snapshot (docs/public_api.txt) is still provided in full."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest


def _snapshot() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        p = parent / "docs" / "public_api.txt"
        if p.is_file():
            return p
    return None


def test_snapshot_names_exist() -> None:
    snap = _snapshot()
    if snap is None:
        pytest.skip("repository snapshot not available")
    missing = []
    for full in snap.read_text().split():
        mod, _, name = full.rpartition(".")
        try:
            module = importlib.import_module(mod)
        except ImportError:
            missing.append(full)
            continue
        if name not in getattr(module, "__all__", ()) or not hasattr(module, name):
            missing.append(full)
    assert not missing, missing
