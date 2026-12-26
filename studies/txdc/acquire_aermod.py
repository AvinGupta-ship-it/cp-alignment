"""Acquire the EPA regulatory dispersion modeling system sources and test cases (DS-50).

AERMOD (with its test cases), AERMET and BPIPPRM are distributed as Fortran source by EPA's
Support Center for Regulatory Atmospheric Modeling. They are compiled locally with gfortran by
`studies/txdc/build_aermod.sh`.

Usage: python studies/txdc/acquire_aermod.py
"""

from __future__ import annotations

from pathlib import Path

import requests

from dcatlas.rawstore import RawStore

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
SCRAM = "https://gaftp.epa.gov/Air/aqmg/SCRAM/models/"
FILES = {
    "preferred/aermod/aermod_source.zip": "aermod/aermod_source.zip",
    "preferred/aermod/aermod_test_cases.zip": "aermod/aermod_test_cases.zip",
    "preferred/aermod/aermod_userguide.pdf": "aermod/aermod_userguide.pdf",
    "preferred/aermod/AERMOD_26135_transmittal_memo.pdf": (
        "aermod/AERMOD_26135_transmittal_memo.pdf"
    ),
    "met/aermet/aermet_source.zip": "aermet/aermet_source.zip",
    "met/aermet/aermet_userguide.pdf": "aermet/aermet_userguide.pdf",
    "met/aermet/aermet_test_cases.zip": "aermet/aermet_test_cases.zip",
    "related/bpip/bpipprime.zip": "bpipprm/bpipprime.zip",
    "related/bpip/bpipprimereadme.txt": "bpipprm/bpipprimereadme.txt",
}


def main() -> None:
    store = RawStore(RAW, RAW / "MANIFEST.jsonl", repo_root=ROOT)
    session = requests.Session()
    session.headers["User-Agent"] = "curl/8.5"
    for src, rel in FILES.items():
        if (RAW / "models" / rel).exists():
            continue
        url = SCRAM + src
        resp = session.get(url, timeout=600)
        resp.raise_for_status()
        rec = store.save(
            resp.content,
            f"models/{rel}",
            url=url,
            final_url=resp.url,
            http_status=resp.status_code,
            content_type=resp.headers.get("Content-Type", ""),
            source_id="DS-50",
        )
        print(rec.path, rec.bytes)


if __name__ == "__main__":
    main()
