"""Geocoder response parsing, address normalization and clustering."""

from __future__ import annotations

import pandas as pd
import pytest

from dcatlas import geocode, link


def test_parse_result_rows() -> None:
    text = (
        '"1","100 EXAMPLE RD, TOWN, TX, 75000","Match","Exact","100 EXAMPLE RD, TOWN, TX, 75000",'
        '"-97.1,32.9","123","L","48","113","012345","1001"\n'
        '"2","1 NOWHERE, X, TX, 00000","No_Match"\n'
    )
    df = geocode.parse_result(text)
    assert df.loc[0, "lon"] == pytest.approx(-97.1) and df.loc[0, "lat"] == pytest.approx(32.9)
    assert df.loc[0, "county_geoid"] == "48113"
    assert df.loc[1, "match"] == "No_Match" and pd.isna(df.loc[1, "lat"])
    assert pd.isna(df.loc[1, "county_geoid"])


def test_batch_csv_quotes_commas() -> None:
    out = geocode.to_batch_csv([("1", "100 A Rd, Bldg 2", "Town", "TX", "75000")])
    assert out.strip() == '1,"100 A Rd, Bldg 2",Town,TX,75000'


@pytest.mark.parametrize(
    ("raw", "norm"),
    [
        ("1649 West Frankford Road, Suite 200", "1649 W FRANKFORD RD"),
        ("9554 Westover Hills Blvd.", "9554 WESTOVER HILLS BLVD"),
        ("FM 56 & County Road 3610A", "FM 56 & CO RD 3610A"),
        ("Farm Road 56", "FM 56"),
        (None, ""),
    ],
)
def test_normalize_street(raw: str | None, norm: str) -> None:
    assert link.normalize_street(raw) == norm


def test_cluster_by_address_and_distance() -> None:
    rec = pd.DataFrame(
        {
            "street_norm": ["1 A RD", "1 A RD", "5 B DR", "9 C ST", ""],
            "lat": [30.0, float("nan"), 30.0010, 31.0, 30.0005],
            "lon": [-97.0, float("nan"), -97.0, -97.0, -97.0],
        }
    )
    labels = link.cluster(rec, radius_m=150.0)
    assert labels.tolist() == [0, 0, 0, 3, 0]
    assert link.cluster(rec, radius_m=10.0).tolist() == [0, 0, 2, 3, 4]


def test_parse_county() -> None:
    from dcatlas.geocode import county_url, parse_county

    payload = {
        "result": {"geographies": {"Counties": [{"GEOID": "48439", "NAME": "Tarrant County"}]}}
    }
    assert parse_county(payload) == "48439"
    assert parse_county({"result": {"geographies": {"Counties": []}}}) is None
    assert parse_county({}) is None
    assert "x=-97.25&y=32.98" in county_url(32.98, -97.25)
