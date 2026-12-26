"""List or check the public API of cpalloc, cpflex and dcatlas.

The public API is every name in the ``__all__`` of every module of the three packages. From
1.0.0 the snapshot in ``docs/public_api.txt`` may only grow within a major version; removing or
renaming a listed name requires 2.0.0.

Usage::

    python tools/public_api.py --write   # regenerate the snapshot
    python tools/public_api.py           # list names absent from the installed packages
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil
import sys
from pathlib import Path

PACKAGES = ("cpalloc", "cpflex", "dcatlas")
SNAPSHOT = Path(__file__).resolve().parents[1] / "docs" / "public_api.txt"


def public_names() -> list[str]:
    out = []
    for pkg in PACKAGES:
        root = importlib.import_module(pkg)
        modules = [root] + [
            importlib.import_module(m.name) for m in pkgutil.walk_packages(root.__path__, f"{pkg}.")
        ]
        for mod in modules:
            out += [f"{mod.__name__}.{n}" for n in getattr(mod, "__all__", [])]
    return sorted(set(out))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    names = public_names()
    if args.write:
        SNAPSHOT.write_text("\n".join(names) + "\n")
        print(f"{len(names)} public names written to {SNAPSHOT.name}")
        return 0
    frozen = SNAPSHOT.read_text().split()
    missing = sorted(set(frozen) - set(names))
    for name in missing:
        print("missing:", name)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
