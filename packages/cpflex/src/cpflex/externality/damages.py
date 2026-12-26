"""Health damages from emissions through marginal damages per ton.

A ``DamageTable`` maps (pollutant, key) to a marginal damage in dollars per metric ton, where
the key identifies location, season and release class as the source model resolves them, and
records the model, dollar year and valuation basis so that every reported damage carries them
(EXTENSION_MANUAL.md, Component M).
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["DamageTable", "damages"]


@dataclass(frozen=True)
class DamageTable:
    model: str
    dollar_year: int
    valuation: str
    usd_per_t: dict[tuple[str, str], float] = field(default_factory=dict)

    def value(self, pollutant: str, key: str) -> float:
        try:
            return self.usd_per_t[(pollutant, key)]
        except KeyError:
            raise KeyError(
                f"{self.model}: no marginal damage for {pollutant!r} at {key!r}"
            ) from None


def damages(emissions_t: dict[str, float], key: str, table: DamageTable) -> dict[str, float]:
    """Damages in dollars by pollutant for emissions in metric tons at ``key``."""
    return {p: t * table.value(p, key) for p, t in emissions_t.items()}
