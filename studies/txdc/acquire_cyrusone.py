"""Acquire CyrusOne's public Texas facility pages: the census known population (DS-44).

Usage: python studies/txdc/acquire_cyrusone.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import requests

from dcatlas.rawstore import RawStore
from dcatlas.sources import cyrusone

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "census"
USER_AGENT = "dcatlas (public-records census; https://github.com/AvinGupta-ship-it/cp-alignment)"


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    resp = s.get(cyrusone.SITEMAP, timeout=60)
    resp.raise_for_status()
    store.save(
        resp.content,
        "census/cyrusone/sitemap.xml",
        url=cyrusone.SITEMAP,
        final_url=resp.url,
        http_status=resp.status_code,
        content_type=resp.headers.get("Content-Type", ""),
        source_id=cyrusone.SOURCE_ID,
    )
    urls = [u for u in cyrusone.facility_urls(resp.text) if cyrusone.is_texas(u)]
    rows = list(cyrusone.fetch_facilities(s, urls, store=store))
    df = pd.DataFrame(rows)
    df["specifications"] = df["specifications"].apply(lambda v: " | ".join(v))
    INTERIM.mkdir(parents=True, exist_ok=True)
    df.to_parquet(INTERIM / "cyrusone_texas_facilities.parquet", index=False)
    cols = [
        "slug",
        "technical_space_sqft",
        "it_capacity_mw",
        "generator_count",
        "generator_runtime_h",
        "ups_count",
        "ups_battery_min",
        "power_config_mw",
    ]
    print(df[cols].to_string(index=False))


if __name__ == "__main__":
    main()
