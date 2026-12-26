"""Operator-controlled flexibility resources of a colocation campus (extension framework §2, §6).

Each resource is described by the power it can shed or supply (MW) and the energy it can
deliver over an instruction (MWh, electric equivalent). Engineering parameters have no
defaults: every value comes from a public record or from an envelope configuration that states
its source. Engine emission rates default to the federal Tier 2 ceilings for engines above
560 kW (register entry LL-20); they are upper bounds at rated load, not measurements.
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["EngineFleet", "Storage", "TIER2_ABOVE_560KW_G_PER_KWH", "ThermalCoast", "cooling_cop"]

TIER2_ABOVE_560KW_G_PER_KWH: dict[str, float] = {"nox_nmhc": 6.4, "co": 3.5, "pm": 0.20}
"""40 CFR part 1039 appendix I, table 2, kW > 560, model year 2006 onward (register LL-20)."""


def _require_nonnegative(**values: float) -> None:
    for name, value in values.items():
        if not value >= 0.0:
            raise ValueError(f"{name} must be non-negative, got {value!r}")


@dataclass(frozen=True)
class Storage:
    """Electrical storage (UPS or battery) available for grid-facing reduction.

    ``energy_mwh`` is usable energy at the inverter; ``reserve_fraction`` of it is held back for
    ride-through of a utility failure and is never offered; ``efficiency`` is the discharge
    efficiency from stored energy to delivered energy.
    """

    name: str
    power_mw: float
    energy_mwh: float
    efficiency: float
    reserve_fraction: float

    def __post_init__(self) -> None:
        _require_nonnegative(power_mw=self.power_mw, energy_mwh=self.energy_mwh)
        if not 0.0 < self.efficiency <= 1.0:
            raise ValueError("efficiency must be in (0, 1]")
        if not 0.0 <= self.reserve_fraction <= 1.0:
            raise ValueError("reserve_fraction must be in [0, 1]")

    @property
    def offered_mwh(self) -> float:
        return self.energy_mwh * (1.0 - self.reserve_fraction) * self.efficiency


@dataclass(frozen=True)
class ThermalCoast:
    """Cooling power shed by letting the data hall and chilled-water loop warm within limits.

    ``capacity_mwh_th`` is the heat the thermal mass can absorb within the permitted inlet
    temperature excursion. Shedding cooling electric power P for time t absorbs P * COP * t of
    heat, so the electric-equivalent energy is ``capacity_mwh_th / cop``. The shed power cannot
    exceed ``max_shed_fraction`` of the cooling electric power at the operating point.
    """

    capacity_mwh_th: float
    max_shed_fraction: float

    def __post_init__(self) -> None:
        _require_nonnegative(capacity_mwh_th=self.capacity_mwh_th)
        if not 0.0 <= self.max_shed_fraction <= 1.0:
            raise ValueError("max_shed_fraction must be in [0, 1]")

    def power_mw(self, cooling_mw: float) -> float:
        return self.max_shed_fraction * cooling_mw

    def energy_mwh(self, cop: float) -> float:
        if not cop > 0.0:
            raise ValueError("cop must be positive")
        return self.capacity_mwh_th / cop


@dataclass(frozen=True)
class EngineFleet:
    """On-site backup engine-generators.

    ``fuel_hours`` is the run time on stored fuel with every unit at rated output; at lower
    output the fuel lasts proportionally longer, so deliverable energy is limited by
    ``units * rating_mw * fuel_hours``.
    """

    units: int
    rating_mw: float
    fuel_hours: float
    emission_g_per_kwh: dict[str, float] = field(
        default_factory=lambda: dict(TIER2_ABOVE_560KW_G_PER_KWH)
    )

    def __post_init__(self) -> None:
        if self.units < 0:
            raise ValueError("units must be non-negative")
        _require_nonnegative(rating_mw=self.rating_mw, fuel_hours=self.fuel_hours)

    @property
    def capacity_mw(self) -> float:
        return self.units * self.rating_mw

    @property
    def fuel_energy_mwh(self) -> float:
        return self.capacity_mw * self.fuel_hours

    def emissions_kg(self, energy_mwh: float) -> dict[str, float]:
        """Emissions at the configured rates: g/kWh times MWh equals kg."""
        return {p: rate * energy_mwh for p, rate in self.emission_g_per_kwh.items()}


def cooling_cop(
    t_out_c: float, cop_ref: float, t_ref_c: float, slope_per_k: float, cop_min: float
) -> float:
    """Coefficient of performance of air-cooled heat rejection as a linear envelope in dry bulb.

    COP(T) = max(cop_min, cop_ref * (1 - slope_per_k * (T - t_ref_c))). The linear form and its
    parameters are an envelope parameterization fitted to published performance curves in
    Component K; it is not a manufacturer curve.
    """
    if not (cop_ref > 0.0 and cop_min > 0.0):
        raise ValueError("COP parameters must be positive")
    return max(cop_min, cop_ref * (1.0 - slope_per_k * (t_out_c - t_ref_c)))
