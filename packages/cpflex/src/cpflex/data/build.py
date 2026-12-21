"""Build harmonized interim tables from acquired raw files.

Outputs (Parquet, UTC interval starts):
``data/interim/ercot/fuel_mix_15min.parquet``, ``data/interim/ercot/native_load_hourly.parquet``,
``data/interim/eia/eia930_ercot_hourly.parquet``.
"""

from __future__ import annotations

import argparse
import re
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

from cpflex.data.harmonize import (
    fuel_mix_wide,
    read_eia930_ercot,
    read_fuel_mix,
    read_native_load,
)


def build_fuel_mix(root: Path) -> pd.DataFrame:
    raw = root / "data/raw/ercot/fuel_mix"
    longs = []
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(raw / "FuelMixReport_PreviousYears.zip") as zf:
            zf.extractall(tmp)
        files = sorted(Path(tmp).rglob("IntGen*"))
        names = {f.name.lower() for f in files}
        files += [f for f in sorted(raw.glob("IntGen*")) if f.name.lower() not in names]
        for f in files:
            longs.append(read_fuel_mix(f))
    long = pd.concat(longs, ignore_index=True)
    return fuel_mix_wide(long)


def build_native_load(root: Path) -> pd.DataFrame:
    parts = []
    for f in sorted((root / "data/raw/ercot/native_load_hourly").iterdir()):
        m = re.search(r"(\d{4})", f.name)
        if m is None:
            continue
        parts.append(read_native_load(f, int(m.group(1))))
    out = pd.concat(parts).sort_index()
    if not out.index.is_unique:
        raise ValueError("overlapping native load years")
    return out


def build_eia930(root: Path) -> pd.DataFrame:
    files = sorted((root / "data/raw/eia/eia930_balance").glob("*.csv"))
    parts = [read_eia930_ercot(f) for f in files]
    out = pd.concat(parts).sort_index()
    return out[~out.index.duplicated(keep="last")]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("tables", nargs="*", default=["fuel_mix", "native_load", "eia930"])
    args = ap.parse_args(argv)
    root = args.root.resolve()
    targets = {
        "fuel_mix": (build_fuel_mix, "data/interim/ercot/fuel_mix_15min.parquet"),
        "native_load": (build_native_load, "data/interim/ercot/native_load_hourly.parquet"),
        "eia930": (build_eia930, "data/interim/eia/eia930_ercot_hourly.parquet"),
    }
    for name in args.tables:
        fn, rel = targets[name]
        df = fn(root)
        out = root / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out)
        print(f"{name}: {len(df):,} rows, {df.index.min()} to {df.index.max()} -> {rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
