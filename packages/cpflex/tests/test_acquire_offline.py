"""Acquisition: resolvers, downloads, vintages and manifests against an in-memory session."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import requests

from cpflex.data import acquire, registry
from cpflex.data.registry import Source


class Resp:
    def __init__(self, url: str, body: bytes = b"", status: int = 200, payload: Any = None):
        self.url, self.status_code = url, status
        self.content = body
        self.text = body.decode("utf-8", errors="replace")
        self.headers = {"Content-Type": "application/octet-stream"}
        self._payload = payload

    def json(self) -> Any:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def iter_content(self, n: int) -> Any:
        for i in range(0, len(self.content), n):
            yield self.content[i : i + n]

    def close(self) -> None:
        pass


class FakeSession:
    def __init__(self, table: dict[str, Any]):
        self.table = table
        self.n: dict[str, int] = {}

    def get(self, url: str, **_: Any) -> Resp:
        self.n[url] = self.n.get(url, 0) + 1
        v = self.table[url]
        if callable(v):
            return v(url, self.n[url])
        if isinstance(v, Exception):
            raise v
        return v if isinstance(v, Resp) else Resp(url, v)


ISD = "USAF,WBAN,ICAO,CTRY,END\n722590,03927,KDFW,US,20251231\n722590,99999,KDFW,US,20301231\n"
GHCN = "GHCN_ID,NAME\nUSW00003927,DFW\n"


def test_resolvers(monkeypatch: pytest.MonkeyPatch) -> None:
    s = FakeSession(
        {
            "https://x.test/page": b'<a href="/f/a_2024.csv">a</a><a href="/f/b.pdf">b</a>',
            registry.ERCOT_MIS_LIST.format(report_type_id=1): Resp(
                "u",
                payload={
                    "ListDocsByRptTypeRes": {
                        "DocumentList": [{"Document": {"DocID": "9", "FriendlyName": "rpt"}}]
                    }
                },
            ),
            registry.ISD_HISTORY: ISD.encode(),
            registry.GHCNH_STATIONS: GHCN.encode(),
        }
    )
    links = Source(
        "X-1", "x", "x", "page_links", {"page": "https://x.test/page", "pattern": r"\.csv$"}
    )
    assert [a.filename for a in acquire.resolve(links, s)] == ["a_2024.csv"]  # type: ignore[arg-type]
    mis = Source("X-2", "y", "y", "ercot_mis", {"report_type_id": 1})
    assert acquire.resolve(mis, s)[0].filename == "rpt_9.zip"  # type: ignore[arg-type]
    eia = Source("X-3", "z", "z", "eia930", {"first_year": 2015, "last_year": 2016})
    assert len(acquire.resolve(eia, s)) == 3  # type: ignore[arg-type]
    gh = Source("X-4", "w", "w", "ghcnh", {"icao": ["KDFW"], "first_year": 2020, "last_year": 2021})
    arts = acquire.resolve(gh, s)  # type: ignore[arg-type]
    assert arts[0].filename == "KDFW_USW00003927_2020.parquet" and len(arts) == 2
    with pytest.raises(LookupError):
        acquire._resolve_ghcnh_stations(ISD, GHCN, ["KXYZ"])
    with pytest.raises(ValueError):
        acquire.resolve(Source("X-5", "v", "v", "bogus", {}), s)  # type: ignore[arg-type]


def test_download_manifest_and_vintage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(acquire.time, "sleep", lambda _s: None)
    body = {"v": b"first"}

    def served(url: str, n: int) -> Resp:
        return Resp(url, body["v"])

    s = FakeSession(
        {"https://x.test/a.csv": served, "https://x.test/gone.csv": Resp("g", status=404)}
    )
    src = Source("X-1", "src", "src", "urls", {"urls": ["https://x.test/a.csv"]})
    art = acquire.resolve(src, s)[0]  # type: ignore[arg-type]
    rec = acquire.download(art, src, tmp_path, s)  # type: ignore[arg-type]
    assert rec is not None and rec.bytes == 5
    again = acquire.download(art, src, tmp_path, s)  # type: ignore[arg-type]
    assert again == rec and s.n["https://x.test/a.csv"] == 1
    body["v"] = b"second"
    newer = acquire.download(art, src, tmp_path, s, refresh=True)  # type: ignore[arg-type]
    assert newer is not None and "__vintage_" in newer.path
    lines = (tmp_path / "data/raw/MANIFEST.jsonl").read_text().splitlines()
    assert len(lines) == 2 and json.loads(lines[1])["sha256"] == newer.sha256
    assert len(acquire.load_manifest(tmp_path)) == 2
    gone = acquire.Artifact("X-1", "https://x.test/gone.csv", "gone.csv")
    assert acquire.download(gone, src, tmp_path, s) is None  # type: ignore[arg-type]


def test_retries_then_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(acquire.time, "sleep", lambda _s: None)
    flaky = FakeSession({"u": lambda url, n: Resp(url, b"ok") if n >= 3 else Resp(url, status=503)})
    assert acquire._get(flaky, "u").content == b"ok"  # type: ignore[arg-type]
    dead = FakeSession({"d": requests.ConnectionError("down")})
    with pytest.raises(RuntimeError):
        acquire._get(dead, "d")  # type: ignore[arg-type]


def test_acquire_and_main_dry_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    src = Source("X-9", "nine", "nine", "urls", {"urls": ["https://x.test/n.csv"]})
    monkeypatch.setattr(registry, "SOURCES", (*registry.SOURCES, src))
    monkeypatch.setattr(acquire, "_session", lambda: FakeSession({"https://x.test/n.csv": b"abc"}))
    got = list(acquire.acquire(["X-9"], tmp_path))
    assert got[0][1] is not None and got[0][1].bytes == 3
    assert acquire.main(["X-9", "--root", str(tmp_path), "--dry-run"]) == 0
    assert "n.csv" in capsys.readouterr().out
    assert acquire.main(["X-9", "--root", str(tmp_path)]) == 0
    assert "acquired or verified: 1" in capsys.readouterr().out
