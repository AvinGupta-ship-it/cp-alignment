"""Validate the locally compiled AERMOD and BPIP-PRIME against EPA's distributed test cases.

AERMOD: selected test cases from EPA's test-case archive for version 26135 (point sources with
gaseous and particulate output, NO2 by ARM2 and PVMRM, PRIME downwash) are run with the local
build, and every "VALUE IS" entry of the result tables is compared with EPA's reference output.
BPIP-PRIME: the distributed test inputs are run and their AERMOD building lines compared with the
reference outputs.

Usage: python studies/txdc/e28_aermod_validation.py
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "models"
BIN = ROOT / "build" / "models"
OUT = ROOT / "results" / "e28"
VERSION = "aermet26135_aermod26135"
CASES = ("testgas", "testprt2", "hrdow", "no2_1yrAK_arm2", "pvmrm")
VALUE = re.compile(r"VALUE IS\s+([0-9.Ee+-]+)")


def values(text: str) -> list[float]:
    return [float(x) for x in VALUE.findall(text)]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        with zipfile.ZipFile(RAW / "aermod/aermod_test_cases.zip") as zf:
            for name in zf.namelist():
                if name.startswith(f"{VERSION}/") and (
                    "/inputs/" in name or "/meteorology/" in name or "/Outputs/" in name
                ):
                    zf.extract(name, t)
        base = t / VERSION
        for d in ("postfiles", "plotfiles", "local"):
            (base / d).mkdir(exist_ok=True)
        for case in CASES:
            subprocess.run(
                [str(BIN / "aermod"), f"{case}.inp", f"../local/{case}.out"],
                cwd=base / "inputs",
                check=True,
                capture_output=True,
                timeout=3600,
            )
            mine = values((base / "local" / f"{case}.out").read_text(errors="replace"))
            ref = values((base / "Outputs" / f"{case}.out").read_text(errors="replace"))
            diffs = [abs(x - y) / max(abs(y), 1e-12) for x, y in zip(mine, ref, strict=False)]
            rows.append(
                {
                    "model": "AERMOD 26135",
                    "case": case,
                    "values": len(mine),
                    "reference_values": len(ref),
                    "difference": "relative",
                    "max_difference": max(diffs) if diffs else float("nan"),
                }
            )
        bp = t / "bpip"
        bp.mkdir()
        with zipfile.ZipFile(RAW / "bpipprm/bpipprime.zip") as zf:
            zf.extractall(bp)
        files = {p.name.lower(): p for p in bp.iterdir()}
        for case in ("a1p", "a1st", "a5p", "a5lt"):
            work = bp / case
            work.mkdir()
            (work / "fort.10").write_bytes(files[f"{case}.inp"].read_bytes())
            subprocess.run([str(BIN / "bpipprm")], cwd=work, check=True, capture_output=True)

            def so(text: str) -> list[list[float]]:
                out = []
                for line in text.splitlines():
                    if line.strip().startswith("SO "):
                        out.append([float(v) for v in line.split()[3:]])
                return out

            got = so((work / "fort.12").read_text())
            exp = so(files[f"{case}s.out"].read_text(errors="replace").replace("\r", ""))
            diff = max(
                (
                    abs(a - b)
                    for ra, rb in zip(got, exp, strict=True)
                    for a, b in zip(ra, rb, strict=True)
                ),
                default=float("nan"),
            )
            rows.append(
                {
                    "model": "BPIP-PRIME 04274",
                    "case": case,
                    "values": len(got),
                    "reference_values": len(exp),
                    "difference": "absolute (m)",
                    "max_difference": diff,
                }
            )
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "aermod_validation.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
