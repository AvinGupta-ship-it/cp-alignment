"""Acquire EPA ICIS-Air records (DS-48) and select Texas data center candidates.

Usage: python studies/txdc/acquire_icis_air.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore
from dcatlas.sources import icis_air

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"
USER_AGENT = "dcatlas (public-records census; https://github.com/AvinGupta-ship-it/cp-alignment)"


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    resp = requests.get(icis_air.URL, headers={"User-Agent": USER_AGENT}, timeout=600)
    resp.raise_for_status()
    store.save(
        resp.content,
        "census/icis_air/ICIS-AIR_downloads.zip",
        url=icis_air.URL,
        final_url=resp.url,
        http_status=resp.status_code,
        content_type=resp.headers.get("Content-Type", ""),
        source_id=icis_air.SOURCE_ID,
    )
    cand = icis_air.candidates(*icis_air.read_tables(resp.content))
    INTERIM.mkdir(parents=True, exist_ok=True)
    cand.to_parquet(INTERIM / "icis_air_candidates.parquet", index=False)
    print(
        f"Texas candidates: {len(cand)}; with Subpart IIII: {int(cand['nsps_iiii'].sum())}; "
        f"with Subpart ZZZZ: {int(cand['mact_zzzz'].sum())}"
    )


if __name__ == "__main__":
    main()
