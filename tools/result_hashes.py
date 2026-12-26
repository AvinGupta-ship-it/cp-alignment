"""Record or check SHA-256 digests of the tracked result tables.

``results/RESULT_HASHES.txt`` lists the digest of every ``results/*/*.csv`` and
``results/*/summary.json`` file. After rerunning the experiments, the check lists every file
whose content changed, so a rerun can be compared with the release.

Usage::

    python tools/result_hashes.py --write   # record the current digests
    python tools/result_hashes.py           # report files that differ from the record
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "results" / "RESULT_HASHES.txt"


def tracked() -> list[Path]:
    files = sorted((ROOT / "results").glob("*/*.csv")) + sorted(
        (ROOT / "results").glob("*/summary.json")
    )
    return sorted(set(files))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    current = {p.relative_to(ROOT).as_posix(): digest(p) for p in tracked()}
    if args.write:
        RECORD.write_text("".join(f"{h}  {p}\n" for p, h in sorted(current.items())))
        print(f"{len(current)} digests written to {RECORD.relative_to(ROOT)}")
        return 0
    recorded = dict(
        (line.split("  ", 1)[1], line.split("  ", 1)[0])
        for line in RECORD.read_text().splitlines()
        if line.strip()
    )
    changed = sorted(p for p in recorded if p in current and current[p] != recorded[p])
    missing = sorted(set(recorded) - set(current))
    added = sorted(set(current) - set(recorded))
    for label, items in (("changed", changed), ("missing", missing), ("new", added)):
        for p in items:
            print(f"{label}: {p}")
    print(
        f"{len(recorded)} recorded, {len(changed)} changed, {len(missing)} missing, "
        f"{len(added)} new"
    )
    return 1 if changed or missing else 0


if __name__ == "__main__":
    sys.exit(main())
