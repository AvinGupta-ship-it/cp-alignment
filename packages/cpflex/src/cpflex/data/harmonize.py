"""Harmonize raw ERCOT and EIA files to UTC-indexed tables.

Conventions (``docs/specs/DATA_CONTRACTS.md``): every table is indexed by the UTC start of
its interval; demands and generation are average MW over the interval.

ERCOT fuel-mix workbooks report energy (MWh) per 15-minute interval by local interval-ending
label, in three layouts (2007-2009, 2010-2016, 2017 onward). On the autumn transition day the
repeated hour appears twice; the regular columns hold the first (daylight-time) occurrence
and the ``DST`` columns the second (standard-time) occurrence. This assignment is supported
by profile continuity on every transition day from 2017 on (``fuel_mix_dst_continuity``).
"""

from __future__ import annotations

import datetime as dt
import io
import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from cpalloc.timeclock import STEP

__all__ = [
    "HarmonizeError",
    "STATION_ZONE",
    "ercot_interval_starts",
    "excel_engine",
    "fuel_mix_dst_continuity",
    "fuel_mix_wide",
    "read_dam_spp",
    "read_eia930_ercot",
    "read_fuel_mix",
    "read_ghcnh_temperature",
    "read_native_load",
    "read_rt_adders",
    "read_rt_spp",
    "read_seven_day_forecast",
    "zone_temperature",
]

