"""Texas Architectural Barriers online system (TABS) project registrations (DS-30).

TDLR publishes registered construction projects through a public search
(https://www.tdlr.texas.gov/TABS/Search). The search page posts DataTables requests to
``/TABS/Search/SearchProjects`` and returns JSON rows with coded city, county, status and type of
work; each project has a public detail page at ``/TABS/Search/Project/<number>``.

Only entity-level fields are retained. Detail pages also name individuals (filing contacts,
owner contacts, tenants, registered accessibility specialists) and give telephone numbers; those
fields are never parsed into output rows.
"""

from __future__ import annotations

import html
import json
import re
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Any

import requests

from dcatlas.rawstore import RawStore

__all__ = [
    "Lookups",
    "RETAINED_LABELS",
    "SEARCH_PAGE",
    "decode_rows",
    "fetch_lookups",
    "fetch_projects",
    "mentions_data_center",
    "parse_lookups",
    "parse_project",
    "project_url",
    "search",
    "session",
]

BASE = "https://www.tdlr.texas.gov"
SEARCH_PAGE = f"{BASE}/TABS/Search"
SEARCH_API = f"{BASE}/TABS/Search/SearchProjects"
PROJECT_PAGE = f"{BASE}/TABS/Search/Project"
SOURCE_ID = "DS-30"
USER_AGENT = "dcatlas (public-records census; https://github.com/AvinGupta-ship-it/cp-alignment)"

RETAINED_LABELS: dict[str, str] = {
    "Project Name:": "project_name",
    "Project Number:": "project_number",
    "Facility Name:": "facility_name",
    "Location Address:": "location_address",
    "Location County:": "county",
    "Start Date:": "start_date",
    "Completion Date:": "completion_date",
    "Estimated Cost:": "estimated_cost",
    "Type of Work:": "type_of_work",
    "Type of Funds:": "type_of_funds",
    "Scope of Work:": "scope_of_work",
    "Square Footage:": "square_footage",
    "Current Status:": "status",
    "Owner Name:": "owner_name",
    "Owner Address:": "owner_address",
    "Design Firm Name:": "design_firm_name",
}
"""Labels kept from detail pages. Contact names, tenant names, RAS names and every telephone
number are excluded by construction."""

SECTION_HEADINGS = {"PROJECT", "PERSON FILING FORM", "RAS", "OWNER", "TENANT", "DESIGN FIRM"}

