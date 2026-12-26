"""The documentation examples run and their assertions hold."""

from __future__ import annotations

import runpy
from pathlib import Path

import pytest


def _examples() -> list[Path]:
    for parent in Path(__file__).resolve().parents:
        d = parent / "docs" / "site" / "examples"
        if d.is_dir():
            return sorted(d.glob("*.py"))
    return []


@pytest.mark.parametrize("path", _examples(), ids=lambda p: p.name)
def test_example_runs(path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    runpy.run_path(str(path), run_name="__main__")
    assert capsys.readouterr().out.strip()