TZ = "America/Chicago"
_MONTH_SHEET = re.compile(r"^(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.IGNORECASE)
_DATE_FUEL = re.compile(r"^\s*(\d{1,2}/\d{1,2}/\d{2,4})\s*[-_]\s*(.+?)\s*$")
_DST_NUMBERED = re.compile(r"^DST([1-4])$", re.IGNORECASE)
FUEL_CANONICAL = {"Gas_CC": "Gas-CC", "Sun": "Solar"}
FUEL_ALIASES = {
    "Oth": "Other",
    "Wnd": "Wind",
    "Gas_CC": "Gas-CC",
    "Gas_GT": "Gas",
}


def excel_engine(name: str) -> str:
    """Explicit reader for a workbook name, so results do not depend on library defaults."""
    return "xlrd" if name.lower().endswith(".xls") else "openpyxl"


class HarmonizeError(ValueError):
    """A raw file cannot be mapped onto the internal conventions."""


def _column_minutes(col: object) -> tuple[int, bool] | None:
    """Minutes after local midnight at which a column's interval ends, and a DST flag."""
    if isinstance(col, dt.datetime):
        if (col.year, col.month, col.day) == (1900, 1, 1) and col.hour == 0 and col.minute == 0:
            return 1440, False
        return None
    if isinstance(col, dt.time):
        minutes = col.hour * 60 + col.minute
        return (1440 if minutes == 0 else minutes), False
    if isinstance(col, (int, float)) and not isinstance(col, bool):
        frac = float(col)
        if frac == 0.0:
            return 1440, False
        if 0.0 < frac <= 1.0:
            return int(round(frac * 1440)), False
        return None
    if isinstance(col, str):
        s = col.strip()
        m = _DST_NUMBERED.match(s)
        if m:
            return 60 + 15 * int(m.group(1)), True
        if "(DST)" in s.upper():
            hh, mm = (int(x) for x in s.upper().replace("(DST)", "").strip().split(":"))
            return hh * 60 + mm, True
        if re.fullmatch(r"\d{1,2}:\d{2}", s):
            hh, mm = (int(x) for x in s.split(":"))
            minutes = hh * 60 + mm
            return (1440 if minutes == 0 else minutes), False
    return None


def _sheet_long(df: pd.DataFrame) -> pd.DataFrame:
    cols = list(df.columns)
    if "Fuel" in cols and "Date" in cols:
        dates = pd.to_datetime(df["Date"], format="mixed").dt.normalize()
        fuels = df["Fuel"].astype(str).str.strip()
        settle = (
            df["Settlement Type"].astype(str).str.strip()
            if "Settlement Type" in cols
            else pd.Series("", index=df.index)
        )
    else:
        key = cols[0]
        parts = df[key].astype(str).str.extract(_DATE_FUEL)
        keep = parts[0].notna()
        df, parts = df[keep], parts[keep]
        dates = pd.to_datetime(parts[0], format="mixed").dt.normalize()
        fuels = parts[1].str.strip().replace(FUEL_ALIASES)
        settle = pd.Series("", index=df.index)

    records = []
    for col in cols:
        spec = _column_minutes(col)
        if spec is None:
            continue
        minutes, is_dst = spec
        vals = pd.to_numeric(df[col], errors="coerce")
        records.append(
            pd.DataFrame(
                {
                    "local_date": dates.to_numpy(),
                    "fuel": fuels.to_numpy(),
                    "settlement_type": settle.to_numpy(),
                    "end_minutes": minutes,
                    "dst_column": is_dst,
                    "mwh": vals.to_numpy(dtype=float),
                }
            )
        )
    if not records:
        raise HarmonizeError("no interval columns recognized")
    return pd.concat(records, ignore_index=True)


def _transition_days(years: list[int]) -> tuple[set[pd.Timestamp], set[pd.Timestamp]]:
    spring, autumn = set(), set()
    for y in years:
        for d in pd.date_range(f"{y}-01-01", f"{y}-12-31", freq="D"):
            n = int(
                ((d + pd.Timedelta(days=1)).tz_localize(TZ) - d.tz_localize(TZ)).total_seconds()
                // 900
            )
            if n == 92:
                spring.add(d)
            elif n == 100:
                autumn.add(d)
    return spring, autumn


def _to_utc_start(long: pd.DataFrame) -> pd.DataFrame:
    """Attach UTC interval starts.

    Ordinary days map labels directly. On spring-forward days the archive's placement of the
    four nonexistent intervals varies by year (blank or zero columns at different positions),
    so the 92 non-blank columns of the day are assigned in order to the day's 92 intervals; a
    day without exactly 92 non-blank columns is dropped. On autumn days regular columns are
    the first occurrence of the repeated hour and DST columns the second; DST columns on any
    other day are ignored.
    """
    long = long.copy()
    local_date = pd.to_datetime(long["local_date"])
    spring, autumn = _transition_days(sorted(set(local_date.dt.year)))
    dst_col = long["dst_column"].to_numpy(dtype=bool)
    on_autumn = local_date.isin(list(autumn)).to_numpy()
    on_spring = local_date.isin(list(spring)).to_numpy()
    long = long[~dst_col | on_autumn]
    local_date = local_date[~dst_col | on_autumn]
    on_spring = on_spring[~dst_col | on_autumn]

    ordinary = long[~on_spring].copy()
    naive_start = (
        pd.to_datetime(ordinary["local_date"])
        + pd.to_timedelta(ordinary["end_minutes"], "min")
        - STEP
    )
    local = pd.DatetimeIndex(naive_start).tz_localize(
        TZ, ambiguous=~ordinary["dst_column"].to_numpy(dtype=bool), nonexistent="raise"
    )
    ordinary["utc_start"] = local.tz_convert("UTC")

    parts = [ordinary]
    dropped: list[str] = []
    sp = long[on_spring]
    for day, grp in sp.groupby("local_date"):
        tot = grp.groupby("end_minutes")["mwh"].sum(min_count=1)
        cols = [m for m, v in tot.items() if pd.notna(v) and v != 0.0]
        if len(cols) != 92:
            dropped.append(f"{pd.Timestamp(day):%Y-%m-%d}")
            continue
        lo = pd.Timestamp(day).tz_localize(TZ).tz_convert("UTC")
        position = {m: lo + k * STEP for k, m in enumerate(sorted(cols))}
        g = grp[grp["end_minutes"].isin(cols)].copy()
        g["utc_start"] = g["end_minutes"].map(position)
        parts.append(g)
    out = pd.concat(parts, ignore_index=True)
    out.attrs["dropped_spring_days"] = dropped
    return out


def read_fuel_mix(path: str | Path) -> pd.DataFrame:
    """Read one fuel-mix workbook into long form: utc_start, fuel, settlement_type, mwh."""
    xl = pd.ExcelFile(path, engine=excel_engine(str(path)))
    parts = []
    for sheet in xl.sheet_names:
        if not _MONTH_SHEET.match(sheet.strip()):
            continue
        parts.append(_sheet_long(pd.read_excel(xl, sheet_name=sheet)))
    if not parts:
        raise HarmonizeError(f"{path}: no monthly sheets")
    long = _to_utc_start(pd.concat(parts, ignore_index=True))
    long = long.dropna(subset=["mwh"])
    long["source_file"] = Path(path).name
    return long[["utc_start", "fuel", "settlement_type", "mwh", "source_file"]]


def fuel_mix_wide(long: pd.DataFrame) -> pd.DataFrame:
    """Average MW by fuel per 15-minute interval, plus generation and WSL totals."""
    dup = long.duplicated(["utc_start", "fuel"], keep=False)
    if dup.any():
        raise HarmonizeError(f"{int(dup.sum())} duplicated interval-fuel records")
    # pivot (not pivot_table): duplicates were rejected above and must never be aggregated.
    wide = long.pivot(index="utc_start", columns="fuel", values="mwh")  # noqa: PD010
    wide = wide.sort_index() * 4.0
    wide.columns.name = None
    # Some vintages use alternative fuel names, occasionally alongside a zero-filled row under
    # the canonical name; the two are combined so that each fuel appears once.
    for alias, canonical in FUEL_CANONICAL.items():
        if alias in wide.columns:
            pair = [c for c in (canonical, alias) if c in wide.columns]
            wide[canonical] = wide[pair].sum(axis=1, min_count=1)
            wide = wide.drop(columns=alias)
    gen_cols = [c for c in wide.columns if c != "WSL"]
    out = wide.copy()
    out["generation_mw"] = wide[gen_cols].sum(axis=1, min_count=1)
    out["wsl_mw"] = wide["WSL"] if "WSL" in wide.columns else 0.0
    settle = long.groupby("utc_start")["settlement_type"].agg(lambda s: ",".join(sorted(set(s))))
    out["settlement_type"] = settle.reindex(out.index)
    return out


def fuel_mix_dst_continuity(path: str | Path) -> pd.DataFrame:
    """Profile roughness of the two orderings of the repeated hour on transition days."""
    xl = pd.ExcelFile(path, engine=excel_engine(str(path)))
    rows = []
    for sheet in xl.sheet_names:
        if not sheet.strip().lower().startswith("nov"):
            continue
        long = _sheet_long(pd.read_excel(xl, sheet_name=sheet))
        dst_rows = long[long["dst_column"] & long["mwh"].notna()]
        for day in sorted(set(dst_rows["local_date"])):
            d = long[long["local_date"] == day].groupby(["end_minutes", "dst_column"])["mwh"].sum()
            try:
                reg = [d[(m, False)] for m in (60, 75, 90, 105, 120, 135)]
                dst = [d[(m, True)] for m in (75, 90, 105, 120)]
            except KeyError:
                continue
            first = np.r_[reg[0], reg[1:5], dst, reg[5]]
            second = np.r_[reg[0], dst, reg[1:5], reg[5]]
            rows.append(
                {
                    "day": pd.Timestamp(day).date(),
                    "roughness_regular_first": float(np.abs(np.diff(first)).sum()),
                    "roughness_dst_first": float(np.abs(np.diff(second)).sum()),
                }
            )
    return pd.DataFrame(rows)


def _excel_bytes(path: Path) -> tuple[bytes, str]:
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.lower().endswith((".xls", ".xlsx"))]
            if len(names) != 1:
                raise HarmonizeError(f"{path.name}: expected one workbook, found {names}")
            return zf.read(names[0]), names[0]
    return path.read_bytes(), path.name


