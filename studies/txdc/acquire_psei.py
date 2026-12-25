"""Acquire the TCEQ point source emissions inventory site summaries (DS-33) and select data
center candidates.

Usage: python studies/txdc/acquire_psei.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore
from dcatlas.sources import tceq_psei

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"
USER_AGENT = "dcatlas (public-records census; https://github.com/AvinGupta-ship-it/cp-alignment)"


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    resp = requests.get(tceq_psei.URL, headers={"User-Agent": USER_AGENT}, timeout=120)
    resp.raise_for_status()
    store.save(
        resp.content,
        "census/tceq_psei/2010-2023-state-sum.xlsx",
        url=tceq_psei.URL,
        final_url=resp.url,
        http_status=resp.status_code,
        content_type=resp.headers.get("Content-Type", ""),
        source_id=tceq_psei.SOURCE_ID,
    )
    sites = tceq_psei.read_workbook(resp.content)
    cand = tceq_psei.candidates(sites)
    INTERIM.mkdir(parents=True, exist_ok=True)
    cand.to_parquet(INTERIM / "tceq_psei_candidates.parquet", index=False)
    print(
        f"site-years: {len(sites)}; candidate site-years: {len(cand)}; "
        f"candidate sites: {cand['rn'].nunique()}"
    )


if __name__ == "__main__":
    main()
