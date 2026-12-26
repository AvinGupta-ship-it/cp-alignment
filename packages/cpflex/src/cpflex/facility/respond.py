"""Response attribution for an operator-only curtailment instruction (extension framework §2).

An instruction asks the campus to hold grid demand ``delta_mw`` below its baseline for
``duration_h``. Without tenant curtailment the operator can use stored energy (UPS, battery),
cooling shed (thermal coast) and engines. Engines are used last, so the attribution minimizes
combustion.

Maximum non-combustion energy. With each non-combustion resource r limited to power P_r and
energy E_r, and the aggregate limited to delta_mw at every instant, the largest deliverable
non-combustion energy is

    E_nc* = min(delta_mw * d, sum_r min(E_r, P_r * d)),

attained by running each resource at the constant rate min(E_r / d, P_r), scaled down
uniformly if the sum exceeds delta_mw. No schedule can exceed either term, so E_nc* is optimal;
``tests/test_facility.py`` verifies this against a time-indexed linear program.

Substitution share. sigma = E_engine / (E_engine + E_nc) over the operator-supplied reduction.
Proposition P10: sigma >= 1 - (sum_r E_r) / (delta_mw * d), with equality when no power limit
binds and the engines cover the remainder.
"""

from __future__ import annotations

from dataclasses import dataclass

from cpflex.facility.resources import EngineFleet, Storage, ThermalCoast

__all__ = ["Campus", "Response", "respond", "sigma_lower_bound"]


@dataclass(frozen=True)
class Campus:
    """A colocation campus at an operating point.

    ``it_mw`` and ``cooling_mw`` are the IT and cooling electric demand at the operating point;
    ``cop`` is the cooling coefficient of performance there (see ``cooling_cop``).
    """

    name: str
    it_mw: float
    cooling_mw: float
    cop: float
    storages: tuple[Storage, ...]
    thermal: ThermalCoast | None
    engines: EngineFleet | None

    @property
    def demand_mw(self) -> float:
        return self.it_mw + self.cooling_mw


@dataclass(frozen=True)
class Response:
    """Energy by resource over the instruction, MWh. ``unmet_mwh`` needs tenant curtailment."""

    requested_mwh: float
    storage_mwh: dict[str, float]
    thermal_mwh: float
    engine_mwh: float
    unmet_mwh: float

    @property
    def noncombustion_mwh(self) -> float:
        return sum(self.storage_mwh.values()) + self.thermal_mwh

    @property
    def operator_mwh(self) -> float:
        return self.noncombustion_mwh + self.engine_mwh

    @property
    def sigma(self) -> float:
        """Substitution share of combustion in operator-supplied reduction (nan if none)."""
        total = self.operator_mwh
        return self.engine_mwh / total if total > 0.0 else float("nan")


def _resource_limits(campus: Campus) -> list[tuple[str, float, float]]:
    limits = [(s.name, s.power_mw, s.offered_mwh) for s in campus.storages]
    if campus.thermal is not None:
        limits.append(
            (
                "thermal",
                campus.thermal.power_mw(campus.cooling_mw),
                campus.thermal.energy_mwh(campus.cop),
            )
        )
    return limits


def respond(campus: Campus, delta_mw: float, duration_h: float) -> Response:
    """Attribute an operator-only reduction of ``delta_mw`` held for ``duration_h``."""
    if not (delta_mw >= 0.0 and duration_h >= 0.0):
        raise ValueError("delta_mw and duration_h must be non-negative")
    if delta_mw > campus.demand_mw:
        raise ValueError("cannot reduce grid demand below zero")
    requested = delta_mw * duration_h
    limits = _resource_limits(campus)
    caps = {name: min(energy, power * duration_h) for name, power, energy in limits}
    available = sum(caps.values())
    if available <= requested:
        delivered = dict(caps)
        remainder = requested - available
    else:
        delivered = {name: (cap / available) * requested for name, cap in caps.items()}
        remainder = 0.0
    thermal = delivered.pop("thermal", 0.0)
    engine = 0.0
    if campus.engines is not None and remainder > 0.0:
        engine_power = min(campus.engines.capacity_mw, delta_mw)
        engine = min(remainder, engine_power * duration_h, campus.engines.fuel_energy_mwh)
    unmet = max(0.0, remainder - engine)
    return Response(requested, delivered, thermal, engine, unmet)


def sigma_lower_bound(campus: Campus, delta_mw: float, duration_h: float) -> float:
    """Proposition P10 bound, 1 - (sum of non-combustion energy) / (delta_mw * d), floored at 0."""
    requested = delta_mw * duration_h
    if requested <= 0.0:
        return 0.0
    energy = sum(e for _, _, e in _resource_limits(campus))
    return max(0.0, 1.0 - energy / requested)
