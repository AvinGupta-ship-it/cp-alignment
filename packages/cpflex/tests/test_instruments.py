"""Instrument specifications validate and cite existing register entries."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from cpflex.instruments import RESOURCES, Instrument, load_all

ROOT = Path(__file__).resolve().parents[3]


def test_all_specs_validate_and_cite_register() -> None:
    specs = load_all(ROOT / "specs/instruments")
    assert len(specs) >= 8
    register = (ROOT / "docs/specs/LARGE_LOAD_REGISTER.md").read_text()
    known = set(re.findall(r"^\| (LL-\d+) \|", register, flags=re.MULTILINE))
    for s in specs:
        assert set(s.register_ids) <= known, (s.id, set(s.register_ids) - known)
        assert set(s.eligible_resources) <= set(RESOURCES)


def test_schema_rejects_unknown_fields_and_resources() -> None:
    base = {
        "id": "x",
        "name": "x",
        "legal_basis": "x",
        "register": ["LL-01"],
        "status": "x",
        "trigger": "x",
        "notice": "x",
        "duration": "x",
        "metered_quantity": "x",
        "counterparty": "x",
        "compensation": "x",
        "eligible_resources": ["storage"],
        "emission_constraint": "x",
        "applies_to": "x",
    }
    Instrument.model_validate(base)
    with pytest.raises(ValueError):
        Instrument.model_validate({**base, "extra": 1})
    with pytest.raises(ValueError):
        Instrument.model_validate({**base, "eligible_resources": ["wind"]})
    with pytest.raises(ValueError):
        Instrument.model_validate({**base, "register": ["R-01"]})
