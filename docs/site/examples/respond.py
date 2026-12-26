"""Attribute an operator-only curtailment to campus resources with cpflex."""

from cpflex.facility import Campus, EngineFleet, Storage, ThermalCoast, respond, sigma_lower_bound

campus = Campus(
    name="example",
    it_mw=36.0,
    cooling_mw=9.0,
    cop=4.0,
    storages=(
        Storage("ups", power_mw=36.0, energy_mwh=4.2, efficiency=0.95, reserve_fraction=0.5),
    ),
    thermal=ThermalCoast(capacity_mwh_th=6.0, max_shed_fraction=0.6),
    engines=EngineFleet(units=24, rating_mw=2.25, fuel_hours=48.0),
)
delta = 0.5 * campus.demand_mw
for hours in (0.25, 0.5, 1.0, 2.0, 4.0):
    r = respond(campus, delta, hours)
    bound = sigma_lower_bound(campus, delta, hours)
    print(f"{hours:>5} h  sigma = {r.sigma:.2f}  (P10 bound {bound:.2f})")
    assert r.sigma >= bound - 1e-12
