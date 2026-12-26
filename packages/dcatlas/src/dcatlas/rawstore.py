"""Immutable raw-file store with a JSON-lines manifest.

Every retrieved response is written once under ``root`` and recorded with its URL, request body
(for POST queries), HTTP status, content type, size, SHA-256 and retrieval time. The manifest
format matches the repository's ``data/raw/MANIFEST.jsonl``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

__all__ = ["ManifestRecord", "RawStore"]


@dataclass(frozen=True)
class ManifestRecord:
    url: str
    final_url: str
    http_status: int
    content_type: str
    bytes: int
    sha256: str
    path: str
    retrieved_utc: str
    source_id: str
    request_body: str | None = None


class RawStore:
    """Write raw responses under ``root`` and append their records to ``manifest``."""

    def __init__(self, root: Path, manifest: Path, repo_root: Path | None = None) -> None:
        self.root = root
        self.manifest = manifest
        self.repo_root = repo_root

    def save(
        self,
        content: bytes,
        relative_path: str,
        *,
        url: str,
        final_url: str,
        http_status: int,
        content_type: str,
        source_id: str,
        request_body: str | None = None,
    ) -> ManifestRecord:
        target = self.root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        shown = target
        if self.repo_root is not None:
            shown = target.resolve().relative_to(self.repo_root.resolve())
        record = ManifestRecord(
            url=url,
            final_url=final_url,
            http_status=http_status,
            content_type=content_type,
            bytes=len(content),
            sha256=hashlib.sha256(content).hexdigest(),
            path=shown.as_posix(),
            retrieved_utc=datetime.now(UTC).replace(microsecond=0).isoformat(),
            source_id=source_id,
            request_body=request_body,
        )
        self.manifest.parent.mkdir(parents=True, exist_ok=True)
        with self.manifest.open("a", encoding="utf-8") as handle:
            fields = {k: v for k, v in asdict(record).items() if v is not None}
            handle.write(json.dumps(fields, sort_keys=True) + "\n")
        return record
