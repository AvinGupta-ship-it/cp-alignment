"""Build release artifacts: sdists and wheels of both packages, checksums and environment record.

Usage::

    python tools/build_release.py --root . --out dist

Writes ``dist/cpalloc-*.tar.gz``, ``dist/cpalloc-*.whl``, ``dist/cpflex-*.tar.gz``,
``dist/cpflex-*.whl``, ``dist/SHA256SUMS`` (digests of the four artifacts and of the compiled
documents under ``paper/``) and ``dist/environment.txt`` (Python version and installed packages).
"""

from __future__ import annotations

import argparse
import hashlib
import platform
import shutil
import subprocess
import sys
from importlib.metadata import distributions
from pathlib import Path

DOCUMENTS = (
    "paper/main/main.pdf",
    "paper/si/si.pdf",
    "paper/technical_note/technical_note.pdf",
    "paper/policy_brief/policy_brief.pdf",
    "paper/outreach/outreach_summary.pdf",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--out", type=Path, default=Path("dist"))
    args = ap.parse_args()
    root = args.root.resolve()
    out = (root / args.out).resolve() if not args.out.is_absolute() else args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for pkg in ("cpalloc", "cpflex"):
        subprocess.run(
            [sys.executable, "-m", "build", "--outdir", str(out), str(root / "packages" / pkg)],
            check=True,
        )
    lines = [f"{sha256(p)}  {p.name}" for p in sorted(out.iterdir()) if p.is_file()]
    for rel in DOCUMENTS:
        doc = root / rel
        if doc.is_file():
            lines.append(f"{sha256(doc)}  {rel}")
    (out / "SHA256SUMS").write_text("\n".join(lines) + "\n")
    pkgs = sorted(f"{d.metadata['Name']}=={d.version}" for d in distributions())
    env = [f"python {platform.python_version()}", *pkgs]
    (out / "environment.txt").write_text("\n".join(env) + "\n")
    print(f"{len(lines)} digests written to {out / 'SHA256SUMS'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
