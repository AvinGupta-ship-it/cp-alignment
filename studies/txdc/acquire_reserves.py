"""Acquire ERCOT physical responsive capability by SCED interval (DS-08, report NP6-792-ER).

The report "Historical Real-Time Price Adders by SCED Interval" (formerly "Historical Real Time
ORDC and Reliability Deployment Price Adders and Reserves", report type 13231) is listed through
the public document-list service and retrieved by document ID. Annual workbooks from 2015 carry
the system-wide PRC and the ORDC reserve quantities for every SCED run.

Usage: python studies/txdc/acquire_reserves.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
LIST = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13231"
GET = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId={}"
USER_AGENT = "cpflex (public-records research; https://github.com/AvinGupta-ship-it/cp-alignment)"


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    listing = session.get(LIST, timeout=120)
    listing.raise_for_status()
    docs = listing.json()["ListDocsByRptTypeRes"]["DocumentList"]
    for item in docs:
        doc = item["Document"]
        name, doc_id = doc["FriendlyName"], doc["DocID"]
        if not (
            name.startswith("RTM_ORDC_REL_DPLY_PRC_ADDR_RSRV_")
            or name.startswith("HIST_RT_SCED_PRC_ADDR_")
        ):
            continue
        url = GET.format(doc_id)
        resp = session.get(url, timeout=600)
        resp.raise_for_status()
        rec = store.save(
            resp.content,
            f"ercot/rt_reserves_np6_792/{name}_{doc_id}.zip",
            url=url,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id="DS-08",
        )
        print(rec.path, rec.bytes)


if __name__ == "__main__":
    main()
