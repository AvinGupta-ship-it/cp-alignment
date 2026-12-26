"""Workbook parsers, the official 4CP archive helpers, the source registry and run sidecars,
exercised on synthetic files in the published layouts."""

from __future__ import annotations

import json
import subprocess
import zipfile
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook

from cpflex import provenance
from cpflex.data import official, registry
from cpflex.data.parse import ParseError, parse_4cp_calculation, parse_rate_matrix

HEADER = [
    "TDSP Code",
    "Name",
    "DUNS",
    "June\n6/19/2019 17:00",
    "July\n7/16/2019 16:45",
    "August\n8/12/2019 17:00",
    "September\n9/6/2019 16:30",
    "Average",
]


def write_4cp(path: Path, *, labelled_total: bool = True, title: str | None = None) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "4CP CALC"
    ws.append([title or "2019 Four Coincident Peak Calculations"])
    ws.append([])
    ws.append([])
    ws.append(HEADER)
    ws.append(["T1", "Utility One", "111", 1000.0, 1100.0, 1200.0, 900.0, 1050.0])
    ws.append(["T2", "Utility Two", "222", 2000.0, 2100.0, 2200.0, 1900.0, 2050.0])
    ws.append(
        ["Total" if labelled_total else None, None, None, 3000.0, 3200.0, 3400.0, 2800.0, 3100.0]
    )
    wb.save(path)


def test_parse_4cp_calculation(tmp_path: Path) -> None:
    p = tmp_path / "2019_4CP_revised.xlsx"
    write_4cp(p)
    c = parse_4cp_calculation(p)
    assert c.year == 2019 and c.ercot_totals_mw[8] == 3400.0 and c.ercot_average_mw == 3100.0
    assert list(c.dsp["tdsp_code"]) == ["T1", "T2"] and c.dsp["m7"].sum() == 3200.0
    assert c.interval_local_ending(7) == pd.Timestamp("2019-07-16 16:45")
    q = tmp_path / "unlabelled.xlsx"
    write_4cp(q, labelled_total=False)
    assert parse_4cp_calculation(q).ercot_totals_mw[6] == 3000.0
    bad = tmp_path / "bad.xlsx"
    write_4cp(bad, title="Some workbook")
    with pytest.raises(ParseError):
        parse_4cp_calculation(bad)


def test_parse_rate_matrix(tmp_path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Parameters"
    ws.append([None, None, None, None, None, 2019, None])
    ws.append(
        [
            "Transmission Owners",
            "Abbrev",
            "TCOS",
            "Docket No.",
            "Access Fee ($/kW)",
            "DSP 4CP (kW)",
            "TDSP Code",
        ]
    )
    ws.append(["Owner A", "OA", 1.0e9, "50001", 20.0, None, "T1"])
    ws.append(["Owner B", "OB", 2.0e9, "50002", 40.0, None, "T2"])
    ws.append(["TOTAL", None, 3.0e9, None, 60.0, 5.0e7, None])
    ws.append(["Postage Stamp Rate", None, 60.0])
    p = tmp_path / "matrix.xlsx"
    wb.save(p)
    m = parse_rate_matrix(p)
    assert m.measurement_year == 2019 and len(m.tsp) == 2
    assert m.total_tcos_usd == 3.0e9 and m.postage_stamp_usd_per_kw_yr == 60.0


def test_official_archive(tmp_path: Path) -> None:
    root = tmp_path
    raw = root / "data/raw/ercot/4cp_archive"
    raw.mkdir(parents=True)
    good = tmp_path / "2019_4CP_filed.xlsx"
    write_4cp(good)
    with zipfile.ZipFile(raw / "1996-2020_FourCoincidentPeakCalculations.zip", "w") as z:
        z.write(good, "2019/2019_4CP_filed.xlsx")
        z.writestr("2019/2019 PRELIMINARY 4CP.xlsx", b"not a workbook")
        z.writestr("2018/broken.xlsx", b"not a workbook")
    (root / "data/raw/ercot/4cp_np9_83_m").mkdir(parents=True)
    files = official.candidate_files(root)
    assert sorted(f.name for f in files) == ["2019_4CP_filed.xlsx", "broken.xlsx"]
    chosen, failures = official.official_calculations(root)
    assert list(chosen) == [2019] and failures and failures[0]["file"] == "broken.xlsx"
    iv = official.official_intervals(chosen)
    assert len(iv) == 4
    assert iv.loc[iv["month"] == 6, "utc_start"].iloc[0] == pd.Timestamp(
        "2019-06-19 21:45", tz="UTC"
    )


def test_registry_identifiers_unique_and_resolvable() -> None:
    ids = [s.source_id for s in registry.SOURCES]
    keys = [s.key for s in registry.SOURCES]
    assert len(ids) == len(set(ids)) and len(keys) == len(set(keys))
    assert registry.get(ids[0]).key == keys[0]
    with pytest.raises(KeyError):
        registry.get("DS-999")


def test_sidecar(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    out = tmp_path / "results"
    out.mkdir()
    inp = tmp_path / "input.csv"
    inp.write_text("a\n1\n")
    res = out / "r.csv"
    res.write_text("b\n2\n")
    path = provenance.write_sidecar(
        tmp_path,
        out,
        experiment="EX",
        config={"k": 1},
        inputs=[inp],
        outputs=[res],
        results={"x": 1.0},
    )
    rec = json.loads(path.read_text())
    assert rec["experiment"] == "EX" and rec["inputs"]["input.csv"] == provenance.sha256(inp)
    assert set(rec["code"]) == {"commit", "dirty"}
