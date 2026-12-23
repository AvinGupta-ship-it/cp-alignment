"""Write the generated values file, its audit table and the main-paper tables."""

from __future__ import annotations

import argparse
from pathlib import Path

import tables
import values


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args().root.resolve()
    reg = values.write(root)
    tables.write(root)
    print(f"{len(reg.entries)} values; tables 1-3")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
