"""Company facility page parsing (synthetic fixture)."""

from __future__ import annotations

from pathlib import Path

from dcatlas.sources import cyrusone

FIXTURE = Path(__file__).parent / "fixtures" / "company_facility.html"


def test_parse_facility_key_features_and_specs() -> None:
    row = cyrusone.parse_facility(FIXTURE.read_text(encoding="utf-8"))
    assert row["page_title"].startswith("Example City, TX")
    assert row["technical_space_sqft"] == 295785.0
    assert row["it_capacity_mw"] == 36.0
    assert row["generator_count"] == 8 and row["generator_runtime_h"] == 48.0
    assert row["generator_description"] == "Detroit Diesel"
    assert row["ups_count"] == 16 and row["ups_battery_min"] == 7.0
    assert row["power_config_mw"] == 18.0 and row["power_config"] == "distributed redundant"
    assert "indirect evaporative" in row["cooling"]
    assert all("footer" not in s for s in row["specifications"])


def test_sitemap_filter_and_texas_slugs() -> None:
    xml = (
        "".join(
            f"<url><loc>{cyrusone.NA_PREFIX}{s}</loc></url>"
            for s in [
                "allen-texas",
                "houston-tx",
                "san-antonio-sat2-sat4",
                "bosque-county-tx",
                "medina-county",
                "aurora-il",
                "aurora-il-back-up-generator-schedule",
                "chandler-arizona",
            ]
        )
        + "<url><loc>https://www.cyrusone.com/data-centers/emea/london-uk-lon1</loc></url>"
    )
    urls = cyrusone.facility_urls(xml)
    assert len(urls) == 7
    texas = [cyrusone.slug(u) for u in urls if cyrusone.is_texas(u)]
    assert sorted(texas) == [
        "allen-texas",
        "bosque-county-tx",
        "houston-tx",
        "medina-county",
        "san-antonio-sat2-sat4",
    ]


def test_specifications_without_runtime_or_battery() -> None:
    out = cyrusone.parse_specifications(["12 generators", "4 UPS systems"])
    assert out["generator_count"] == 12 and out["generator_runtime_h"] is None
    assert out["ups_count"] == 4 and out["ups_battery_min"] is None
    assert out["cooling"] is None


def test_generator_rating_each() -> None:
    out = cyrusone.parse_specifications(["68 diesel generators (2,250 kW each)"])
    assert out["generator_count"] == 68 and out["generator_rating_kw"] == 2250.0
    assert out["generator_description"] == "diesel"
