"""Acquire ERCOT emergency-event records used by the event catalog (DS-36).

Usage: python studies/txdc/acquire_events.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
USER_AGENT = "curl/8.5"

FILES = [
    "https://www.ercot.com/files/docs/2021/03/18/Available_Generation_and_Estimated_Load_without_Load_Shed_Data.xlsx",
    "https://www.ercot.com/files/docs/2023/06/20/2026-Energy-Emergency-Alert-Overview.pdf",
    "https://www.ercot.com/files/docs/2023/06/20/2024-Energy-Emergency-Alert-Overview.pdf",
    "https://www.ercot.com/files/docs/2019/09/17/EEA_OnePager_FINAL_June2019.pdf",
    "https://www.ercot.com/files/docs/2021/08/04/Use-of-Energy-Conservation-2024.pdf",
    "https://www.ercot.com/files/docs/2019/09/20/ERCOT_Monthly_Operational_Overview_201908.pdf",
    "https://www.energy.gov/sites/default/files/2023-09/ERCOT%20202(c)%20Order.pdf",
    "https://www.ercot.com/files/docs/2026/01/28/ERCOT-Post-Event-Report-Winter-Storm-Fern.pdf",
]


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    for url in FILES:
        resp = session.get(url, timeout=300)
        resp.raise_for_status()
        name = url.rsplit("/", 1)[-1].replace("%20", "_").replace("(", "").replace(")", "")
        rec = store.save(
            resp.content,
            f"ercot/events/{name}",
            url=url,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id="DS-36",
        )
        print(rec.path, rec.bytes)


if __name__ == "__main__":
    main()
