"""60-day SCED disclosure parsing (synthetic data)."""

from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime

import pandas as pd
import pytest

from cpflex.data import sced60


def _zip() -> bytes:
    rows = [
        ("10/26/2026 16:30:15", "N", "A_CC1_1", "300", "ON", "290", "280"),
        ("10/26/2026 16:35:15", "N", "A_CC1_1", "300", "ON", "290", "300"),
        ("10/26/2026 16:59:59", "N", "A_CC1_1", "300", "ON", "290", "290"),
        ("10/26/2026 17:00:15", "N", "A_CC1_1", "300", "ON", "290", "0"),
        ("10/26/2026 16:30:15", "N", "B_UNIT", "100", "ON", "90", "50"),
        ("10/26/2026 16:31:15", "Y", "A_CC1_1", "300", "ON", "290", "-999"),
    ]
    header = list(sced60.COLUMNS) + ["Other"]
    buf = io.StringIO()
    buf.write(",".join(f'"{h}"' for h in header) + "\n")
    for r in rows:
        buf.write(",".join(f'"{v}"' for v in (*r, "x")) + "\n")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("60d_SCED_Gen_Resource_Data-25-DEC-26.csv", buf.getvalue())
        z.writestr("60d_Load_Resource_Data_in_SCED-25-DEC-26.csv", "x\n")
    return out.getvalue()


def test_resource_output_and_window_mean() -> None:
    df = sced60.resource_output(_zip(), ["A_CC1_1"])
    assert set(df["resource"]) == {"A_CC1_1"} and len(df) == 5
    assert set(sced60.resource_output(_zip(), prefix="B_")["resource"]) == {"B_UNIT"}
    m = sced60.window_mean(df, datetime(2026, 10, 26, 16, 30))
    assert m["A_CC1_1"] == pytest.approx((280 + 300 + 290) / 3)


def test_listing_operating_day() -> None:
    listing = {
        "ListDocsByRptTypeRes": {
            "DocumentList": [
                {
                    "Document": {
                        "DocID": "1",
                        "PublishDate": "2026-12-25T05:07:56-06:00",
                        "ConstructedName": "x.zip",
                        "ContentSize": "10",
                    }
                },
                {
                    "Document": {
                        "DocID": "2",
                        "PublishDate": "2024-03-24T04:42:46-06:00",
                        "ConstructedName": "y.zip",
                        "ContentSize": "11",
                    }
                },
            ]
        }
    }
    df = sced60.parse_listing(json.dumps(listing))
    assert list(df["doc_id"]) == ["2", "1"]
    assert df["operating_day"].iloc[1] == date(2026, 10, 26)
    assert sced60.operating_days_covered(df) == (date(2024, 1, 24), date(2026, 10, 26))
    assert isinstance(df, pd.DataFrame)
