"""CyrusOne public facility pages (DS-44): the known population for census validation.

The company's sitemap lists one page per facility or campus. Each North American page states the
technical space and total IT capacity and lists technical specifications, which can include the
power configuration, generator count and runtime, UPS count and battery time, and cooling design.
Values are recorded as published. Pages give no street addresses, so facilities are linked to
other records by name and place.
"""

from __future__ import annotations

import html
import re
import time
from collections.abc import Iterable, Iterator
from typing import Any

import requests

from dcatlas.rawstore import RawStore

__all__ = [
    "NA_PREFIX",
    "SITEMAP",
    "SOURCE_ID",
    "facility_urls",
    "fetch_facilities",
    "is_texas",
    "parse_facility",
    "parse_specifications",
    "slug",
]

SITEMAP = "https://www.cyrusone.com/sitemap.xml"
NA_PREFIX = "https://www.cyrusone.com/data-centers/north-america/"
SOURCE_ID = "DS-44"

TEXAS_SLUG = re.compile(
    r"texas|(?:^|-)tx(?:-|$)|san-antonio|richardson|sulphur-springs|bosque|freestone|medina"
    r"|lewisville|carrollton|allen|austin|houston"
)
EXCLUDED_SLUG = re.compile(r"generator-schedule")
FOOTER_MARKERS = (
    "Schedule a Tour",
    "Contact Us",
    "Request a Quote",
    "Talk to an Expert",
    "Related",
)

GENERATORS = re.compile(
    r"(\d+)\s+(.*?)\s*generators?\b(?:.*?(\d+(?:\.\d+)?)[- ]hour runtime)?", re.IGNORECASE
)
UPS = re.compile(r"(\d+)\s+UPS systems?(?:.*?(\d+(?:\.\d+)?)[- ]minute)?", re.IGNORECASE)
GENERATOR_RATING = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(kW|MW)\s*each", re.IGNORECASE)
POWER_CONFIG = re.compile(r"(\d+(?:\.\d+)?)\s*MW\s+(.*?)\s*power configuration", re.IGNORECASE)


def facility_urls(sitemap_xml: str) -> list[str]:
    """North American facility page URLs from the sitemap, without schedule pages."""
    locs = re.findall(r"<loc>([^<]+)</loc>", sitemap_xml)
    out = {u.split("?")[0] for u in locs if u.startswith(NA_PREFIX)}
    return sorted(u for u in out if not EXCLUDED_SLUG.search(u))


def slug(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[1]


def is_texas(url: str) -> bool:
    return bool(TEXAS_SLUG.search(slug(url)))


def _lines(page_html: str) -> list[str]:
    body = re.sub(r"<(script|style)\b.*?</\1>", "", page_html, flags=re.S | re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", body))
    return [line.strip() for line in text.split("\n") if line.strip()]


def _number(text: str) -> float | None:
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)", text)
    return float(m.group(1).replace(",", "")) if m else None


def parse_facility(page_html: str) -> dict[str, Any]:
    """Published key features and technical specifications of one facility page."""
    title = re.search(r"<title>(.*?)</title>", page_html, re.S | re.I)
    lines = _lines(page_html)
    row: dict[str, Any] = {
        "page_title": html.unescape(title.group(1)).strip() if title else None,
        "technical_space_sqft": None,
        "it_capacity_mw": None,
        "specifications": [],
    }
    for i, line in enumerate(lines[1:], start=1):
        if line == "Technical IT Space" and row["technical_space_sqft"] is None:
            row["technical_space_sqft"] = _number(lines[i - 1])
        if line == "Total IT Capacity" and row["it_capacity_mw"] is None:
            row["it_capacity_mw"] = _number(lines[i - 1])
    if "Technical Specifications" in lines:
        specs = []
        for line in lines[lines.index("Technical Specifications") + 1 :]:
            if line.startswith(FOOTER_MARKERS) or len(line) > 200:
                break
            specs.append(line)
        row["specifications"] = specs
    row.update(parse_specifications(row["specifications"]))
    return row


def parse_specifications(specs: Iterable[str]) -> dict[str, Any]:
    """Generator, UPS, power-configuration and cooling fields from specification lines."""
    out: dict[str, Any] = {
        "generator_count": None,
        "generator_description": None,
        "generator_runtime_h": None,
        "generator_rating_kw": None,
        "ups_count": None,
        "ups_battery_min": None,
        "power_config_mw": None,
        "power_config": None,
        "cooling": None,
    }
    cooling = []
    for line in specs:
        g = GENERATORS.search(line)
        if g and out["generator_count"] is None and "generator" in line.lower():
            out["generator_count"] = int(g.group(1))
            out["generator_description"] = g.group(2) or None
            out["generator_runtime_h"] = float(g.group(3)) if g.group(3) else None
            r = GENERATOR_RATING.search(line)
            if r:
                value = float(r.group(1).replace(",", ""))
                out["generator_rating_kw"] = value * (1000.0 if r.group(2).upper() == "MW" else 1.0)
        u = UPS.search(line)
        if u and out["ups_count"] is None:
            out["ups_count"] = int(u.group(1))
            out["ups_battery_min"] = float(u.group(2)) if u.group(2) else None
        p = POWER_CONFIG.search(line)
        if p and out["power_config_mw"] is None:
            out["power_config_mw"] = float(p.group(1))
            out["power_config"] = p.group(2) or None
        if "cooling" in line.lower():
            cooling.append(line)
    out["cooling"] = "; ".join(cooling) or None
    return out


def fetch_facilities(
    s: requests.Session,
    urls: Iterable[str],
    *,
    store: RawStore | None = None,
    pause_s: float = 1.0,
) -> Iterator[dict[str, Any]]:
    for n, url in enumerate(urls):
        if n:
            time.sleep(pause_s)
        resp = s.get(url, timeout=60)
        resp.raise_for_status()
        if store is not None:
            store.save(
                resp.content,
                f"census/cyrusone/{slug(url)}.html",
                url=url,
                final_url=resp.url,
                http_status=resp.status_code,
                content_type=resp.headers.get("Content-Type", ""),
                source_id=SOURCE_ID,
            )
        row = parse_facility(resp.text)
        row["slug"] = slug(url)
        row["source_url"] = url
        yield row
