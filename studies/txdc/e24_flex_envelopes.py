"""E24: operator-only flexibility envelopes and substitution share sigma for public-record campus
twins (Component K, H11).

Campuses: CyrusOne Texas pages that publish total IT capacity (register PR-12, PR-13). Published
values are used where they exist (IT capacity, UPS battery minutes, generator count, rating and
runtime). Everything else is an envelope sampled by a scrambled Sobol sequence; the envelopes are
deliberately wide and are stated below. Results are model scenarios for diesel-backed campuses,
not descriptions of any facility's operation.

Envelopes (per draw):
  UPS battery minutes when unpublished: 5-15; UPS share held for ride-through: 0.5-1.0
  Battery storage beyond UPS: none (none is published for these campuses)
  Cooling COP at the outdoor temperature: 2.0-5.0; cooling shed limit: 0.3-1.0 of cooling power
  Thermal coast: 0-20 minutes of the IT heat load absorbed within inlet limits
  Engine capacity when unpublished: 1.0-1.5 times facility demand; fuel hours when unpublished:
  12-48 (ERCOT survey range, register LL-37)
Instruction: reduce grid demand by 25 %, 50 % or 100 % of facility demand for 0.25-8 h.

Usage: python studies/txdc/e24_flex_envelopes.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import qmc

from cpflex.facility import Campus, EngineFleet, Storage, ThermalCoast, respond

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "e24"
DURATIONS_H = (0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
SHARES = (0.25, 0.5, 1.0)
N_DRAWS = 1024


def campuses() -> pd.DataFrame:
    df = pd.read_parquet(ROOT / "data" / "interim" / "census" / "cyrusone_texas_facilities.parquet")
    df = df[df["it_capacity_mw"].notna()].drop_duplicates(
        ["it_capacity_mw", "technical_space_sqft", "specifications"]
    )
    return df.reset_index(drop=True)


def build(row: pd.Series, u: np.ndarray) -> Campus:
    it = float(row["it_capacity_mw"])
    cop = 2.0 + 3.0 * u[2]
    cooling = it / cop
    facility = it + cooling
    ups_min = float(row["ups_battery_min"]) if pd.notna(row["ups_battery_min"]) else 5 + 10 * u[0]
    ups = Storage(
        "ups", it, it * ups_min / 60.0, efficiency=0.95, reserve_fraction=0.5 + 0.5 * u[1]
    )
    thermal = ThermalCoast(
        capacity_mwh_th=it * (20.0 * u[4]) / 60.0, max_shed_fraction=0.3 + 0.7 * u[3]
    )
    if pd.notna(row["generator_count"]) and pd.notna(row["generator_rating_kw"]):
        units, rating = int(row["generator_count"]), float(row["generator_rating_kw"]) / 1000.0
    else:
        units, rating = 1, facility * (1.0 + 0.5 * u[5])
    fuel = (
        float(row["generator_runtime_h"])
        if pd.notna(row["generator_runtime_h"])
        else 12 + 36 * u[6]
    )
    return Campus(
        str(row["slug"]), it, cooling, cop, (ups,), thermal, EngineFleet(units, rating, fuel)
    )


def main() -> None:
    sampler = qmc.Sobol(d=7, scramble=True, seed=20261225)
    draws = sampler.random(N_DRAWS)
    rows = []
    for _, row in campuses().iterrows():
        for k, u in enumerate(draws):
            campus = build(row, u)
            for share in SHARES:
                delta = share * campus.demand_mw
                for d in DURATIONS_H:
                    r = respond(campus, delta, d)
                    rows.append(
                        {
                            "campus": campus.name,
                            "draw": k,
                            "share": share,
                            "duration_h": d,
                            "sigma": r.sigma,
                            "unmet_share": r.unmet_mwh / r.requested_mwh,
                            "thermal_share_of_demand": r.thermal_mwh / (campus.demand_mw * d),
                        }
                    )
    df = pd.DataFrame(rows)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_parquet(RESULTS / "envelopes.parquet", index=False)
    long = df[df["duration_h"] >= 0.5]
    by_campus = long.groupby("campus")["sigma"].apply(lambda s: float((s >= 0.9).mean()))
    thermal_half_hour = df[df["duration_h"] == 0.5]["thermal_share_of_demand"].quantile(0.95)
    summary = pd.DataFrame(
        {
            "campus": by_campus.index,
            "share_of_cases_sigma_ge_0p9_for_d_ge_0p5h": by_campus.to_numpy(),
            "min_sigma_d_ge_0p5h": long.groupby("campus")["sigma"].min().to_numpy(),
            "median_sigma_d_0p25h": df[df["duration_h"] == 0.25]
            .groupby("campus")["sigma"]
            .median()
            .to_numpy(),
            "max_unmet_share": df.groupby("campus")["unmet_share"].max().to_numpy(),
        }
    )
    summary.to_csv(RESULTS / "summary_by_campus.csv", index=False)
    grid = df.pivot_table(
        index="duration_h",
        columns="share",
        values="sigma",
        aggfunc=lambda s: float((s >= 0.9).mean()),
    )
    grid.to_csv(RESULTS / "share_sigma_ge_0p9_by_duration_and_share.csv")
    median = df.pivot_table(index="duration_h", columns="share", values="sigma", aggfunc="median")
    median.to_csv(RESULTS / "median_sigma_by_duration_and_share.csv")
    print(grid.round(2).to_string())
    print(median.round(2).to_string())
    decision = {
        "campuses": len(summary),
        "h11_part1_all_campuses_ge_90pct": bool(
            (summary["share_of_cases_sigma_ge_0p9_for_d_ge_0p5h"] >= 0.9).all()
        ),
        "p95_thermal_share_of_demand_at_0p5h": float(thermal_half_hour),
        "h11_part2_thermal_le_5pct": bool(thermal_half_hour <= 0.05),
    }
    pd.Series(decision).to_csv(RESULTS / "h11_decision.csv", header=["value"])
    print(summary.round(3).to_string(index=False))
    print(pd.Series(decision).to_string())


if __name__ == "__main__":
    main()
