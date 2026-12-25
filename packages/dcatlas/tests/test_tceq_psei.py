"""TCEQ emissions-inventory normalization and candidate selection (synthetic rows)."""

from __future__ import annotations

import pandas as pd
import pytest

from dcatlas.sources import tceq_psei


def _sheet() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "RN": ["RN1", "RN2", "RN3", "RN4"],
            "ACCOUNT": ["A1", "A2", "A3", "A4"],
            "COMPANY": ["Example Cloud LLC", "Example Asphalt", "CYRUSONE LLC", "Example Bank"],
            "SITE": ["Campus 1", "Plant 5", "SAT CAMPUS", "Operations Data Center"],
            "COUNTY": ["BEXAR"] * 4,
            "REGION": [13] * 4,
            "LOCATION": ["x"] * 4,
            "NEAR CITY": ["SAN ANTONIO"] * 4,
            "ZIP": ["78251"] * 4,
            "LATITUDE": [29.5] * 4,
            "LONGITUDE": [-98.7] * 4,
            "SIC": [7374, 2951, "4813", 6021],
            "SIC DESCRIPTION": ["COMPUTER PROCESSING", "PAVING", "TELEPHONE", "BANKS"],
            "REPORTING YEAR": [2023] * 4,
            "CO TPY": [1.0, 2.0, 3.0, 4.0],
            "NOX TPY": ["5.5", 1.0, 2.0, None],
            "Pb TPY": [None] * 4,
            "PM TPY": [0.1] * 4,
            "PM10 TPY": [0.1] * 4,
            "PM2.5 TPY": [0.1] * 4,
            "SO2 TPY": [0.0] * 4,
            "VOC TPY": [0.2] * 4,
        }
    )


def test_normalize_and_candidates() -> None:
    df = tceq_psei.normalize(_sheet())
    assert df["nox_tpy"].iloc[0] == pytest.approx(5.5)
    assert str(df["sic"].dtype) == "Int64"
    c = tceq_psei.candidates(df)
    assert list(c["rn"]) == ["RN1", "RN3", "RN4"]
    assert list(c["match_sic"]) == [True, False, False]
    assert list(c["match_name"]) == [False, True, True]


def test_layout_check() -> None:
    with pytest.raises(ValueError):
        tceq_psei.normalize(pd.DataFrame({"X": [1]}))
