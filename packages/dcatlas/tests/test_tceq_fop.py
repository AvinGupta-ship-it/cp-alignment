"""Statement-of-basis field parsing and generator unit counting (synthetic text)."""

from __future__ import annotations

import pytest

from dcatlas.sources import tceq_fop

SOB = """Statement of Basis of the Federal Operating Permit
Example Data LLC
Site Name: Example Campus
Physical Location: 100 Example Rd
Nearest City: Example City
County: Bexar
Permit Number: O9999
Project Type: Initial Issuance
The North American Industry Classification System (NAICS) Code: 518210
NAICS Name: Data Processing, Hosting, And Related Services
Prepared on: April 17, 2026
Operating Permit
Basis of Determination
Permit Area Process Description
The site includes   emergency generators.
"""

SOP = """Unit ID     Description                                   Authorization
EMGEN1      EMERGENCY GENERATOR 1 GROUP ENG1A             106.511/09/04/2000
EMGEN2      EMERGENCY GENERATOR 2 GROUP ENG1A             106.511/09/04/2000
EMGEN2      EMERGENCY GENERATOR 2 GROUP ENG1A             106.511/09/04/2000
FP1         FIRE PUMP ENGINE                              106.511/09/04/2000
NGEN1       NITROGEN GENERATOR                            unregistered PBR
DC3HSE      DIESEL-FIRED HOUSE GENERATOR                  106.511/09/04/2000
GENERATOR   heading line
"""


def test_parse_sob_fields() -> None:
    row = tceq_fop.parse_sob(SOB)
    assert row["site_name"] == "Example Campus"
    assert row["county"] == "Bexar" and row["permit_number"] == "O9999"
    assert row["naics_code"] == "518210" and row["prepared_on"] == "April 17, 2026"
    assert row["process_description"] == "The site includes emergency generators."
    assert tceq_fop.is_data_center(row)


def test_generator_units_and_urls() -> None:
    assert tceq_fop.generator_units(SOP) == 3
    assert tceq_fop.url(38610, "sob").endswith("/38610sob.pdf")
    with pytest.raises(ValueError):
        tceq_fop.url(1, "x")


@pytest.mark.parametrize(
    ("text", "count"),
    [
        (
            "operations will include sixty-five stationary reciprocating engines and sixty-five "
            "diesel emergency generators",
            65,
        ),
        ("the facility features 86 diesel emergency generators to provide", 86),
        ("One hundred twenty diesel-fired emergency generators (EGEN1-EGEN120)", 120),
        ("a single emergency generator", None),
    ],
)
def test_narrative_generator_count(text: str, count: int | None) -> None:
    assert tceq_fop.narrative_generator_count(text) == count


def test_words_to_int() -> None:
    assert tceq_fop.words_to_int("two hundred fifty") == 250
    assert tceq_fop.words_to_int("forty-seven") == 47
    assert tceq_fop.words_to_int("several") is None


def test_rating_floor_kw() -> None:
    from dcatlas.sources.tceq_fop import rating_floor_kw

    text = (
        "Kilowatts = Power rating is greater than 2237 KW.\n"
        "Kilowatts = Power rating is greater than 560 KW\n"
    )
    assert rating_floor_kw(text) == 2237.0
    assert rating_floor_kw("no engines here") is None
