"""Address normalization and spatial clustering of records into facilities.

Records from different sources are joined into one facility when their normalized street
addresses are equal or their geocoded points lie within ``radius_m`` of each other. The
clustering is transitive (union-find), so a campus whose buildings carry different street
numbers forms one facility when its buildings are within the radius of a neighbor.
"""

from __future__ import annotations

import math
import re

import numpy as np
import pandas as pd

__all__ = ["cluster", "haversine_m", "normalize_street"]

SUFFIXES = {
    "ROAD": "RD",
    "DRIVE": "DR",
    "BOULEVARD": "BLVD",
    "HIGHWAY": "HWY",
    "PARKWAY": "PKWY",
    "STREET": "ST",
    "AVENUE": "AVE",
    "LANE": "LN",
    "FREEWAY": "FWY",
    "EXPRESSWAY": "EXPY",
    "CIRCLE": "CIR",
    "COURT": "CT",
    "PLACE": "PL",
    "TRAIL": "TRL",
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
    "COUNTY": "CO",
    "FARM": "FM",
    "SUITE": "STE",
}
UNIT = re.compile(r"\b(STE|SUITE|BLDG|BUILDING|UNIT|FL|FLOOR|RM|ROOM|#)\s*[\w-]+$")


def normalize_street(street: str | None) -> str:
    """Upper-case, abbreviated, punctuation-free street with any trailing unit removed."""
    if not street:
        return ""
    s = re.sub(r"[.,]", " ", street.upper())
    s = " ".join(SUFFIXES.get(tok, tok) for tok in s.split())
    s = re.sub(r"\bFM\s+RD\b", "FM", s)
    prev = None
    while prev != s:
        prev, s = s, UNIT.sub("", s).strip()
    return s


def haversine_m(lat1: np.ndarray, lon1: np.ndarray, lat2: float, lon2: float) -> np.ndarray:
    r = 6_371_000.0
    p1, p2 = np.radians(lat1), math.radians(lat2)
    dphi = p2 - p1
    dlmb = math.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * math.cos(p2) * np.sin(dlmb / 2) ** 2
    out: np.ndarray = 2 * r * np.arcsin(np.sqrt(a))
    return out


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, i: int, j: int) -> None:
        ri, rj = self.find(i), self.find(j)
        if ri != rj:
            self.parent[max(ri, rj)] = min(ri, rj)


def cluster(records: pd.DataFrame, radius_m: float = 300.0) -> pd.Series:
    """Facility label for each record (columns ``street_norm``, ``lat``, ``lon``).

    Labels are the smallest record position in each cluster, so they are deterministic for a
    given record order.
    """
    n = len(records)
    uf = _UnionFind(n)
    streets = records["street_norm"].fillna("").to_numpy()
    first: dict[str, int] = {}
    for i, st in enumerate(streets):
        if st:
            if st in first:
                uf.union(first[st], i)
            else:
                first[st] = i
    lat = records["lat"].to_numpy(dtype=float)
    lon = records["lon"].to_numpy(dtype=float)
    ok = ~(np.isnan(lat) | np.isnan(lon))
    idx = np.flatnonzero(ok)
    for k in range(idx.size - 1):
        i = int(idx[k])
        rest = idx[k + 1 :]
        d = haversine_m(lat[rest], lon[rest], float(lat[i]), float(lon[i]))
        for j in rest[d <= radius_m]:
            uf.union(i, int(j))
    return pd.Series([uf.find(i) for i in range(n)], index=records.index, name="facility")
