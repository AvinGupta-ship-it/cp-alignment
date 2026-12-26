"""Acquire PJM's published summer coincident peaks (5CP) and Manual 19 for E36 (DS-51).

PJM posts each summer's five coincident peaks (date, hour ending EPT, MW) with its weather
normalized zonal peaks. Manual 19 describes the allocation, and a 2016 task-force document
defines the 5CPs as the five highest daily unrestricted RTO peak loads from 1 June through
30 September. Each year's file is tried at the locations PJM has used.

Usage: python studies/txdc/acquire_pjm.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
BASES = (
    "https://www.pjm.com/-/media/DotCom/planning/res-adeq/load-forecast/summer-{y}-peaks-and-5cps.pdf",
    "https://www.pjm.com/-/media/planning/res-adeq/load-forecast/summer-{y}-peaks-and-5cps.ashx",
    "https://pjm.com/-/media/planning/res-adeq/load-forecast/summer-{y}-peaks-and-5cps.ashx",
)
DOCS = {
    "https://www.pjm.com/-/media/DotCom/documents/manuals/m19.ashx": "pjm/m19.pdf",
    "https://www.pjm.com/-/media/committees-groups/task-forces/scrstf/20160506/"
    "20160506-item-01b-faqs-for-5cps-and-peak-shaving.ashx": "pjm/faqs_5cps_2016.pdf",
}


def fetch(session: requests.Session, store: RawStore, url: str, rel: str) -> bool:
    try:
        resp = session.get(url, timeout=120)
    except requests.RequestException:
        return False
    if resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
        return False
    rec = store.save(
        resp.content,
        rel,
        url=url,
        final_url=resp.url,
        http_status=resp.status_code,
        content_type=resp.headers.get("Content-Type", ""),
        source_id="DS-51",
    )
    print(rec.path, rec.bytes)
    return True


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = "Mozilla/5.0"
    for url, rel in DOCS.items():
        if not (RAW / rel).exists():
            fetch(session, store, url, rel)
    for y in range(2016, 2027):
        rel = f"pjm/summer_{y}_peaks_and_5cps.pdf"
        if (RAW / rel).exists():
            continue
        if not any(fetch(session, store, b.format(y=y), rel) for b in BASES):
            print("not found", y)


if __name__ == "__main__":
    main()
