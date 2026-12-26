"""Download archived ERCOT Public API reports (DS-13).

Runs as a standalone script (standard library plus ``requests``) so that it can execute
where the API credentials are held, such as a scheduled or manually triggered CI job. It
reads ``ERCOT_API_USERNAME``, ``ERCOT_API_PASSWORD`` and ``ERCOT_API_KEY`` from the
environment and never writes or prints them.

The archive of a report is listed by posting time; for each local operating day the script
keeps the latest posting at or before each requested local cut time (for example 08:45 and
14:45), downloads those documents in bulk and writes them with a JSON-lines manifest
recording document id, posting time, cut time and SHA-256 of every file.

The Public API serves archives from 11 December 2023 onward.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import sys
import time
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

__all__ = ["Client", "list_archive", "main", "select_postings"]

TOKEN_URL = "https://ercotb2c.b2clogin.com/ercotb2c.onmicrosoft.com/B2C_1_PUBAPI-ROPC-FLOW/oauth2/v2.0/token"
CLIENT_ID = "fec253ea-0d06-4272-a5e6-b478baeecd70"
BASE = "https://api.ercot.com/api/public-reports"
TZ = ZoneInfo("America/Chicago")
MIN_INTERVAL_S = 2.1  # stays under 30 requests per minute
TOKEN_LIFETIME_S = 50 * 60  # tokens last one hour and cannot be refreshed
BATCH = 1000  # documents per bulk download


class Client:
    def __init__(self) -> None:
        try:
            self.username = os.environ["ERCOT_API_USERNAME"]
            self.password = os.environ["ERCOT_API_PASSWORD"]
            self.key = os.environ["ERCOT_API_KEY"]
        except KeyError as exc:
            raise SystemExit(f"missing environment variable {exc.args[0]}") from None
        self.session = requests.Session()
        self.token = ""
        self.token_time = 0.0
        self.last_call = 0.0

    def _token(self) -> str:
        if self.token and time.monotonic() - self.token_time < TOKEN_LIFETIME_S:
            return self.token
        data = {
            "grant_type": "password",
            "username": self.username,
            "password": self.password,
            "response_type": "id_token",
            "scope": f"openid {CLIENT_ID} offline_access",
            "client_id": CLIENT_ID,
        }
        r = self.session.post(TOKEN_URL, data=data, timeout=60)
        if r.status_code != 200:
            raise SystemExit(f"token request failed with HTTP {r.status_code}")
        self.token = str(r.json()["id_token"])
        self.token_time = time.monotonic()
        return self.token

    def call(self, method: str, url: str, **kwargs: Any) -> requests.Response:
        delay = 5.0
        for _ in range(8):
            wait = MIN_INTERVAL_S - (time.monotonic() - self.last_call)
            if wait > 0:
                time.sleep(wait)
            headers = {
                "Ocp-Apim-Subscription-Key": self.key,
                "Authorization": f"Bearer {self._token()}",
            }
            r = self.session.request(method, url, headers=headers, timeout=300, **kwargs)
            self.last_call = time.monotonic()
            if r.status_code == 401:
                self.token = ""
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(delay)
                delay = min(delay * 2, 120.0)
                continue
            r.raise_for_status()
            return r
        raise SystemExit(f"giving up on {url} after repeated failures")


def list_archive(client: Client, emil: str, start: str, end: str) -> list[dict[str, Any]]:
    out, page, pages = [], 1, 1
    while page <= pages:
        r = client.call(
            "GET",
            f"{BASE}/archive/{emil}",
            params={"postDatetimeFrom": start, "postDatetimeTo": end, "size": BATCH, "page": page},
        )
        body = r.json()
        pages = int(body["_meta"]["totalPages"])
        out.extend(body.get("archives", []))
        page += 1
    return out


def select_postings(archives: list[dict[str, Any]], cuts: list[str]) -> list[dict[str, Any]]:
    """Latest posting at or before each local cut time of each local day."""
    posts = []
    for a in archives:
        t = datetime.fromisoformat(a["postDatetime"])
        t = t.replace(tzinfo=TZ) if t.tzinfo is None else t.astimezone(TZ)
        posts.append((t, a))
    posts.sort(key=lambda p: p[0])
    if not posts:
        return []
    chosen: dict[str, dict[str, Any]] = {}
    day = posts[0][0].date()
    last = posts[-1][0].date()
    while day <= last:
        for cut in cuts:
            hh, mm = (int(x) for x in cut.split(":"))
            cut_t = datetime(day.year, day.month, day.day, hh, mm, tzinfo=TZ)
            prior = [(t, a) for t, a in posts if cut_t - timedelta(hours=6) < t <= cut_t]
            if prior:
                t, a = prior[-1]
                doc = str(a["docId"])
                rec = chosen.setdefault(
                    doc,
                    {
                        "docId": doc,
                        "postDatetime": t.isoformat(),
                        "friendlyName": a.get("friendlyName", ""),
                        "cuts": [],
                    },
                )
                rec["cuts"].append(f"{day.isoformat()}T{cut}")
        day += timedelta(days=1)
    return list(chosen.values())


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--emil-id", default="np3-565-cd")
    ap.add_argument("--start", default="2023-12-11")
    ap.add_argument("--end", default="")
    ap.add_argument("--cuts", default="08:45,14:45", help="local cut times, comma separated")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    end = args.end or datetime.now(TZ).date().isoformat()
    client = Client()
    archives = list_archive(client, args.emil_id, f"{args.start}T00:00:00", f"{end}T23:59:59")
    selected = select_postings(archives, args.cuts.split(","))
    print(f"{len(archives)} postings listed; {len(selected)} selected", file=sys.stderr)
    args.out.mkdir(parents=True, exist_ok=True)
    manifest = (args.out / "manifest.jsonl").open("w", encoding="utf-8")
    by_id = {s["docId"]: s for s in selected}
    ids = list(by_id)
    for i in range(0, len(ids), BATCH):
        batch = ids[i : i + BATCH]
        r = client.call("POST", f"{BASE}/archive/{args.emil_id}/download", json={"docIds": batch})
        with zipfile.ZipFile(io.BytesIO(r.content)) as outer:
            for name in outer.namelist():
                data = outer.read(name)
                path = args.out / name
                path.write_bytes(data)
                doc = name.split(".")[0]
                rec = {
                    **by_id.get(doc, {"docId": doc}),
                    "file": name,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
                manifest.write(json.dumps(rec, sort_keys=True) + "\n")
        print(f"downloaded {min(i + BATCH, len(ids))}/{len(ids)}", file=sys.stderr)
    manifest.close()
    (args.out / "listing.json").write_text(json.dumps(archives, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
