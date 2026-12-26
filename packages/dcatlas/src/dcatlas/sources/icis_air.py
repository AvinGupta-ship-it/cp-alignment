"""EPA ECHO ICIS-Air facility, program and subpart records (DS-48).

ICIS-Air lists stationary sources tracked under the Clean Air Act with name, address, NAICS
and SIC codes, emissions class and operating status, and the regulatory subparts that apply,
including 40 CFR 60 Subpart IIII and 40 CFR 63 Subpart ZZZZ for engines. Minor sources are
sparsely represented, so ICIS-Air covers mainly major data center sites.
"""

from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

__all__ = ["SOURCE_ID", "URL", "candidates", "read_tables"]

URL = "https://echo.epa.gov/files/echodownloads/ICIS-AIR_downloads.zip"
SOURCE_ID = "DS-48"
DATA_CENTER_NAICS = re.compile(r"\b518210\b")
NAME_PATTERN = re.compile(
    r"data\s*-?\s*cent(?:er|re)|datacenter|colocation|hyperscale|cyrus\s*one", re.IGNORECASE
)
ENGINE_SUBPARTS = {"IIII": "nsps_iiii", "ZZZZ": "mact_zzzz"}


def read_tables(zip_bytes: bytes) -> tuple[pd.DataFrame, pd.DataFrame]:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        facilities = pd.read_csv(z.open("ICIS-AIR_FACILITIES.csv"), dtype=str)
        subparts = pd.read_csv(z.open("ICIS-AIR_PROGRAM_SUBPARTS.csv"), dtype=str)
    return facilities, subparts


def candidates(facilities: pd.DataFrame, subparts: pd.DataFrame, state: str = "TX") -> pd.DataFrame:
    """Facilities in ``state`` with data-center NAICS or names, flagged for engine subparts."""
    f = facilities[facilities["STATE"] == state].copy()
    by_naics = f["NAICS_CODES"].fillna("").str.contains(DATA_CENTER_NAICS)
    by_name = f["FACILITY_NAME"].fillna("").str.contains(NAME_PATTERN)
    out = f[by_naics | by_name].copy()
    out["match_naics"] = by_naics[by_naics | by_name].to_numpy()
    out["match_name"] = by_name[by_naics | by_name].to_numpy()
    sp = subparts[subparts["PGM_SYS_ID"].isin(out["PGM_SYS_ID"])]
    for code, column in ENGINE_SUBPARTS.items():
        ids = set(
            sp.loc[
                sp["AIR_PROGRAM_SUBPART_DESC"].str.contains(f"Subpart {code} ", na=False),
                "PGM_SYS_ID",
            ]
        )
        out[column] = out["PGM_SYS_ID"].isin(ids)
    return out.reset_index(drop=True)
