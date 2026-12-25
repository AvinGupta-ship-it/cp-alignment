"""Acquire the regional damage models, emission factors and price index used by Component M.

Sources (data contract IDs in docs/specs/DATA_CONTRACTS.md):

- DS-38: EASIUR county marginal social costs (Heo et al. 2016), as redistributed in the EPA
  ScienceHub dataset doi:10.23719/1503444 (Ou et al.).
- DS-39: InMAP source-receptor matrix marginal values (Goodkind et al. 2019),
  Zenodo record 3590127, CC BY 4.0.
- DS-49: EPA sector-based PM2.5 and ozone benefit-per-ton estimates (2024 release, 2025 values)
  with the technical support document.
- DS-40: EPA AP-42 section 3.4, large stationary diesel engines.
- DS-17: CPI-U, all items, U.S. city average, not seasonally adjusted (BLS series CUUR0000SA0),
  retrieved as FRED series CPIAUCNS.

Usage: python studies/txdc/acquire_damages.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
USER_AGENT = "curl/8.5"

BPT = "https://gaftp.epa.gov/benmap/bpts/archives/2024%20bpts/"
FILES: list[tuple[str, str, str]] = [
    (
        "DS-38",
        "https://pasteur.epa.gov/uploads/10.23719/1503444/README.txt",
        "damages/easiur_doi_10.23719_1503444/README.txt",
    ),
    (
        "DS-38",
        "https://pasteur.epa.gov/uploads/10.23719/1503444/EASIUR-input.zip",
        "damages/easiur_doi_10.23719_1503444/EASIUR-input.zip",
    ),
    (
        "DS-39",
        "https://zenodo.org/records/3590127/files/marginal_values_updated_110819.zip",
        "damages/inmap_isrm_zenodo_3590127/marginal_values_updated_110819.zip",
    ),
    (
        "DS-49",
        BPT + "2025_BPT_PM_results_newHIF.xlsx",
        "damages/epa_bpt_2024/2025_BPT_PM_results_newHIF.xlsx",
    ),
    (
        "DS-49",
        BPT + "2025_BPT_O3_results_newHIF.xlsx",
        "damages/epa_bpt_2024/2025_BPT_O3_results_newHIF.xlsx",
    ),
    ("DS-49", BPT + "README.txt", "damages/epa_bpt_2024/README.txt"),
    (
        "DS-49",
        "https://www.epa.gov/system/files/documents/2024-06/source-apportionment-tsd-2024.pdf",
        "damages/epa_bpt_2024/source-apportionment-tsd-2024.pdf",
    ),
    (
        "DS-40",
        "https://www.epa.gov/sites/default/files/2020-10/documents/c03s04.pdf",
        "regulatory/ap42/c03s04.pdf",
    ),
    (
        "DS-17",
        "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS",
        "macro/fred_cpiaucns.csv",
    ),
]


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    for source_id, url, rel in FILES:
        resp = session.get(url, timeout=900)
        resp.raise_for_status()
        rec = store.save(
            resp.content,
            rel,
            url=url,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id=source_id,
        )
        print(f"{source_id} {rec.path} {rec.bytes} bytes")


if __name__ == "__main__":
    main()
