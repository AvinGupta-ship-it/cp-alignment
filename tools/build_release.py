"""Build release artifacts: sdists and wheels of the three packages, the census deposit
bundle, checksums and an environment record.

Usage::

    python tools/build_release.py --root . --out dist

Writes sdists and wheels of ``cpalloc``, ``cpflex`` and ``dcatlas``; ``texas-dc-inventory.zip``
(the census bundle written by ``studies/txdc/release_census.py --bundle``); ``SHA256SUMS``
(digests of the artifacts, the compiled documents under ``paper/`` and the public API snapshot)
and ``environment.txt`` (Python version and installed packages).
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
    "paper/m3/main.pdf",
    "paper/m3/si.pdf",
    "paper/m4/main.pdf",
    "paper/m5/main.pdf",
    "paper/technical_note_x/technical_note.pdf",
    "paper/policy_brief_x/policy_brief.pdf",
    "paper/outreach_x/outreach_summary.pdf",
    "paper/oped_x/oped.pdf",
    "docs/public_api.txt",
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
    for pkg in ("cpalloc", "cpflex", "dcatlas"):
        subprocess.run(
            [sys.executable, "-m", "build", "--outdir", str(out), str(root / "packages" / pkg)],
            check=True,
        )
    bundle = out / "texas-dc-inventory"
    subprocess.run(
        [
            sys.executable,
            str(root / "studies/txdc/release_census.py"),
            "--bundle",
            str(bundle),
            "--from-results",
        ],
        check=True,
        cwd=root,
    )
    shutil.make_archive(str(bundle), "zip", root_dir=bundle)
    shutil.rmtree(bundle)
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
