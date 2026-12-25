"""ICIS-Air candidate selection (synthetic rows)."""

from __future__ import annotations

import pandas as pd

from dcatlas.sources import icis_air


def test_candidates_and_engine_flags() -> None:
    fac = pd.DataFrame(
        {
            "PGM_SYS_ID": ["A", "B", "C", "D"],
            "FACILITY_NAME": [
                "EXAMPLE CAMPUS",
                "EXAMPLE DATA CENTER",
                "PLANT",
                "OTHER DATA CENTER",
            ],
            "STATE": ["TX", "TX", "TX", "OK"],
            "NAICS_CODES": ["518210", "", "325110", "518210"],
        }
    )
    sub = pd.DataFrame(
        {
            "PGM_SYS_ID": ["A", "A", "B", "C"],
            "AIR_PROGRAM_SUBPART_DESC": [
                "NSPS Part 60 - Subpart IIII - STATIONARY COMPRESSION IGNITION ENGINES",
                "MACT Part 63 - Subpart ZZZZ - STATIONARY RICE",
                "NSPS Part 60 - Subpart Dc - SMALL STEAM GENERATING UNITS",
                "MACT Part 63 - Subpart ZZZZ - STATIONARY RICE",
            ],
        }
    )
    out = icis_air.candidates(fac, sub)
    assert list(out["PGM_SYS_ID"]) == ["A", "B"]
    assert list(out["nsps_iiii"]) == [True, False]
    assert list(out["mact_zzzz"]) == [True, False]
    assert list(out["match_naics"]) == [True, False] and list(out["match_name"]) == [False, True]
