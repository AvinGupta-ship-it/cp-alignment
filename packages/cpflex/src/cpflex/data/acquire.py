"""Resolve, download and record public source artifacts.

Every file is written once to ``data/raw/<source key>/`` and recorded in
``data/raw/MANIFEST.jsonl`` with its URL, final URL, HTTP metadata, size, SHA-256
digest and UTC retrieval time. Existing files with a manifest record are not
downloaded again unless ``refresh=True``; a refreshed file whose digest differs is
stored under a new vintage name so that earlier analyses remain reproducible.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import requests

from cpflex.data import registry
from cpflex.data.registry import Source

__all__ = ["Artifact", "ManifestRecord", "acquire", "download", "load_manifest", "main", "resolve"]

CHUNK_BYTES = 1 << 20
MAX_ATTEMPTS = 4
TIMEOUT_S = (30, 300)


@dataclass(frozen=True)
class Artifact:
    """A single downloadable file belonging to a source."""

    source_id: str
    url: str
    filename: str


@dataclass(frozen=True)
class ManifestRecord:
    """Provenance record for one acquired file."""

    source_id: str
    url: str
    final_url: str
    path: str
    bytes: int
    sha256: str
    content_type: str
    http_status: int
    retrieved_utc: str
    via: str = ""


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"Accept": "*/*"})
    return s


def _get(session: requests.Session, url: str, *, stream: bool = False) -> requests.Response:
    """GET with bounded retries on connection errors and transient HTTP statuses."""
    last_exc: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.get(url, timeout=TIMEOUT_S, stream=stream, allow_redirects=True)
            if response.status_code in (429, 502, 503, 504):
                response.close()
                raise requests.HTTPError(f"transient HTTP {response.status_code}")
            return response
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
            last_exc = exc
            time.sleep(min(60.0, 2.0**attempt))
    raise RuntimeError(f"failed to retrieve {url}") from last_exc


def _filename_from_url(url: str) -> str:
    return unquote(Path(urlparse(url).path).name)


def resolve(source: Source, session: requests.Session) -> list[Artifact]:
    """List the artifacts of a source without downloading them."""
    p = source.params
    if source.resolver == "urls":
        return [Artifact(source.source_id, u, _filename_from_url(u)) for u in p["urls"]]

    if source.resolver == "page_links":
        page = _get(session, p["page"])
        page.raise_for_status()
        hrefs = re.findall(r'href="([^"]+)"', page.text)
        pattern = re.compile(p["pattern"])
        urls = sorted({urljoin(p["page"], h) for h in hrefs if pattern.search(h)})
        return [Artifact(source.source_id, u, _filename_from_url(u)) for u in urls]

    if source.resolver == "ercot_mis":
        listing = _get(session, registry.ERCOT_MIS_LIST.format(report_type_id=p["report_type_id"]))
        listing.raise_for_status()
        docs = listing.json()["ListDocsByRptTypeRes"]["DocumentList"]
        out = []
        for entry in docs:
            doc = entry["Document"]
            url = registry.ERCOT_MIS_DOWNLOAD.format(doc_id=doc["DocID"])
            out.append(Artifact(source.source_id, url, f"{doc['FriendlyName']}_{doc['DocID']}.zip"))
        return out

    if source.resolver == "eia930":
        out = []
        for year in range(p["first_year"], p["last_year"] + 1):
            for half in ("Jan_Jun", "Jul_Dec"):
                if year == 2015 and half == "Jan_Jun":
                    continue  # EIA-930 collection begins 1 July 2015
                url = registry.EIA930_SIX_MONTH.format(year=year, half=half)
                out.append(Artifact(source.source_id, url, _filename_from_url(url)))
        return out

    if source.resolver == "ghcnh":
        history = _get(session, registry.ISD_HISTORY)
        history.raise_for_status()
        listing = _get(session, registry.GHCNH_STATIONS)
        listing.raise_for_status()
        stations = _resolve_ghcnh_stations(history.text, listing.text, p["icao"])
        out = []
        for icao, station in stations.items():
            for year in range(p["first_year"], p["last_year"] + 1):
                url = registry.GHCNH_ACCESS.format(year=year, station=station)
                out.append(Artifact(source.source_id, url, f"{icao}_{station}_{year}.parquet"))
        return out

    raise ValueError(f"unsupported resolver: {source.resolver}")


def _resolve_ghcnh_stations(
    isd_history_csv: str, ghcnh_list_csv: str, icao_codes: list[str]
) -> dict[str, str]:
    """Map ICAO codes to GHCN-hourly identifiers ``USW000<WBAN>``.

    The WBAN number is taken from the ISD station history (record with the latest end date)
    and the resulting identifier must appear in the GHCN-hourly station list.
    """
    best: dict[str, tuple[str, str]] = {}
    for row in csv.DictReader(io.StringIO(isd_history_csv)):
        icao = row.get("ICAO", "")
        wban = row.get("WBAN", "99999")
        if icao in icao_codes and row.get("CTRY") == "US" and wban != "99999":
            end = row.get("END", "")
            if icao not in best or end > best[icao][1]:
                best[icao] = (wban, end)
    known = {
        (row.get("GHCN_ID") or "").strip() for row in csv.DictReader(io.StringIO(ghcnh_list_csv))
    }
    found = {icao: f"USW000{wban}" for icao, (wban, _) in best.items()}
    missing = sorted(icao for icao in icao_codes if found.get(icao) not in known)
    if missing:
        raise LookupError(f"no GHCN-hourly USW station for ICAO codes: {missing}")
    return found


def _manifest_path(root: Path) -> Path:
    return root / "data" / "raw" / "MANIFEST.jsonl"


def load_manifest(root: Path) -> dict[str, ManifestRecord]:
    """Return manifest records keyed by repository-relative path."""
    path = _manifest_path(root)
    records: dict[str, ManifestRecord] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = ManifestRecord(**json.loads(line))
                records[rec.path] = rec
    return records


def _append_manifest(root: Path, record: ManifestRecord) -> None:
    path = _manifest_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(record), sort_keys=True) + "\n")


def download(
    artifact: Artifact,
    source: Source,
    root: Path,
    session: requests.Session,
    *,
    refresh: bool = False,
    manifest: dict[str, ManifestRecord] | None = None,
) -> ManifestRecord | None:
    """Download one artifact; return its manifest record, or ``None`` if it does not exist."""
    manifest = load_manifest(root) if manifest is None else manifest
    dest_dir = root / "data" / "raw" / source.key
    dest = dest_dir / artifact.filename
    rel = dest.relative_to(root).as_posix()
    if dest.exists() and rel in manifest and not refresh:
        return manifest[rel]

    response = _get(session, artifact.url, stream=True)
    if response.status_code == 404:
        response.close()
        return None
    response.raise_for_status()

    dest_dir.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    digest = hashlib.sha256()
    size = 0
    with tmp.open("wb") as fh:
        for chunk in response.iter_content(CHUNK_BYTES):
            fh.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    response.close()
    sha = digest.hexdigest()

    if dest.exists() and rel in manifest and manifest[rel].sha256 != sha:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        dest = dest.with_name(f"{dest.stem}__vintage_{stamp}{dest.suffix}")
        rel = dest.relative_to(root).as_posix()
    tmp.replace(dest)

    record = ManifestRecord(
        source_id=source.source_id,
        url=artifact.url,
        final_url=response.url,
        path=rel,
        bytes=size,
        sha256=sha,
        content_type=response.headers.get("Content-Type", ""),
        http_status=response.status_code,
        retrieved_utc=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    _append_manifest(root, record)
    manifest[rel] = record
    return record


def acquire(
    source_ids: list[str], root: Path, *, refresh: bool = False, dry_run: bool = False
) -> Iterator[tuple[Artifact, ManifestRecord | None]]:
    """Resolve and download all artifacts of the given sources, sequentially."""
    session = _session()
    manifest = load_manifest(root)
    for sid in source_ids:
        source = registry.get(sid)
        for artifact in resolve(source, session):
            if dry_run:
                yield artifact, None
                continue
            yield (
                artifact,
                download(artifact, source, root, session, refresh=refresh, manifest=manifest),
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Acquire registered public data sources.")
    parser.add_argument("sources", nargs="+", help="source identifiers, e.g. DS-04 R-01")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    parser.add_argument("--refresh", action="store_true", help="re-download and version changes")
    parser.add_argument("--dry-run", action="store_true", help="list artifacts only")
    args = parser.parse_args(argv)
    n_ok = n_missing = 0
    for artifact, record in acquire(
        args.sources, args.root, refresh=args.refresh, dry_run=args.dry_run
    ):
        if args.dry_run:
            print(f"{artifact.source_id}\t{artifact.filename}\t{artifact.url}")
        elif record is None:
            n_missing += 1
            print(f"absent\t{artifact.source_id}\t{artifact.url}")
        else:
            n_ok += 1
            print(f"ok\t{record.source_id}\t{record.bytes}\t{record.path}")
    if not args.dry_run:
        print(f"acquired or verified: {n_ok}; absent upstream: {n_missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
