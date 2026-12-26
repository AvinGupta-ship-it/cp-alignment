"""E33: non-combustion substitutes for engine deployment at diesel-backed campuses.

Battery storage. To each E24 campus draw (same Sobol envelopes) a battery of energy h hours of
facility demand is added, with power equal to the instruction (50 % of facility demand),
discharge efficiency 0.95 and 10 % reserve. For h in 0-4 hours, sigma(d) is recomputed for
d in 0.5, 1, 2 and 4 hours. The escape duration is the smallest h at which sigma(1 h) < 0.7 in at
least 90 % of draws for every campus (the H11 refutation design).

Cost. Installed cost of a 4-hour utility-scale lithium-ion system in the 2024 base year,
$334/kWh (2024 dollars; NREL Cost Projections for Utility-Scale Battery Storage: 2025 Update,
Table 2), annualized over 15 years at a 7 % real discount rate. The utility-scale 4-hour value
is a lower bound for shorter behind-the-meter systems. Market revenue from the battery is not
counted, so the figures are gross costs of substitution. Gross cost per MWh of engine output
avoided is reported for deployment hours per year spanning the E25 range (hours with PRC below
3,000 MW: about 1 to 160 per year), with deployments taken as one-hour events, against damages
per engine MWh from E27.

Tenant IT. Curtailing IT instead of running engines costs society less than engine damages
whenever the value of the curtailed computing per MWh is below D (fuel and wear excluded, which
would raise the threshold). The break-even compute value is reported by model.

Usage: python studies/txdc/e33_substitutes.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pandas as pd
from scipy.stats import qmc

from cpflex.facility import Campus, Storage, respond

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "e33"
HOURS = (0.0, 0.25, 0.5, 1.0, 2.0, 4.0)
DURATIONS = (0.5, 1.0, 2.0, 4.0)
SHARE = 0.5
N_DRAWS = 1024
CAPEX_USD_PER_KWH = 334.0
LIFE_Y, RATE = 15, 0.07
DEPLOY_HOURS = (1.0, 10.0, 50.0, 160.0)
USABLE = 0.95 * 0.90  # discharge efficiency times (1 - reserve)


def _e24() -> Any:
    spec = importlib.util.spec_from_file_location(
        "e24", Path(__file__).with_name("e24_flex_envelopes.py")
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def crf(rate: float, years: int) -> float:
    return rate * (1 + rate) ** years / ((1 + rate) ** years - 1)


def with_battery(campus: Campus, hours: float) -> Campus:
    if hours <= 0:
        return campus
    bess = Storage(
        "bess",
        SHARE * campus.demand_mw,
        hours * campus.demand_mw,
        efficiency=0.95,
        reserve_fraction=0.10,
    )
    return Campus(
        campus.name,
        campus.it_mw,
        campus.cooling_mw,
        campus.cop,
        (*campus.storages, bess),
        campus.thermal,
        campus.engines,
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    e24 = _e24()
    draws = qmc.Sobol(d=7, scramble=True, seed=20261225).random(N_DRAWS)
    rows = []
    for _, row in e24.campuses().iterrows():
        for k, u in enumerate(draws):
            base = e24.build(row, u)
            for h in HOURS:
                c = with_battery(base, h)
                for d in DURATIONS:
                    r = respond(c, SHARE * c.demand_mw, d)
                    rows.append(
                        {
                            "campus": c.name,
                            "draw": k,
                            "battery_h": h,
                            "duration_h": d,
                            "sigma": r.sigma,
                        }
                    )
    df = pd.DataFrame(rows)
    by_campus = df.assign(low=(df["sigma"] < 0.7).astype(float)).pivot_table(
        index=["battery_h", "campus"], columns="duration_h", values="low", aggfunc="mean"
    )
    share_low = by_campus.groupby(level="battery_h").min()
    median = df.pivot_table(
        index="battery_h", columns="duration_h", values="sigma", aggfunc="median"
    )
    share_low.to_csv(OUT / "min_share_sigma_lt_0p7_by_battery.csv")
    median.to_csv(OUT / "median_sigma_by_battery.csv")
    escape = share_low[share_low[1.0] >= 0.9]
    escape_h = float(escape.index.min()) if len(escape) else float("nan")

    annual = crf(RATE, LIFE_Y) * CAPEX_USD_PER_KWH * 1000.0  # USD per MWh of capacity per year
    dmg = pd.read_csv(ROOT / "results/e27/damages_per_mwh_summary.csv")
    dmg = dmg[dmg["valuation"] == "native"].set_index("model")["50%"]
    cost_rows = []
    for h in [x for x in HOURS if x > 0]:
        for hrs in DEPLOY_HOURS:
            # per MW of facility demand, deployments as one-hour events: each event avoids
            # min(instruction, usable battery energy) MWh of engine output
            avoided = hrs * min(SHARE, USABLE * h)
            cost = annual * h / avoided
            cost_rows.append(
                {
                    "battery_h": h,
                    "deployment_h_per_year": hrs,
                    "annualized_usd_per_mw_demand": annual * h,
                    "avoided_engine_mwh_per_mw": avoided,
                    "gross_cost_usd_per_avoided_engine_mwh": cost,
                    **{f"ratio_to_damage_{m}": cost / float(v) for m, v in dmg.items()},
                }
            )
    cost = pd.DataFrame(cost_rows)
    cost.to_csv(OUT / "battery_cost_per_avoided_engine_mwh.csv", index=False)
    it = pd.DataFrame({"model": dmg.index, "break_even_compute_value_usd_per_mwh": dmg.to_numpy()})
    it.to_csv(OUT / "tenant_it_break_even.csv", index=False)
    summary = {
        "campuses": df["campus"].nunique(),
        "escape_battery_h_sigma1h_lt_0p7_in_90pct": escape_h,
        "median_sigma_1h_no_battery": float(median.loc[0.0, 1.0]),
        "median_sigma_1h_battery_1h": float(median.loc[1.0, 1.0]),
        "capex_usd_per_kwh_2024": CAPEX_USD_PER_KWH,
        "annualized_usd_per_mwh_capacity_year": annual,
        "min_gross_cost_per_avoided_mwh": float(
            cost["gross_cost_usd_per_avoided_engine_mwh"].min()
        ),
    }
    pd.Series(summary).to_csv(OUT / "summary.csv", header=["value"])
    print(share_low.round(3).to_string())
    print(median.round(3).to_string())
    print(cost.round(1).to_string(index=False))
    print(pd.Series(summary).to_string())


if __name__ == "__main__":
    main()
