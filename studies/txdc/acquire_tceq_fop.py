"""Acquire TCEQ Title V statements of basis and draft permits for data centers (DS-32).

TCEQ keeps public-notice documents at predictable addresses by project number. The scan checks
each project number in a range for a statement of basis (HEAD request), parses the statements
that exist, keeps data centers (NAICS 518210 or data center wording), and for those retrieves the
draft permit to count emergency generator units. Requests are paced; only data center documents
are stored in the raw store.

Usage: python studies/txdc/acquire_tceq_fop.py START STOP
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd
import requests

from dcatlas.rawstore import RawStore
from dcatlas.sources import tceq_fop

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"
USER_AGENT = "dcatlas (public-records census; https://github.com/AvinGupta-ship-it/cp-alignment)"


def main() -> None:
    start, stop = int(sys.argv[1]), int(sys.argv[2])
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    scan, found = [], []
    for project in range(start, stop):
        u = tceq_fop.url(project, "sob")
        try:
            head = s.head(u, timeout=60, allow_redirects=True)
        except requests.RequestException:
            scan.append({"project": project, "status": -1})
            continue
        scan.append({"project": project, "status": head.status_code})
        time.sleep(0.25)
        if head.status_code != 200 or "pdf" not in head.headers.get("Content-Type", ""):
            continue
        resp = s.get(u, timeout=120)
        time.sleep(0.5)
        if resp.status_code != 200:
            continue
        sob_text = tceq_fop.pdf_text(resp.content)
        row = tceq_fop.parse_sob(sob_text)
        if not tceq_fop.is_data_center(row):
            continue
        store.save(
            resp.content,
            f"census/tceq_fop/{project}sob.pdf",
            url=u,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id=tceq_fop.SOURCE_ID,
        )
        sop_url = tceq_fop.url(project, "sop")
        sop = s.get(sop_url, timeout=120)
        time.sleep(0.5)
        units = None
        if sop.status_code == 200 and "pdf" in sop.headers.get("Content-Type", ""):
            store.save(
                sop.content,
                f"census/tceq_fop/{project}sop.pdf",
                url=sop_url,
                final_url=sop.url,
                http_status=sop.status_code,
                content_type=sop.headers.get("Content-Type", ""),
                source_id=tceq_fop.SOURCE_ID,
            )
            units = tceq_fop.generator_units(tceq_fop.pdf_text(sop.content))
        row.update(
            {
                "project": project,
                "sob_url": u,
                "generator_units_permit": units,
                "generator_units_narrative": tceq_fop.narrative_generator_count(sob_text),
            }
        )
        found.append(row)
        print(
            project,
            row.get("site_name"),
            row.get("county"),
            units,
            row["generator_units_narrative"],
            flush=True,
        )
    INTERIM.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(scan).to_parquet(INTERIM / f"tceq_fop_scan_{start}_{stop}.parquet", index=False)
    pd.DataFrame(found).to_parquet(
        INTERIM / f"tceq_fop_datacenters_{start}_{stop}.parquet", index=False
    )
    print(
        f"scanned {len(scan)}; statements found {sum(r['status'] == 200 for r in scan)}; "
        f"data centers {len(found)}"
    )


if __name__ == "__main__":
    main()