DATA_CENTER_PATTERN = re.compile(
    r"data\s*-?\s*cent(?:er|re)s?|datacenter|data\s+halls?|colocation|co-location|hyperscale"
    r"|\bserver\s+(?:hall|room|farm)s?\b|\bcritical\s+(?:power|facility)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Lookups:
    """Code tables from the public search page and its script."""

    city: dict[int, str]
    county: dict[int, str]
    status: dict[int, str]
    type_of_work: dict[int, str]


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = USER_AGENT
    return s


def parse_lookups(search_page_html: str, search_script: str) -> Lookups:
    """Parse select-option code tables from the search page and code labels from its script."""

    def options(name: str) -> dict[int, str]:
        m = re.search(rf'<select[^>]*name="{name}"[^>]*>(.*?)</select>', search_page_html, re.S)
        if m is None:
            raise ValueError(f"select {name!r} not found on search page")
        pairs = re.findall(r'<option[^>]*value="(\d+)"[^>]*>(.*?)</option>', m.group(1), re.S)
        return {int(v): html.unescape(t).strip() for v, t in pairs}

    cases = {int(k): v for k, v in re.findall(r'case (\d+):return"([^"]+)"', search_script)}
    status = {k: v for k, v in cases.items() if 3000 <= k < 4000}
    work = {k: v for k, v in cases.items() if 9000 <= k < 10000}
    return Lookups(
        city=options("filter-location-city"),
        county=options("filter-location-county"),
        status=status,
        type_of_work=work,
    )


def fetch_lookups(s: requests.Session, store: RawStore | None = None) -> Lookups:
    page = s.get(SEARCH_PAGE, timeout=60)
    page.raise_for_status()
    m = re.search(r'src="(/TABS/bundles/projectSearchJs[^"]*)"', page.text)
    if m is None:
        raise ValueError("project search script not referenced by the search page")
    script = s.get(BASE + html.unescape(m.group(1)), timeout=60)
    script.raise_for_status()
    if store is not None:
        for resp, name in ((page, "search_page.html"), (script, "project_search.js")):
            store.save(
                resp.content,
                f"census/tabs/{name}",
                url=resp.request.url or "",
                final_url=resp.url,
                http_status=resp.status_code,
                content_type=resp.headers.get("Content-Type", ""),
                source_id=SOURCE_ID,
            )
    return parse_lookups(page.text, script.text)


def _form(filters: dict[str, str], start: int, length: int, draw: int) -> dict[str, str]:
    form = {
        "draw": str(draw),
        "start": str(start),
        "length": str(length),
        "order[0][column]": "3",
        "order[0][dir]": "desc",
        "columns[3][data]": "ProjectCreatedOn",
    }
    form.update(filters)
    return form


def search(
    s: requests.Session,
    filters: dict[str, str],
    *,
    store: RawStore | None = None,
    label: str = "query",
    page_length: int = 100,
    pause_s: float = 1.0,
) -> list[dict[str, Any]]:
    """All rows matching ``filters`` (field names as in the search script, e.g. ``OwnerName``)."""
    rows: list[dict[str, Any]] = []
    start, draw = 0, 1
    while True:
        form = _form(filters, start, page_length, draw)
        resp = s.post(
            SEARCH_API, data=form, headers={"X-Requested-With": "XMLHttpRequest"}, timeout=60
        )
        resp.raise_for_status()
        if store is not None:
            store.save(
                resp.content,
                f"census/tabs/search/{label}_{start:06d}.json",
                url=SEARCH_API,
                final_url=resp.url,
                http_status=resp.status_code,
                content_type=resp.headers.get("Content-Type", ""),
                source_id=SOURCE_ID,
                request_body=json.dumps(form, sort_keys=True),
            )
        payload = resp.json()
        batch = payload.get("data", [])
        rows.extend(batch)
        start += len(batch)
        draw += 1
        if not batch or start >= int(payload.get("recordsFiltered", 0)):
            return rows
        time.sleep(pause_s)


def _lines(detail_html: str) -> list[str]:
    body = re.sub(r"<(script|style)\b.*?</\1>", "", detail_html, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", body))
    return [line.strip() for line in text.split("\n") if line.strip()]


def parse_project(detail_html: str) -> dict[str, str]:
    """Retained fields of a project detail page; values joined across wrapped lines.

    Only the first occurrence of each retained label is kept, and values stop at the next label
    of any kind (a line ending in ':' or '?') or at a section heading.
    """
    lines = _lines(detail_html)
    out: dict[str, str] = {}
    i = 0
    while i < len(lines):
        label = lines[i]
        key = RETAINED_LABELS.get(label)
        if key is None or key in out:
            i += 1
            continue
        j = i + 1
        parts: list[str] = []
        while (
            j < len(lines)
            and not lines[j].endswith((":", "?"))
            and lines[j] not in SECTION_HEADINGS
        ):
            parts.append(lines[j])
            j += 1
        out[key] = " ".join(parts).replace(" ft 2", " ft2").strip()
        i = j
    return out


def project_url(number: str) -> str:
    if not re.fullmatch(r"[A-Z0-9]+", number):
        raise ValueError(f"unexpected project number {number!r}")
    return f"{PROJECT_PAGE}/{number}"


def fetch_projects(
    s: requests.Session,
    numbers: Iterable[str],
    *,
    store: RawStore | None = None,
    pause_s: float = 1.0,
) -> Iterator[dict[str, str]]:
    """Fetch and parse detail pages, yielding retained fields plus the page URL."""
    for n, number in enumerate(numbers):
        if n:
            time.sleep(pause_s)
        url = project_url(number)
        resp = s.get(url, timeout=60)
        resp.raise_for_status()
        if store is not None:
            store.save(
                resp.content,
                f"census/tabs/projects/{number}.html",
                url=url,
                final_url=resp.url,
                http_status=resp.status_code,
                content_type=resp.headers.get("Content-Type", ""),
                source_id=SOURCE_ID,
            )
        row = parse_project(resp.text)
        row["source_url"] = url
        yield row


def decode_rows(rows: Iterable[dict[str, Any]], lookups: Lookups) -> list[dict[str, Any]]:
    """Replace coded fields of search rows with their labels."""
    out = []
    for r in rows:
        out.append(
            {
                "project_number": r["ProjectNumber"],
                "project_name": r.get("ProjectName"),
                "facility_name": r.get("FacilityName"),
                "registered": r.get("ProjectCreatedOn"),
                "status": lookups.status.get(r.get("ProjectStatus") or -1),
                "city": lookups.city.get(r.get("City") or -1),
                "county": lookups.county.get(r.get("County") or -1),
                "type_of_work": lookups.type_of_work.get(r.get("TypeOfWork") or -1),
                "estimated_cost_usd": r.get("EstimatedCost"),
                "estimated_start": r.get("EstimatedStartDate"),
                "estimated_end": r.get("EstimatedEndDate"),
            }
        )
    return out


def mentions_data_center(*texts: str | None) -> bool:
    """Keyword classifier for data center projects; precision and recall are measured on a
    labeled sample before use in the census."""
    return any(t is not None and DATA_CENTER_PATTERN.search(t) for t in texts)
