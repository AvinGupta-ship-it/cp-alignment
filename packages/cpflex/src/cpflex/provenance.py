"""Run sidecars: configuration, code version, input digests and outputs of an experiment."""

from __future__ import annotations

import hashlib
import json
import subprocess
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

__all__ = ["code_version", "sha256", "write_sidecar"]


def sha256(path: Path, chunk: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(chunk):
            digest.update(block)
    return digest.hexdigest()


def code_version(root: Path) -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
        ).stdout.strip()

    return {
        "commit": git("rev-parse", "HEAD"),
        # outputs under results/ do not count: they are written by the runs themselves
        "dirty": bool(
            git("status", "--porcelain", "--untracked-files=no", "--", ".", ":(exclude)results")
        ),
    }


def write_sidecar(
    root: Path,
    out_dir: Path,
    *,
    experiment: str,
    config: dict[str, Any],
    inputs: Iterable[Path],
    outputs: Iterable[Path],
    results: dict[str, Any],
    name: str = "summary.json",
) -> Path:
    """Write ``name`` (default ``summary.json``) with everything needed to audit and rerun the
    experiment."""
    record = {
        "experiment": experiment,
        "created_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "code": code_version(root),
        "config": config,
        "inputs": {p.relative_to(root).as_posix(): sha256(p) for p in inputs},
        "outputs": {p.relative_to(root).as_posix(): sha256(p) for p in outputs},
        "results": results,
    }
    path = out_dir / name
    path.write_text(json.dumps(record, indent=2, default=str) + "\n", encoding="utf-8")
    return path
