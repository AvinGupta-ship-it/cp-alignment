"""Emissions, near-field concentrations and damages of backup generation (extension Component M)."""

from cpflex.externality.damages import DamageTable, damages
from cpflex.externality.nearfield import (
    Source,
    Worst,
    briggs_rise,
    briggs_sigmas,
    buoyancy_flux,
    ground_concentration,
    ground_concentration_array,
    max_offsite,
)

__all__ = [
    "DamageTable",
    "Source",
    "Worst",
    "briggs_rise",
    "briggs_sigmas",
    "buoyancy_flux",
    "damages",
    "ground_concentration",
    "ground_concentration_array",
    "max_offsite",
]
