from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from cpflex.data import harmonize as h
from cpflex.events.proxy import system_demand

TZ = "America/Chicago"


@pytest.mark.parametrize(
    ("col", "expected"),
    [
        (dt.time(0, 15), (15, False)),
        (dt.time(0, 0), (1440, False)),
        (dt.datetime(1900, 1, 1, 0, 0), (1440, False)),
        ("0:00", (1440, False)),
        ("17:45", (1065, False)),
        ("01:15 (DST)", (75, True)),
        ("02:00 (DST)", (120, True)),
        ("DST3", (105, True)),
        (0.010416666666666666, (15, False)),
        (0, (1440, False)),
        ("Total", None),
        ("Settlement Type", None),
    ],
)
def test_column_minutes(col, expected):
    assert h._column_minutes(col) == expected


def _day_frame(day: str, minutes: list[int], dst: list[bool], values: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "local_date": pd.Timestamp(day),
            "fuel": "Gas",
            "settlement_type": "FINAL",
            "end_minutes": minutes,
            "dst_column": dst,
            "mwh": values,
        }
    )


def test_autumn_day_orders_regular_before_dst_columns():
    minutes = list(range(15, 1441, 15)) + [75, 90, 105, 120]
    dst = [False] * 96 + [True] * 4
    out = h._to_utc_start(_day_frame("2024-11-03", minutes, dst, list(range(100))))
    starts = out.set_index(["end_minutes", "dst_column"])["utc_start"]
    assert len(set(out["utc_start"])) == 100
    assert starts[(75, False)] == pd.Timestamp("2024-11-03 06:00", tz="UTC")
    assert starts[(75, True)] == pd.Timestamp("2024-11-03 07:00", tz="UTC")


@pytest.mark.parametrize("blank", [[3, 4, 5, 6], [8, 9, 10, 11], [92, 93, 94, 95]])
def test_spring_day_assigns_nonblank_columns_in_order(blank):
    minutes = list(range(15, 1441, 15))
    values = [0.0 if i in blank else float(i + 1) for i in range(96)]
    out = h._to_utc_start(_day_frame("2024-03-10", minutes, [False] * 96, values))
    out = out.sort_values("utc_start")
    assert len(out) == 92
    lo = pd.Timestamp("2024-03-10").tz_localize(TZ).tz_convert("UTC")
    assert out["utc_start"].iloc[0] == lo
    assert (out["utc_start"].diff().dropna() == pd.Timedelta(minutes=15)).all()
    assert out["mwh"].is_monotonic_increasing


def test_dst_columns_ignored_outside_transition_day():
    minutes = list(range(15, 1441, 15)) + [75]
    dst = [False] * 96 + [True]
    out = h._to_utc_start(_day_frame("2024-07-01", minutes, dst, list(range(97))))
    assert len(out) == 96


def _native_labels(year: int) -> list[str]:
    labels = []
    for day in pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="D"):
        lo = day.tz_localize(TZ)
        n = int(((day + pd.Timedelta(days=1)).tz_localize(TZ) - lo) / pd.Timedelta(hours=1))
        if n == 24:
            labels += [f"{day:%m/%d/%Y} {hh:02d}:00" for hh in range(1, 25)]
        elif n == 23:  # ERCOT labels hour ending 02:00 and skips 03:00
            labels += [f"{day:%m/%d/%Y} {hh:02d}:00" for hh in [1, 2, *range(4, 25)]]
        else:
            labels += [f"{day:%m/%d/%Y} {hh:02d}:00" for hh in [1, 2]]
            labels += [f"{day:%m/%d/%Y} 02:00 DST"]
            labels += [f"{day:%m/%d/%Y} {hh:02d}:00" for hh in range(3, 25)]
    return labels


def test_native_load_assignment_with_dst_and_gap(tmp_path):
    labels = _native_labels(2024)
    df = pd.DataFrame(
        {"Hour Ending": labels, "COAST": 1.0, "ERCOT": np.arange(len(labels), dtype=float)}
    )
    gap_row = labels.index("07/04/2024 15:00")
    df = df.drop(index=gap_row)
    path = tmp_path / "Native_Load_2024.xlsx"
    df.to_excel(path, index=False)
    out = h.read_native_load(path, 2024)
    assert len(out) == 8784 - 1
    assert out.index.is_unique and out.index.is_monotonic_increasing
    missing = pd.Timestamp("2024-07-04 14:00").tz_localize(TZ).tz_convert("UTC")
    assert missing not in out.index
    assert out.loc[pd.Timestamp("2024-11-03 07:00", tz="UTC"), "ERCOT"] == labels.index(
        "11/03/2024 02:00 DST"
    )
    assert out.attrs["incomplete_days"] == 1


def test_system_demand_arithmetic_and_short_gap_interpolation():
    idx = pd.date_range("2024-07-01 05:00", periods=16, freq="15min", tz="UTC")
    fm = pd.DataFrame({"generation_mw": 1000.0, "wsl_mw": -50.0}, index=idx)
    hours = pd.date_range("2024-07-01 05:00", periods=4, freq="h", tz="UTC")
    eia = pd.DataFrame({"interchange_mw": [100.0, np.nan, 300.0, 400.0]}, index=hours)
    out = system_demand(fm, eia)
    assert out["demand_mw"].iloc[0] == pytest.approx(1000 - 50 - 100)
    assert out["interchange_mw"].iloc[4] == pytest.approx(200.0)
    assert out["interchange_interpolated"].iloc[4:8].all()
    assert not out["interchange_interpolated"].iloc[:4].any()


def test_ercot_api_posting_selection():
    from cpflex.data.ercot_api import select_postings

    archives = [
        {"docId": h, "postDatetime": f"2024-07-01T{h:02d}:31:00", "friendlyName": "x"}
        for h in range(24)
    ]
    chosen = {r["docId"]: r["cuts"] for r in select_postings(archives, ["08:45", "14:45"])}
    assert chosen == {"8": ["2024-07-01T08:45"], "14": ["2024-07-01T14:45"]}
