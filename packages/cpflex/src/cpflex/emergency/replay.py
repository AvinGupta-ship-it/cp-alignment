"""Fleet deployment replay: allocation of a required reduction across backup sites over time.

A replay takes a required reduction R_t (MW) on a grid of intervals of length dt_h, a fleet of
sites with available capacity, damages per MWh and fuel-limited energy, and an allocation rule.
With fuel limits slack and linear damages, the damage-weighted rule's damages are the integral
of the fleet's cumulative cost curve (Proposition P14), so ``curve_cost`` evaluates whole event
sets at once. ``replay_with_fuel`` steps through time when stored fuel can bind, filling each
interval in rule order from sites with fuel remaining.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = ["CostCurve", "FuelReplay", "RULES", "curve_cost", "replay_with_fuel", "rule_curve"]

RULES = ("pro_rata", "damage_weighted", "cleanest_technology_first")


@dataclass(frozen=True)
class CostCurve:
    """Cumulative capacity and cost of filling a reduction in a fixed site order."""

    cum_mw: np.ndarray
    cum_usd_per_h: np.ndarray

    @property
    def capacity_mw(self) -> float:
        return float(self.cum_mw[-1])


def rule_curve(
    rule: str, capacity: np.ndarray, damage: np.ndarray, tech_rank: np.ndarray
) -> CostCurve:
    """Piecewise-linear cost of filling R MW under ``rule`` (dollars per hour at R)."""
    cap = np.clip(capacity, 0.0, None)
    if rule == "pro_rata":
        total = cap.sum()
        mean = float((cap * damage).sum() / total) if total > 0 else 0.0
        return CostCurve(np.array([0.0, total]), np.array([0.0, total * mean]))
    if rule == "damage_weighted":
        order = np.argsort(damage, kind="stable")
        c, d = cap[order], damage[order]
    elif rule == "cleanest_technology_first":
        # One segment per emission class, each at the capacity-weighted mean damage of the class.
        classes = np.unique(tech_rank)
        c = np.array([cap[tech_rank == k].sum() for k in classes])
        d = np.array(
            [
                (cap[tech_rank == k] * damage[tech_rank == k]).sum() / c[i] if c[i] > 0 else 0.0
                for i, k in enumerate(classes)
            ]
        )
    else:
        raise ValueError(f"unknown rule {rule!r}")
    return CostCurve(
        np.concatenate([[0.0], np.cumsum(c)]), np.concatenate([[0.0], np.cumsum(c * d)])
    )


def curve_cost(required_mw: np.ndarray, curve: CostCurve) -> tuple[np.ndarray, np.ndarray]:
    """Damages per hour and served MW for each required reduction (capped at fleet capacity)."""
    served = np.minimum(np.clip(required_mw, 0.0, None), curve.capacity_mw)
    return np.interp(served, curve.cum_mw, curve.cum_usd_per_h), served


@dataclass(frozen=True)
class FuelReplay:
    damages_usd: float
    served_mwh: float
    unserved_mwh: float
    served_mw: np.ndarray


def replay_with_fuel(
    required_mw: np.ndarray,
    dt_h: np.ndarray,
    capacity: np.ndarray,
    damage: np.ndarray,
    fuel_h: np.ndarray,
    rule: str,
    tech_rank: np.ndarray | None = None,
) -> FuelReplay:
    """Step through intervals with per-site energy limits ``capacity * fuel_h``.

    Each interval's requirement is met from sites with fuel remaining: in damage order
    (damage-weighted), by emission class with proportional sharing inside a class
    (cleanest technology first), or in proportion to the capacity still able to run (pro rata).
    A site's output in an interval is limited by its capacity and by remaining fuel divided by
    the interval length.
    """
    n = len(capacity)
    tech = np.zeros(n) if tech_rank is None else tech_rank
    energy = np.clip(capacity, 0.0, None) * np.clip(fuel_h, 0.0, None)
    served_series = np.zeros(len(required_mw))
    damages = 0.0
    unserved = 0.0
    if rule == "damage_weighted":
        order = np.argsort(damage, kind="stable")
        cap_o, dmg_o = capacity[order], damage[order]
        energy_o = energy[order]
        for t, (r, dt) in enumerate(zip(required_mw, dt_h, strict=True)):
            need = max(float(r), 0.0)
            if need <= 0 or dt <= 0:
                continue
            avail = np.minimum(cap_o, energy_o / dt)
            before = np.cumsum(avail) - avail
            x = np.clip(need - before, 0.0, avail)
            energy_o -= x * dt
            take = float(x.sum())
            damages += float((x * dmg_o).sum() * dt)
            served_series[t] = take
            unserved += (need - take) * dt
        return FuelReplay(damages, float((served_series * dt_h).sum()), unserved, served_series)
    if rule == "cleanest_technology_first":
        groups = [np.flatnonzero(tech == k) for k in np.unique(tech)]
    elif rule == "pro_rata":
        groups = [np.arange(n)]
    else:
        raise ValueError(f"unknown rule {rule!r}")
    for t, (r, dt) in enumerate(zip(required_mw, dt_h, strict=True)):
        need = max(float(r), 0.0)
        if need <= 0 or dt <= 0:
            continue
        avail = np.minimum(capacity, energy / dt)
        for g in groups:
            if need <= 1e-12:
                break
            a = avail[g]
            tot = a.sum()
            if tot <= 0:
                continue
            take = min(need, tot)
            x = a * (take / tot)
            energy[g] -= x * dt
            damages += float((x * damage[g]).sum() * dt)
            need -= take
            served_series[t] += take
        unserved += need * dt
    return FuelReplay(damages, float((served_series * dt_h).sum()), unserved, served_series)
