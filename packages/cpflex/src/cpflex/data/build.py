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
    STATION_ZONE,
    fuel_mix_wide,
    read_dam_spp,
    read_eia930_ercot,
    read_fuel_mix,
    read_ghcnh_temperature,
    read_native_load,
    read_rt_adders,
    read_rt_spp,
    read_seven_day_forecast,
    zone_temperature,
)

__all__ = [
    "build_dam_prices",
    "build_eia930",
    "build_fuel_mix",
    "build_native_load",
    "build_rt_adders",
    "build_rt_prices",
    "build_seven_day_forecast",
    "build_weather",
    "main",
]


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


def build_rt_prices(root: Path) -> pd.DataFrame:
    files = sorted((root / "data/raw/ercot/rtm_spp_historical").glob("*.zip"))
    parts = [read_rt_spp(f, points=("HB_HUBAVG", "HB_NORTH", "HB_HOUSTON")) for f in files]
    out = pd.concat(parts).sort_index()
    return out[~out.index.duplicated(keep="last")]


def build_dam_prices(root: Path) -> pd.DataFrame:
    files = sorted((root / "data/raw/ercot/dam_spp_historical").glob("*.zip"))
    parts = [read_dam_spp(f, points=("HB_HUBAVG", "HB_NORTH", "HB_HOUSTON")) for f in files]
    out = pd.concat(parts).sort_index()
    return out[~out.index.duplicated(keep="last")]


def build_rt_adders(root: Path) -> pd.DataFrame:
    files = sorted((root / "data/raw/ercot/rt_price_adders_15min").glob("*.zip"))
    out = pd.concat([read_rt_adders(f) for f in files]).sort_index()
    return out[~out.index.duplicated(keep="last")]


def build_weather(root: Path) -> pd.DataFrame:
    raw = root / "data/raw/noaa/ghcnh"
    stations: dict[str, list[pd.Series]] = {}
    for f in sorted(raw.glob("*.parquet")):
        icao = f.name.split("_")[0]
        if icao in STATION_ZONE:
            stations.setdefault(icao, []).append(read_ghcnh_temperature(f))
    series = {}
    for icao, parts in stations.items():
        s = pd.concat(parts).sort_index()
        series[icao] = s[~s.index.duplicated(keep="first")]
    return zone_temperature(series)


def build_seven_day_forecast(root: Path) -> pd.DataFrame:
    return read_seven_day_forecast(root / "data/raw/ercot/seven_day_load_forecast_np3_565")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument(
        "tables",
        nargs="*",
        default=[
            "fuel_mix",
            "native_load",
            "eia930",
            "rt_prices",
            "rt_adders",
            "weather",
            "seven_day_forecast",
            "dam_prices",
        ],
    )
    args = ap.parse_args(argv)
    root = args.root.resolve()
    targets = {
        "fuel_mix": (build_fuel_mix, "data/interim/ercot/fuel_mix_15min.parquet"),
        "native_load": (build_native_load, "data/interim/ercot/native_load_hourly.parquet"),
        "eia930": (build_eia930, "data/interim/eia/eia930_ercot_hourly.parquet"),
        "rt_prices": (build_rt_prices, "data/interim/ercot/rt_hub_prices_15min.parquet"),
        "rt_adders": (build_rt_adders, "data/interim/ercot/rt_price_adders_15min.parquet"),
        "weather": (build_weather, "data/interim/noaa/zone_temperature_hourly.parquet"),
        "dam_prices": (build_dam_prices, "data/interim/ercot/dam_hub_prices_hourly.parquet"),
        "seven_day_forecast": (
            build_seven_day_forecast,
            "data/interim/ercot/seven_day_forecast_in_use.parquet",
        ),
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
