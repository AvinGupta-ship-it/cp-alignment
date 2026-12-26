"""ERCOT Public API client against an in-memory session (placeholder environment values)."""

from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from cpflex.data import ercot_api


class Resp:
    def __init__(self, status: int = 200, payload: Any = None, content: bytes = b""):
        self.status_code, self._payload, self.content = status, payload, content

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeSession:
    def __init__(self, script: list[Resp], posts: list[Resp]):
        self.script, self.posts = list(script), list(posts)
        self.requests: list[tuple[str, str]] = []

    def post(self, url: str, **_: Any) -> Resp:
        return self.posts.pop(0)

    def request(self, method: str, url: str, **_: Any) -> Resp:
        self.requests.append((method, url))
        return self.script.pop(0)


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ("ERCOT_API_USERNAME", "ERCOT_API_PASSWORD", "ERCOT_API_KEY"):
        monkeypatch.setenv(k, "placeholder")
    monkeypatch.setattr(ercot_api.time, "sleep", lambda _s: None)


def archives() -> list[dict[str, Any]]:
    return [
        {"docId": 1, "postDatetime": "2024-07-01T08:30:00", "friendlyName": "a"},
        {"docId": 2, "postDatetime": "2024-07-01T14:40:00", "friendlyName": "b"},
        {"docId": 3, "postDatetime": "2024-07-02T08:44:00-05:00", "friendlyName": "c"},
    ]


def test_select_postings() -> None:
    sel = ercot_api.select_postings(archives(), ["08:45", "14:45"])
    cuts = {s["docId"]: s["cuts"] for s in sel}
    assert cuts["1"] == ["2024-07-01T08:45"] and cuts["2"] == ["2024-07-01T14:45"]
    assert cuts["3"] == ["2024-07-02T08:45"]
    assert ercot_api.select_postings([], ["08:45"]) == []


def test_client_retries_and_token(env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    session = FakeSession(
        [
            Resp(401),
            Resp(429),
            Resp(200, {"_meta": {"totalPages": 2}, "archives": archives()[:2]}),
            Resp(200, {"_meta": {"totalPages": 2}, "archives": archives()[2:]}),
        ],
        [Resp(200, {"id_token": "t1"}), Resp(200, {"id_token": "t2"})],
    )
    monkeypatch.setattr(ercot_api.requests, "Session", lambda: session)
    c = ercot_api.Client()
    out = ercot_api.list_archive(c, "np3-565-cd", "2024-07-01T00:00:00", "2024-07-02T23:59:59")
    assert len(out) == 3 and c.token == "t2"
    bad = FakeSession([], [Resp(400)])
    monkeypatch.setattr(ercot_api.requests, "Session", lambda: bad)
    with pytest.raises(SystemExit):
        ercot_api.Client()._token()


def test_missing_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ERCOT_API_KEY", raising=False)
    with pytest.raises(SystemExit):
        ercot_api.Client()


def test_main_downloads_and_records(
    env: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("1.zip", b"one")
        z.writestr("2.zip", b"two")
    session = FakeSession(
        [
            Resp(200, {"_meta": {"totalPages": 1}, "archives": archives()[:2]}),
            Resp(200, content=buf.getvalue()),
        ],
        [Resp(200, {"id_token": "t"})],
    )
    monkeypatch.setattr(ercot_api.requests, "Session", lambda: session)
    assert (
        ercot_api.main(["--out", str(tmp_path), "--start", "2024-07-01", "--end", "2024-07-01"])
        == 0
    )
    recs = [json.loads(x) for x in (tmp_path / "manifest.jsonl").read_text().splitlines()]
    assert {r["file"] for r in recs} == {"1.zip", "2.zip"} and (tmp_path / "1.zip").exists()
    assert json.loads((tmp_path / "listing.json").read_text())[0]["docId"] == 1
