"""Machine-readable large-load instruments (extension Component I).

Each instrument is a tuple (trigger, notice, duration, metered quantity, counterparty,
compensation, eligible resources, emission constraint) with its legal basis and the register
entries that support every field (``docs/specs/LARGE_LOAD_REGISTER.md``). Specifications live in
``specs/instruments/*.yaml`` and are validated by this schema.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

__all__ = ["CONTROLLER", "Instrument", "RESOURCES", "load", "load_all"]

Resource = Literal["tenant_it", "cooling", "storage", "backup_engines", "host_generator"]
RESOURCES: tuple[Resource, ...] = (
    "tenant_it",
    "cooling",
    "storage",
    "backup_engines",
    "host_generator",
)
CONTROLLER: dict[Resource, str] = {
    "tenant_it": "tenant",
    "cooling": "operator",
    "storage": "operator",
    "backup_engines": "operator",
    "host_generator": "host generator",
}
"""Controlling party of each resource in a colocation campus (EXTENSION_MANUAL.md §3.2)."""


class Instrument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    id: str
    name: str
    legal_basis: str
    register_ids: list[str] = Field(alias="register")
    status: str
    trigger: str
    notice: str
    duration: str
    metered_quantity: str
    counterparty: str
    compensation: str
    eligible_resources: list[Resource]
    emission_constraint: str
    applies_to: str

    @field_validator("register_ids")
    @classmethod
    def _register_ids(cls, v: list[str]) -> list[str]:
        if not v or any(not x.startswith("LL-") for x in v):
            raise ValueError("every instrument cites at least one LL- register entry")
        return v


def load(path: Path) -> Instrument:
    return Instrument.model_validate(yaml.safe_load(path.read_text()))


def load_all(directory: Path) -> list[Instrument]:
    """All instruments in ``directory``; each file name must equal its instrument id."""
    out = []
    for p in sorted(directory.glob("*.yaml")):
        inst = load(p)
        if inst.id != p.stem:
            raise ValueError(f"{p.name}: id {inst.id!r} does not match the file name")
        out.append(inst)
    return out
