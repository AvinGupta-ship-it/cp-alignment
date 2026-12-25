"""TABS parsing, classification and raw storage (synthetic fixture; no real personal data)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from dcatlas.rawstore import RawStore
from dcatlas.sources import tabs

FIXTURE = Path(__file__).parent / "fixtures" / "tabs_project.html"


def test_parse_project_keeps_entity_fields_only() -> None:
    row = tabs.parse_project(FIXTURE.read_text(encoding="utf-8"))
    assert row["project_name"] == "Example Campus DC2 Fit Out"
    assert row["location_address"] == "100 Example Way, Example City, TX 75000"
    assert row["owner_name"] == "Example Data Centers LLC"
    assert row["owner_address"] == "1 Corporate Pl, Suite 1 Example City, Texas 75000"
    assert row["square_footage"] == "10,000 ft 2" or row["square_footage"] == "10,000 ft2"
    assert row["design_firm_name"] == "Example Architects PLLC"
    assert "exterior generators" in row["scope_of_work"]
    assert set(row) <= set(tabs.RETAINED_LABELS.values())
    flat = json.dumps(row)
    assert "SYNTHETIC PERSON" not in flat
    assert re.search(r"\(?\d{3}\)?[ -]\d{3}[ -]\d{4}", flat) is None


def test_lookups_from_page_and_script() -> None:
    page = (
        '<select name="filter-location-city"><option value=""></option>'
        '<option value="606">Fort Worth</option></select>'
        '<select name="filter-location-county"><option value="2220">Tarrant</option></select>'
    )
    script = 'case 3008:return"Project Registered";case 9003:return"Additions to Existing Building"'
    lk = tabs.parse_lookups(page, script)
    assert lk.city == {606: "Fort Worth"} and lk.county == {2220: "Tarrant"}
    assert lk.status == {3008: "Project Registered"}
    assert lk.type_of_work == {9003: "Additions to Existing Building"}
    rows = tabs.decode_rows(
        [
            {
                "ProjectNumber": "TABS1",
                "City": 606,
                "County": 2220,
                "ProjectStatus": 3008,
                "TypeOfWork": 9003,
                "EstimatedCost": 5.0,
            }
        ],
        lk,
    )
    assert rows[0]["city"] == "Fort Worth" and rows[0]["type_of_work"].startswith("Additions")
    with pytest.raises(ValueError):
        tabs.parse_lookups("", script)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Interior fit out of data halls", True),
        ("New Data Center Building 3", True),
        ("datacenter expansion", True),
        ("Hyperscale campus phase 2", True),
        ("Colocation suite build-out", True),
        ("Office restroom remodel", False),
        ("Data entry office", False),
        ("Centerpoint substation fence", False),
    ],
)
def test_data_center_classifier(text: str, expected: bool) -> None:
    assert tabs.mentions_data_center(text) is expected


def test_project_url_rejects_unexpected_numbers() -> None:
    assert tabs.project_url("TABS2027001907").endswith("/TABS2027001907")
    with pytest.raises(ValueError):
        tabs.project_url("../x")


def test_rawstore_writes_manifest(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "raw", tmp_path / "raw" / "MANIFEST.jsonl", repo_root=tmp_path)
    rec = store.save(
        b"{}",
        "census/tabs/x.json",
        url="u",
        final_url="u",
        http_status=200,
        content_type="application/json",
        source_id="DS-30",
        request_body='{"a": "1"}',
    )
    assert rec.path == "raw/census/tabs/x.json" and rec.bytes == 2
    line = json.loads((tmp_path / "raw" / "MANIFEST.jsonl").read_text().strip())
    assert line["sha256"] == rec.sha256 and line["request_body"] == '{"a": "1"}'
