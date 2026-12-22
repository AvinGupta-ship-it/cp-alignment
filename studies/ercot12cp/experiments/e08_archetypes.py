"""E08: archetype comparison under the same tariff and information.

Archetypes (Component D; parameters are scenario constructions, not estimates of any site):

  A0  inflexible, flat utilization                                      no response
  A1  latency-sensitive inference, 10 % of facility demand curtailable,
      curtailed work lost                                               E-MY
  A2  AI training, on-off utilization, 80 % curtailable, work deferred
      within 72 h at 5 % restart energy and a deferral cost             E-RH
  A3  batch or HPC, diurnal utilization with headroom, 60 % curtailable,
      work deferred within 6, 24 or 72 h                                E-RH
  A4  interruptible mining, 95 % curtailable, work lost                 E-MY
  A5  partially flexible mixed site, 30 % shed on the overview's alert
      rule, work lost                                                   E-TH

Facility demand l0_t = (NCP/CPD) x facility_profile (PUE driven by zone temperature,
utilization profile), per MW of contracted demand; rebound is limited to CPD - l0_t.

Information is the same for every archetype: hour-level peak probabilities of the
recalibrated scenario model (M2iso) from the E06/E07 rolling fits with EIA-930 forecasts, two
decisions per operating day (15:00 on D-1 for intervals before 09:00 on D, 09:00 on D for the
rest), test years 2018-2026. Beyond the operating day the receding-horizon problem uses
climatology (M0) of the same test year and, under real-time exposure, day-ahead prices of the
operating day at the same hour. E-TH alerts every hour whose M1 day-of score exceeds the
threshold giving 10 alerted hours per month in training (20 and 40 as variants). PF solves
the same problems with the realized peaks and real-time prices.

Contracts: fixed-price hedge (energy carries no marginal price; v is net of the contract
price) and full real-time exposure at the hub average (decisions with day-ahead prices).
Rate: 2026 postage stamp for both rules. Envelopes: the value-of-computing range endpoints of
each archetype and the deadline grid of A3.
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpflex.decide.information import build_information
from cpflex.decide.simulate import (
    Archetype,
    RuleInfo,
    analysis_axis,
    facility_demand,
    month_ledgers,
    run_deferral,
    run_lost,
)
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.provenance import write_sidecar

YEARS = range(2015, 2027)
TEST_YEARS = range(2018, 2027)
TRAIN_START = pd.Timestamp("2015-01-01")
RATE_2026 = 75_527.27
RULES = {"4CP": ("ercot_4cp.yaml", 1, 4), "12CP": ("ercot_12cp_2026.yaml", 2, 12)}
MODEL = "M2iso"
BUDGETS = (5, 10, 20, 40)
SEED = 58008


ARCHETYPES = [
    Archetype(
        "A0", "flat", "NCENT", 1.20, 0.010, 0.30, 0.95, 0.00, 0, 1.0, 0.0, 0.0, (0, 0), "none"
    ),
    Archetype(
        "A1",
        "diurnal_mid",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.10,
        0,
        1.0,
        0.0,
        5_000.0,
        (1_000.0, 20_000.0),
        "my",
    ),
    Archetype(
        "A2",
        "on_off",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.80,
        72,
        1.05,
        20.0,
        1_000.0,
        (200.0, 5_000.0),
        "rh",
    ),
    Archetype(
        "A3-6h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        6,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A3-24h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        24,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A3-72h",
        "diurnal_high",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.60,
        72,
        1.0,
        5.0,
        500.0,
        (100.0, 2_000.0),
        "rh",
    ),
    Archetype(
        "A4",
        "flat",
        "FWEST",
        1.10,
        0.005,
        0.05,
        0.95,
        0.95,
        0,
        1.0,
        0.0,
        100.0,
        (20.0, 150.0),
        "my",
    ),
    Archetype(
        "A5",
        "weekly",
        "NCENT",
        1.20,
        0.010,
        0.30,
        0.90,
        0.30,
        0,
        1.0,
        0.0,
        1_000.0,
        (200.0, 2_000.0),
        "th",
    ),
]
ARCHETYPES += [
    replace(ARCHETYPES[-1], name=f"A5-b{b}", alert_budget=b) for b in (20, 40)
]  # the mixed site with looser alert budgets


def axis() -> pd.DatetimeIndex:
    return analysis_axis(TEST_YEARS.start, "2026-12-01")


_CTX: dict = {}


def _task(t: tuple) -> list[dict]:
    ai, v_label, v, rname, contract, perfect = t
    arch = ARCHETYPES[ai]
    info = _CTX["infos"][rname]
    l0 = _CTX["l0"][arch.name]
    exposed = contract == "exposed"
    runner = run_deferral if arch.policy == "rh" else run_lost
    x, y, z, solves = runner(arch, info, l0, exposed, perfect, v)
    rows = [
        {
            "archetype": arch.name,
            "v_case": v_label,
            "v": v,
            "rule": rname,
            "contract": contract,
            "information": "PF" if perfect else "public",
            "solves": solves,
            **rec,
        }
        for rec in month_ledgers(arch, info, l0, x, y, z, exposed, v)
    ]
    print(
        arch.name,
        v_label,
        rname,
        contract,
        "PF" if perfect else "public",
        "solves",
        solves,
        flush=True,
    )
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    paths = {
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "rt": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "dam": root / "data/interim/ercot/dam_hub_prices_hourly.parquet",
        "weather": root / "data/interim/noaa/zone_temperature_hourly.parquet",
    }
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(pd.read_parquet(paths["fuel_mix"]), eia))
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    rules = {
        rname: (cpalloc.load_cp(root / "specs/rules" / spec), k)
        for rname, (spec, k, _) in RULES.items()
    }
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = axis()
    infos = {
        rname: RuleInfo(
            rname,
            k,
            n,
            ax,
            windows[rname],
            staged,
            dam,
            rt,
            RATE_2026,
            MODEL,
            BUDGETS,
            TEST_YEARS,
        )
        for rname, (_, k, n) in RULES.items()
    }
    _CTX["infos"] = infos
    _CTX["l0"] = {a.name: facility_demand(a, ax, weather, SEED) for a in ARCHETYPES}
    tasks = []
    for ai, arch in enumerate(ARCHETYPES):
        for v_label, v in (
            ("central", arch.v),
            ("low", arch.v_range[0]),
            ("high", arch.v_range[1]),
        ):
            if v_label != "central" and (arch.policy == "none" or arch.name.startswith("A3")):
                continue  # no v dependence (A0) or rare abandonment with ample headroom (A3)
            for rname in RULES:
                for contract in ("hedged", "exposed"):
                    if v_label != "central" and contract == "exposed":
                        continue
                    for perfect in (False, True):
                        tasks.append((ai, v_label, v, rname, contract, perfect))
    # longest tasks first so the two workers finish together
    tasks.sort(key=lambda t: (ARCHETYPES[t[0]].policy != "rh", t[5], t[4] != "exposed"))
    with mp.get_context("fork").Pool(2) as pool:
        runs = [row for rows in pool.imap_unordered(_task, tasks) for row in rows]
    months = pd.DataFrame(runs)  # rows arrive in completion order; sort for stable output
    months = months.sort_values(
        ["archetype", "v_case", "rule", "contract", "information", "year", "month"]
    ).reset_index(drop=True)
    keys = ["archetype", "v_case", "v", "rule", "contract", "information"]
    annual = (
        months.groupby([*keys, "year"])
        .agg(
            net=("net", "sum"),
            transmission_savings=("transmission_savings", "sum"),
            energy_savings=("energy_savings", "sum"),
            deferral_cost=("deferral_cost", "sum"),
            lost_value=("lost_value", "sum"),
            deferred_mwh=("deferred_mwh", "sum"),
            rebound_mwh=("rebound_mwh", "sum"),
            lost_mwh=("lost_mwh", "sum"),
            reduction=("determinant_reduction_mw", "sum"),
            charge_base=("charge_base", "sum"),
        )
        .reset_index()
    )
    annual["charge_with_response"] = annual["charge_base"] - annual["transmission_savings"]
    pf = months[months["information"] == "PF"].set_index([*keys[:-1], "year", "month"])
    pf = pf.sort_index()
    pub = months[months["information"] == "public"].set_index([*keys[:-1], "year", "month"])
    pub_red = pub["determinant_reduction_mw"].reindex(pf.index)
    pf_red = pf["determinant_reduction_mw"]
    cap = (pub_red >= 0.99 * pf_red) & pf["has_peak"] & (pf_red > 0)
    captured = cap.groupby(level=[0, 1, 2, 3, 4]).agg(["sum", "size"])
    peaks = pf["has_peak"].groupby(level=[0, 1, 2, 3, 4]).sum()

    def q(s: pd.Series, p: float) -> float:
        return float(s.quantile(p))

    table = []
    for key, g in annual.groupby(keys):
        rec = dict(zip(keys, key, strict=True))
        rec["years"] = int(g["year"].nunique())
        for col in (
            "net",
            "transmission_savings",
            "energy_savings",
            "deferral_cost",
            "lost_value",
            "deferred_mwh",
            "rebound_mwh",
            "lost_mwh",
            "charge_base",
            "charge_with_response",
        ):
            rec[f"{col}_median"] = q(g[col], 0.5)
            rec[f"{col}_q25"] = q(g[col], 0.25)
            rec[f"{col}_q75"] = q(g[col], 0.75)
        lost = g["lost_mwh"].sum()
        arch = next(a for a in ARCHETYPES if a.name == rec["archetype"])
        rec["v_star"] = (
            float((g["transmission_savings"].sum() + g["energy_savings"].sum()) / lost)
            if lost > 0 and arch.deadline_h == 0
            else float("nan")
        )
        deferred = g["deferred_mwh"].sum()
        rec["net_per_deferred_mwh"] = float(g["net"].sum() / deferred) if deferred else np.nan
        red = g["reduction"].sum() / (4 if rec["rule"] == "4CP" else 12)
        rec["H"] = float(g["deferred_mwh"].sum() / red) if red > 0 else float("nan")
        ck = tuple(key[:-1])
        if key[-1] == "public" and ck in captured.index:
            rec["peaks_captured"] = int(captured.loc[ck, "sum"])
            rec["peaks"] = int(peaks.loc[ck])
        table.append(rec)
    s9 = pd.DataFrame(table)
    out = root / "results/e08"
    out.mkdir(parents=True, exist_ok=True)
    p9 = out / "table_s9.csv"
    pa = out / "annual_values.csv"
    pm = out / "month_values.csv"
    s9.to_csv(p9, index=False, float_format="%.4f")
    annual.to_csv(pa, index=False, float_format="%.4f")
    months.to_csv(pm, index=False, float_format="%.5f")
    central = s9[s9["v_case"] == "central"]
    tot = (
        annual[annual["v_case"] == "central"]
        .pivot_table(
            index=["archetype", "rule", "contract"],
            columns="information",
            values="net",
            aggfunc="sum",
        )
        .reset_index()
    )
    results = {
        "net_median_central": {
            f"{r.archetype}/{r.rule}/{r.contract}/{r.information}": float(r.net_median)
            for r in central.itertuples()
        },
        "share_of_pf_central": {
            f"{r.archetype}/{r.rule}/{r.contract}": (float(r.public / r.PF) if r.PF > 0 else None)
            for r in tot.itertuples()
        },
        "notes": [
            "Archetype parameters are scenario constructions spanning Component D's ranges, "
            "not estimates of any facility.",
            "Under the fixed-price hedge energy carries no marginal price, so v is net of the "
            "contract energy price and rebound energy is not charged.",
            "Rebound is limited to contracted demand; covered loads (LLMBD) are analyzed in "
            "E05 and E10.",
            "Information is public and identical across archetypes; operators with better "
            "forecasts or intraday updating could capture more.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E08",
        config={
            "archetypes": [asdict(a) for a in ARCHETYPES],
            "test_years": list(TEST_YEARS),
            "model": MODEL,
            "alert_rule": "M1 day-of score, budgets as in the archetype table",
            "status": {"A5-b20": "exploratory", "A5-b40": "exploratory", "other": "primary"},
            "rate_2026": RATE_2026,
            "seed": SEED,
        },
        inputs=list(paths.values()),
        outputs=[p9, pa, pm],
        results=results,
    )
    cols = [
        "archetype",
        "rule",
        "contract",
        "information",
        "net_median",
        "net_q25",
        "net_q75",
        "deferred_mwh_median",
        "rebound_mwh_median",
        "lost_mwh_median",
        "v_star",
        "H",
        "peaks_captured",
        "peaks",
    ]
    print(central[cols].round(1).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
