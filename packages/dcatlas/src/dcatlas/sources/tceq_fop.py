"""TCEQ federal operating permit (Title V) public-notice documents (DS-32).

For each Title V project TCEQ posts, under ``/assets/public/permitting/air/publicnotice/``, a
statement of basis (``<project>sob.pdf``), a draft permit (``<project>sop.pdf``) and an
announcement (``<project>pa.pdf``). Statements of basis give the site name, physical location,
nearest city, county, permit number, NAICS code and a process description; draft permits list
each emission unit with its authorization, from which emergency generator units are counted.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

__all__ = [
    "SOURCE_ID",
    "generator_units",
    "is_data_center",
    "narrative_generator_count",
    "parse_sob",
    "pdf_text",
    "rating_floor_kw",
    "url",
    "words_to_int",
]

BASE = "https://www.tceq.texas.gov/assets/public/permitting/air/publicnotice"
SOURCE_ID = "DS-32"
FIELDS = {
    "site_name": r"Site Name:\s*(.+)",
    "area_name": r"Area Name:\s*(.+)",
    "physical_location": r"Physical Location:\s*(.+)",
    "nearest_city": r"Nearest City:\s*(.+)",
    "county": r"County:\s*(.+)",
    "permit_number": r"Permit Number:\s*(O\d+)",
    "project_type": r"Project Type:\s*(.+)",
    "naics_code": r"NAICS\)?\s*Code:\s*(\d+)",
    "naics_name": r"NAICS Name:\s*(.+)",
    "prepared_on": r"Prepared on:\s*(.+)",
}
DATA_CENTER = re.compile(
    r"\b518210\b|data\s*cent(?:er|re)|datacenter|data processing, hosting", re.IGNORECASE
)
GENERATOR_UNIT = re.compile(r"^\s*([A-Z0-9][A-Z0-9_.\-]{1,20})\s+.*?\bGENERATOR\b", re.IGNORECASE)
EXCLUDED_UNIT = re.compile(r"\b(?:FIRE|PUMP|NITROGEN)\b", re.IGNORECASE)


def url(project: int, kind: str) -> str:
    if kind not in {"sob", "sop", "pa"}:
        raise ValueError(f"unknown document kind {kind!r}")
    return f"{BASE}/{project}{kind}.pdf"


def pdf_text(content: bytes) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        pdf = Path(tmp) / "doc.pdf"
        pdf.write_bytes(content)
        out = subprocess.run(
            ["pdftotext", "-layout", str(pdf), "-"], capture_output=True, check=True, timeout=120
        )
    return out.stdout.decode("utf-8", errors="replace")


def parse_sob(text: str) -> dict[str, str | None]:
    head = text[:6000]
    row: dict[str, str | None] = {}
    for key, pat in FIELDS.items():
        m = re.search(pat, head)
        row[key] = re.sub(r"\s{2,}.*$", "", m.group(1)).strip() if m else None
    m = re.search(r"Permit Area Process Description\s*(.{0,1500})", text, re.S)
    row["process_description"] = re.sub(r"\s+", " ", m.group(1)).strip() if m else None
    return row


def is_data_center(row: dict[str, str | None]) -> bool:
    text = " ".join(v for v in row.values() if v)
    return bool(DATA_CENTER.search(text))


def generator_units(sop_text: str) -> int:
    """Distinct unit IDs whose description names a generator (fire pumps and nitrogen excluded)."""
    ids = set()
    for line in sop_text.splitlines():
        m = GENERATOR_UNIT.match(line)
        if m and any(ch.isdigit() for ch in m.group(1)) and not EXCLUDED_UNIT.search(line):
            ids.add(m.group(1).upper())
    return len(ids)


_UNITS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
}
_TENS = {
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
}
NARRATIVE = re.compile(
    r"([0-9]+|[a-z][a-z\- ]*?)\s+(?:\(\d+\)\s+)?(?:diesel[- ]fired\s+|diesel\s+)?"
    r"(?:engine[- ]driven\s+)?(?:stationary\s+)?emergency\s+(?:backup\s+)?generators?\b",
    re.IGNORECASE,
)


def words_to_int(text: str) -> int | None:
    """Integer value of an English number phrase up to the hundreds, or None."""
    tokens = re.split(r"[\s\-]+", text.lower().strip())
    total, current, seen = 0, 0, False
    for tok in tokens:
        if tok in {"and", ""}:
            continue
        if tok in _UNITS:
            current += _UNITS[tok]
        elif tok in _TENS:
            current += _TENS[tok]
        elif tok == "hundred":
            current = max(current, 1) * 100
        else:
            current, total, seen = 0, 0, False
            continue
        seen = True
    return total + current if seen else None


def narrative_generator_count(text: str) -> int | None:
    """Largest generator count stated in words or digits before 'emergency generators'."""
    best = None
    for m in NARRATIVE.finditer(text):
        token = m.group(1).strip()
        value = int(token) if token.isdigit() else words_to_int(token)
        if value is not None and value > 1 and (best is None or value > best):
            best = value
    return best


_RATING = re.compile(r"Power rating is greater than\s+([\d,]+)\s*KW", re.IGNORECASE)


def rating_floor_kw(text: str) -> float | None:
    """Largest engine power-rating floor stated in an applicability attribute, in kW.

    Statements of basis and permits describe compression-ignition engine groups with attributes
    such as "Kilowatts = Power rating is greater than 2237 KW" (the 40 CFR 60 Subpart IIII
    breakpoint). The floor bounds each unit's rating from below.
    """
    floors = [float(m.group(1).replace(",", "")) for m in _RATING.finditer(text)]
    return max(floors) if floors else None
