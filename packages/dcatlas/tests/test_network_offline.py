"""Network-facing helpers exercised against an in-memory session (no network access)."""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from dcatlas import geocode
from dcatlas.rawstore import RawStore
from dcatlas.sources import cyrusone, icis_air, tabs, tceq_psei

FIXTURES = Path(__file__).parent / "fixtures"


class Response:
    def __init__(self, url: str, body: bytes | str, status: int = 200, ctype: str = "text/html"):
        self.content = body.encode() if isinstance(body, str) else body
        self.text = self.content.decode("utf-8", errors="replace")
        self.url = url
        self.status_code = status
        self.headers = {"Content-Type": ctype}
        self.request = type("R", (), {"url": url})()

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self) -> Any:
        return json.loads(self.text)


class Session:
    def __init__(self, route: Callable[[str, str, Any], Response]):
        self.route = route
        self.calls: list[tuple[str, str]] = []

    def get(self, url: str, **_: Any) -> Response:
        self.calls.append(("GET", url))
        return self.route("GET", url, None)

    def post(self, url: str, data: Any = None, **_: Any) -> Response:
        self.calls.append(("POST", url))
        return self.route("POST", url, data)


def store(tmp_path: Path) -> RawStore:
    return RawStore(tmp_path / "raw", tmp_path / "raw" / "MANIFEST.jsonl", repo_root=tmp_path)


SEARCH_HTML = (
    '<select name="filter-location-city"><option value="1">Dallas</option></select>'
    '<select name="filter-location-county"><option value="57">Dallas</option></select>'
    '<script src="/TABS/bundles/projectSearchJs?v=1"></script>'
)
SCRIPT = 'case 3001:return"Registered";case 9002:return"New Construction";'


def test_tabs_lookups_search_and_projects(tmp_path: Path) -> None:
    rows = [{"ProjectNumber": f"TABS20260000{i}", "City": 1} for i in range(3)]

    def route(method: str, url: str, data: Any) -> Response:
        if method == "GET" and url == tabs.SEARCH_PAGE:
            return Response(url, SEARCH_HTML)
        if method == "GET" and "projectSearchJs" in url:
            return Response(url, SCRIPT, ctype="text/javascript")
        if method == "POST":
            start, length = int(data["start"]), int(data["length"])
            batch = rows[start : start + length]
            return Response(
                url, json.dumps({"data": batch, "recordsFiltered": 3}), ctype="application/json"
            )
        if method == "GET" and "/Project/" in url:
            return Response(url, (FIXTURES / "tabs_project.html").read_text())
        raise AssertionError(url)

    s = Session(route)
    st = store(tmp_path)
    lk = tabs.fetch_lookups(s, st)  # type: ignore[arg-type]
    assert lk.city == {1: "Dallas"} and lk.status == {3001: "Registered"}
    got = tabs.search(s, {"OwnerName": "x"}, store=st, page_length=2, pause_s=0)  # type: ignore[arg-type]
    assert [r["ProjectNumber"] for r in got] == [r["ProjectNumber"] for r in rows]
    projects = list(tabs.fetch_projects(s, ["TABS2026000001"], store=st, pause_s=0))  # type: ignore[arg-type]
    assert projects[0]["source_url"].endswith("TABS2026000001")
    assert len((tmp_path / "raw" / "MANIFEST.jsonl").read_text().splitlines()) == 5
    assert tabs.session().headers["User-Agent"]
    with pytest.raises(ValueError):
        tabs.parse_lookups("<html></html>", SCRIPT)
    bad = Session(lambda m, u, d: Response(u, "<html>no script</html>"))
    with pytest.raises(ValueError):
        tabs.fetch_lookups(bad)  # type: ignore[arg-type]


def test_geocode_batch_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(geocode, "MAX_BATCH", 2)
    body = (
        '"1","1 Main St, Dallas, TX, 75201","Match","Exact","1 MAIN ST","-96.8,32.8",'
        '"1","L","48","113","0001","1000"\n'
    )

    def route(method: str, url: str, data: Any) -> Response:
        assert method == "POST" and url == geocode.BATCH_URL
        return Response(url, body, ctype="text/csv")

    rows = [(str(i), "1 Main St", "Dallas", "TX", "75201") for i in range(3)]
    df, raws = geocode.batch(rows, Session(route))  # type: ignore[arg-type]
    assert len(raws) == 2 and len(df) == 2
    assert df["county_geoid"].iloc[0] == "48113" and df["lat"].iloc[0] == pytest.approx(32.8)


def test_cyrusone_fetch(tmp_path: Path) -> None:
    html = (FIXTURES / "company_facility.html").read_text()
    url = "https://www.cyrusone.com/data-centers/north-america/texas/dallas-carrollton"
    s = Session(lambda m, u, d: Response(u, html))
    out = list(cyrusone.fetch_facilities(s, [url, url], store=store(tmp_path), pause_s=0))  # type: ignore[arg-type]
    assert len(out) == 2 and out[0]["slug"] == "dallas-carrollton"


def test_icis_air_read_tables() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ICIS-AIR_FACILITIES.csv", "PGM_SYS_ID,FACILITY_NAME\nTX1,DATA CENTER A\n")
        z.writestr("ICIS-AIR_PROGRAM_SUBPARTS.csv", "PGM_SYS_ID,PROGRAM_CODE\nTX1,CAANSPS\n")
    fac, sub = icis_air.read_tables(buf.getvalue())
    assert fac.iloc[0]["FACILITY_NAME"] == "DATA CENTER A" and len(sub) == 1


def test_psei_read_workbook() -> None:
    frame = pd.DataFrame(
        {
            "RN": ["RN1"],
            "SITE": ["Data Center"],
            "SIC": [7374],
            "REPORTING YEAR": [2020],
            "COMPANY": ["Example"],
            "NOX (TPY)": [1.5],
        }
    )
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        frame.to_excel(w, sheet_name="2020", index=False)
        frame.to_excel(w, sheet_name="Notes", index=False)
    out = tceq_psei.read_workbook(buf.getvalue())
    assert len(out) == 1 and int(out["year"].iloc[0]) == 2020
    with pytest.raises(ValueError):
        tceq_psei.normalize(pd.DataFrame({"RN": ["x"]}))