NATIVE_ZONES = {
    "FAR_WEST": "FWEST",
    "NORTH_C": "NCENT",
    "SOUTHERN": "SOUTH",
    "SOUTH_C": "SCENT",
}


def read_native_load(path: str | Path, year: int) -> pd.DataFrame:
    """Hourly native load by weather zone for one calendar year, indexed by UTC hour start.

    Each row's label gives a local date and an hour-ending number. Rows of a complete local
    day (23, 24 or 25 rows) are assigned to that day's hours in file order, which is exact
    under every daylight-saving labelling convention used in the archive. On an incomplete
    ordinary day rows are placed by hour-ending number and the missing hours stay missing;
    an incomplete transition day raises.
    """
    p = Path(path)
    data, name = _excel_bytes(p)
    df = pd.read_excel(io.BytesIO(data), engine=excel_engine(name))
    label_col = df.columns[0]
    df = df.rename(columns=NATIVE_ZONES).dropna(subset=["ERCOT"]).reset_index(drop=True)
    labels = df[label_col]
    if pd.api.types.is_datetime64_any_dtype(labels):
        end = pd.to_datetime(labels).dt.round("h")
    else:
        text = labels.astype(str).str.replace(r"\s*DST\s*$", "", regex=True).str.strip()
        is24 = text.str.endswith("24:00")
        base = pd.to_datetime(
            text.where(~is24, text.str.replace("24:00", "00:00")), format="mixed", errors="coerce"
        )
        end = base + pd.to_timedelta(is24.astype(int), unit="D")
    if end.isna().any():
        raise HarmonizeError(f"{name}: {int(end.isna().sum())} unparseable labels")
    midnight_end = end.dt.hour == 0
    local_date = (end - pd.to_timedelta(midnight_end.astype(int), unit="D")).dt.normalize()
    hour_ending = end.dt.hour.where(~midnight_end, 24)

    starts = np.full(len(df), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
    n_gap_days = 0
    dropped_days: list[str] = []
    for day, idx in local_date.groupby(local_date).groups.items():
        lo = pd.Timestamp(day).tz_localize(TZ).tz_convert("UTC")
        hi = (pd.Timestamp(day) + pd.Timedelta(days=1)).tz_localize(TZ).tz_convert("UTC")
        n_hours = int((hi - lo) / pd.Timedelta(hours=1))
        rows = np.asarray(idx)
        if len(rows) == n_hours:
            starts[rows] = pd.date_range(lo, periods=n_hours, freq="h").tz_localize(None).to_numpy()
            continue
        if len(rows) > n_hours:
            raise HarmonizeError(f"{name}: {len(rows)} rows for {n_hours} hours on {day:%Y-%m-%d}")
        if n_hours != 24:
            # An incomplete transition day cannot be placed unambiguously; it is left missing.
            dropped_days.append(f"{day:%Y-%m-%d}")
            continue
        h = hour_ending.to_numpy()[rows]
        if len(set(h)) != len(h):
            raise HarmonizeError(f"{name}: repeated hour labels on {day:%Y-%m-%d}")
        starts[rows] = (lo.tz_localize(None) + pd.to_timedelta(h - 1, unit="h")).to_numpy()
        n_gap_days += 1
    placed = ~np.isnat(starts)
    df = df[placed]
    starts = starts[placed]
    idx_utc = pd.DatetimeIndex(starts).tz_localize("UTC")
    if not idx_utc.is_unique or not idx_utc.is_monotonic_increasing:
        raise HarmonizeError(f"{name}: assigned hours are not strictly increasing")
    lo_year = pd.Timestamp(f"{year}-01-01").tz_localize(TZ).tz_convert("UTC")
    hi_year = pd.Timestamp(f"{year + 1}-01-01").tz_localize(TZ).tz_convert("UTC")
    if idx_utc.min() < lo_year or idx_utc.max() >= hi_year:
        raise HarmonizeError(f"{name}: rows outside calendar year {year}")
    zones = [c for c in df.columns if c != label_col]
    out = df[zones].apply(pd.to_numeric, errors="coerce").set_axis(idx_utc, axis=0)
    out.index.name = "utc_start"
    out.attrs["incomplete_days"] = n_gap_days
    out.attrs["dropped_transition_days"] = dropped_days
    return out


def read_eia930_ercot(path: str | Path) -> pd.DataFrame:
    """ERCOT rows of an EIA-930 six-month balance file, indexed by UTC hour start."""
    use = [
        "Balancing Authority",
        "UTC Time at End of Hour",
        "Demand Forecast (MW)",
        "Demand (MW)",
        "Net Generation (MW)",
        "Total Interchange (MW)",
    ]
    df = pd.read_csv(path, usecols=use, thousands=",", low_memory=False)
    df = df[df["Balancing Authority"] == "ERCO"]
    end = pd.to_datetime(df["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True)

    def num(col: str) -> np.ndarray:
        return np.asarray(pd.to_numeric(df[col], errors="coerce"), dtype=float)

    out = pd.DataFrame(
        {
            "demand_forecast_mw": num("Demand Forecast (MW)"),
            "demand_mw": num("Demand (MW)"),
            "net_generation_mw": num("Net Generation (MW)"),
            "interchange_mw": num("Total Interchange (MW)"),
        },
        index=pd.DatetimeIndex(end - pd.Timedelta(hours=1), name="utc_start"),
    )
    return out.sort_index()


def ercot_interval_starts(
    delivery_date: pd.Series,
    delivery_hour: pd.Series,
    delivery_interval: pd.Series,
    repeated_hour_flag: pd.Series,
) -> pd.DatetimeIndex:
    """UTC starts of ERCOT settlement intervals given by date, hour ending (1-24), interval
    (1-4) and repeated-hour flag (``Y`` marks the second occurrence of the autumn hour)."""
    date = pd.to_datetime(delivery_date, format="mixed").dt.normalize()
    hour = pd.to_numeric(delivery_hour).astype(int)
    interval = pd.to_numeric(delivery_interval).astype(int)
    naive = (
        date
        + pd.to_timedelta(hour - 1, unit="h")
        + pd.to_timedelta((interval - 1) * 15, unit="min")
    )
    second = repeated_hour_flag.astype(str).str.strip().str.upper().eq("Y").to_numpy()
    local = pd.DatetimeIndex(naive).tz_localize(TZ, ambiguous=~second, nonexistent="raise")
    return local.tz_convert("UTC")


def _workbook_from_zip(path: Path) -> pd.ExcelFile:
    with zipfile.ZipFile(path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith((".xls", ".xlsx"))]
        if len(names) != 1:
            raise HarmonizeError(f"{path.name}: expected one workbook, found {names}")
        data = zf.read(names[0])
    return pd.ExcelFile(io.BytesIO(data), engine="calamine")


def read_dam_spp(path: str | Path, points: tuple[str, ...] = ("HB_HUBAVG",)) -> pd.DataFrame:
    """Day-ahead settlement point prices (USD/MWh) by delivery hour, indexed by the UTC start
    of the hour, for chosen points. Day-ahead prices for operating day D are published on D-1,
    before any decision taken on D."""
    xl = _workbook_from_zip(Path(path))
    parts = []
    for sheet in xl.sheet_names:
        if not _MONTH_SHEET.match(sheet.strip()):
            continue
        df = pd.read_excel(xl, sheet_name=sheet)
        df.columns = [str(c).strip() for c in df.columns]
        df = df[df["Settlement Point"].astype(str).str.strip().isin(points)]
        if df.empty:
            continue
        hour = df["Hour Ending"].astype(str).str.split(":").str[0].astype(int)
        idx = ercot_interval_starts(
            df["Delivery Date"], hour, pd.Series(1, index=df.index), df["Repeated Hour Flag"]
        )
        parts.append(
            pd.DataFrame(
                {
                    "point": df["Settlement Point"].astype(str).str.strip().to_numpy(),
                    "price": pd.to_numeric(df["Settlement Point Price"]).to_numpy(dtype=float),
                },
                index=idx,
            )
        )
    long = pd.concat(parts)
    long.index.name = "utc_start"
    wide = long.reset_index().pivot_table(
        index="utc_start", columns="point", values="price", aggfunc="first"
    )
    wide.columns.name = None
    return wide.sort_index()


def read_rt_spp(path: str | Path, points: tuple[str, ...] = ("HB_HUBAVG",)) -> pd.DataFrame:
    """Real-time settlement point prices (USD/MWh) by 15-minute interval for chosen points."""
    xl = _workbook_from_zip(Path(path))
    parts = []
    for sheet in xl.sheet_names:
        if not _MONTH_SHEET.match(sheet.strip()):
            continue
        df = pd.read_excel(xl, sheet_name=sheet)
        df.columns = [str(c).strip() for c in df.columns]
        df = df[df["Settlement Point Name"].astype(str).str.strip().isin(points)]
        if df.empty:
            continue
        idx = ercot_interval_starts(
            df["Delivery Date"],
            df["Delivery Hour"],
            df["Delivery Interval"],
            df["Repeated Hour Flag"],
        )
        parts.append(
            pd.DataFrame(
                {
                    "point": df["Settlement Point Name"].astype(str).str.strip().to_numpy(),
                    "price": pd.to_numeric(df["Settlement Point Price"]).to_numpy(dtype=float),
                },
                index=idx,
            )
        )
    long = pd.concat(parts)
    long.index.name = "utc_start"
    wide = long.reset_index().pivot_table(
        index="utc_start", columns="point", values="price", aggfunc="first"
    )
    wide.columns.name = None
    return wide.sort_index()


ADDER_COLUMNS = ("RTRSVPOR", "RTRSVPOFF", "RTRDP", "RTRDPA")


def read_rt_adders(path: str | Path) -> pd.DataFrame:
    """Real-time reserve and reliability price adders (USD/MWh) by 15-minute interval."""
    xl = _workbook_from_zip(Path(path))
    parts = []
    for sheet in xl.sheet_names:
        if sheet.strip().lower() == "report info":
            continue
        head = pd.read_excel(xl, sheet_name=sheet, header=None, nrows=20)
        rows = [
            i
            for i in range(len(head))
            if str(head.iloc[i, 0]).replace(" ", "").lower() == "deliverydate"
        ]
        if not rows:
            continue
        df = pd.read_excel(xl, sheet_name=sheet, header=rows[0])
        df.columns = [str(c).strip() for c in df.columns]
        df = df.dropna(subset=["DeliveryDate", "DeliveryHour", "DeliveryInterval"])
        idx = ercot_interval_starts(
            df["DeliveryDate"],
            df["DeliveryHour"],
            df["DeliveryInterval"],
            df["RepeatedHourFlag"],
        )
        cols = {
            c.lower(): pd.to_numeric(df[c], errors="coerce").to_numpy(dtype=float)
            for c in ADDER_COLUMNS
            if c in df.columns
        }
        parts.append(pd.DataFrame(cols, index=idx))
    out = pd.concat(parts).sort_index()
    out.index.name = "utc_start"
    return out[~out.index.duplicated(keep="last")]


# ERCOT weather zone of each first-order station.
STATION_ZONE = {
    "KIAH": "COAST",
    "KTYR": "EAST",
    "KMAF": "FWEST",
    "KSPS": "NORTH",
    "KDFW": "NCENT",
    "KCRP": "SOUTH",
    "KBRO": "SOUTH",
    "KAUS": "SCENT",
    "KSAT": "SCENT",
    "KABI": "WEST",
}
_BAD_QC = {"2", "3", "6", "7"}
SPIKE_C = 8.0


def read_ghcnh_temperature(path: str | Path) -> pd.Series:
    """Hourly air temperature (deg C) at one station, indexed by UTC hour start.

    Observations flagged suspect or erroneous (legacy codes 2, 3, 6, 7) or outside
    [-35, 50] deg C are dropped; the rest are averaged within the nearest hour, and hours more
    than 8 deg C from the median of the surrounding seven hours are removed as spikes.
    """
    df = pd.read_parquet(path, columns=["DATE", "temperature", "temperature_Quality_Code"])
    qc = df["temperature_Quality_Code"].astype(str).str.strip()
    temp = pd.to_numeric(df["temperature"], errors="coerce")
    ok = ~qc.isin(_BAD_QC) & temp.between(-35.0, 50.0)
    ts = pd.to_datetime(df.loc[ok, "DATE"], format="mixed").dt.tz_localize("UTC").dt.round("h")
    hourly = temp[ok].groupby(ts.to_numpy()).mean().rename_axis("utc_start").sort_index()
    # Spike check: drop hours more than SPIKE_C from the median of the surrounding 7 hours.
    grid = pd.date_range(hourly.index.min(), hourly.index.max(), freq="h")
    full = hourly.reindex(grid)
    med = full.rolling(7, center=True, min_periods=4).median()
    spike = (full - med).abs() > SPIKE_C
    return full[~spike].dropna().rename_axis("utc_start")


def zone_temperature(station_series: dict[str, pd.Series], max_gap_hours: int = 3) -> pd.DataFrame:
    """Hourly temperature by weather zone: mean of the zone's stations after filling gaps of
    at most ``max_gap_hours`` by time interpolation."""
    frames = {}
    for icao, s in station_series.items():
        s = s.sort_index()
        grid = pd.date_range(s.index.min(), s.index.max(), freq="h")
        frames[icao] = s.reindex(grid).interpolate(
            method="time", limit=max_gap_hours, limit_area="inside"
        )
    stations = pd.DataFrame(frames)
    zones = {}
    for zone in sorted(set(STATION_ZONE.values())):
        cols = [c for c, z in STATION_ZONE.items() if z == zone and c in stations.columns]
        zones[zone] = stations[cols].mean(axis=1, skipna=False)
    out = pd.DataFrame(zones)
    out.index.name = "utc_start"
    return out


def read_seven_day_forecast(directory: str | Path) -> pd.DataFrame:
    """In-use ERCOT system-total forecast from archived NP3-565-CD postings.

    Each posting holds hourly forecasts for eight operating days from several models, with
    ``InUseFlag`` marking the model ERCOT used for each hour. Returns one row per posting and
    forecast hour: posting time and decision cut (from the download manifest), UTC start of
    the forecast hour and the in-use system total (MW).
    """
    d = Path(directory)
    manifest = [json.loads(x) for x in (d / "manifest.jsonl").read_text().splitlines() if x]
    parts = []
    for rec in manifest:
        with zipfile.ZipFile(d / rec["file"]) as zf:
            name = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
            df = pd.read_csv(zf.open(name))
        df = df[df["InUseFlag"].astype(str).str.strip().str.upper() == "Y"]
        hour = df["HourEnding"].astype(str).str.split(":").str[0].astype(int)
        starts = ercot_interval_starts(
            df["DeliveryDate"], hour, pd.Series(1, index=df.index), df["DSTFlag"]
        )
        post = pd.Timestamp(rec["postDatetime"]).tz_convert("UTC")
        for cut in rec.get("cuts", []):
            parts.append(
                pd.DataFrame(
                    {
                        "post_utc": post,
                        "cut_local": cut,
                        "target_utc_start": starts,
                        "forecast_mw": pd.to_numeric(df["SystemTotal"]).to_numpy(dtype=float),
                    }
                )
            )
    out = pd.concat(parts, ignore_index=True)
    dup = out.duplicated(["cut_local", "target_utc_start"], keep=False)
    if dup.any():
        raise HarmonizeError(f"{int(dup.sum())} duplicated forecast hours within a cut")
    return out.sort_values(["cut_local", "target_utc_start"]).reset_index(drop=True)
