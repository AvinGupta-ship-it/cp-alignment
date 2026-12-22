"""E07: information attainability alpha (H3).

For an interruptible load (archetype A4: instant curtailment, no backlog, fixed depth) that
is not covered by the minimum bill, alpha_r(v) is the realized net value of the best feasible
public-information policy divided by the perfect-foresight net value under the same
constraints, for rule r in {4CP, 12CP} and value of computing v. With a flat load and a fixed
depth, alpha does not depend on the depth or on the facility size.

Information. Two decision times per operating day D, as in Component C: at 15:00 on D-1 for
the intervals of D before 09:00, and at 09:00 on D for the rest of D. Hour-level
probabilities that the month's peak window starts in each hour come from the rolling fits of
E06 (test years 2018-2026, EIA-930 forecasts; 2025-2026 with ERCOT forecasts as a
sensitivity) and are spread over intervals by ``cpflex.decide.interval_peak_probability``
spreading each hour's probability evenly over its intervals. An exploratory variant weights
the spread by the start minutes of month peaks in the training years (by rule and month class,
add-one-half smoothing), since peak timing within the hour is public history and far from
even (most 4CP intervals start at :45, most summer 12CP windows at :30).

Candidate policies. MY-<model>: the P6 rule on expected incentive densities for M0, M2 and M2
recalibrated (raw M2 where no recalibration data exist). TH-<model>-<b>: curtail every hour
alerted on the day-of decision by the M1 or M2 score at a threshold giving b alerted hours per
month in training. The best feasible policy for a test year is the candidate with the highest
summed realized value over earlier test years; the first test year uses MY-M2iso.

Contracts. Primary: fixed-price hedge (no short-run energy exposure), so value is transmission
savings minus v times curtailed energy. Secondary: full real-time exposure at the hub average
(decisions use day-ahead prices, outcomes realized real-time prices).

Rates. Primary: the 2026 postage stamp for both rules, so alpha differs only through
information. Secondary: the 12CP rate scaled by the median revenue-neutral ratio of E04.

Months. Both rules are evaluated over the same calendar months. Under 4CP the months outside
June-September carry no peak, so they add value only through energy prices in the exposed
contract, where they must be counted for both rules alike.

Uncertainty and decision. Paired block bootstrap: for each test year, the four summer months
and the eight other months are resampled with replacement within their group, and both rules
use the same draws. H3 is supported if the 90 % interval of
alpha_12 - alpha_4 lies below -0.05 for at least two of v in {100, 1000, 5000} USD/MWh and
contradicted if it lies above 0 for at least two (primary configuration).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpflex.decide import (
    evaluate,
    incentive_density,
    interval_peak_probability,
    month_intervals,
    myopic,
    perfect_foresight,
)
from cpflex.decide.information import (
    DAY_OF_HOUR,
    alert_intervals,
    build_information,
    combine,
    month_peak_masks,
    slot_weights,
)
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.forecast.daily import DAY_AHEAD, DAY_OF, MONTH_CLASS
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
YEARS = range(2015, 2027)
RATE_2026 = 75_527.27  # USD per MW-year, 2026 postage stamp (component A)
V_GRID = (100.0, 1_000.0, 5_000.0)
BUDGETS = (5, 10, 20, 40)
N_BOOT = 2000
SEED = 58007
CONFIGS = {
    "eia930_full": ("eia930", pd.Timestamp("2015-01-01"), range(2018, 2027)),
    "eia930_matched": ("eia930", pd.Timestamp("2023-12-12"), range(2025, 2027)),
    "ercot_matched": ("ercot", pd.Timestamp("2023-12-12"), range(2025, 2027)),
}
# (rates, within-hour slot weights) per configuration; the first entry of eia930_full with
# the hedged contract is the confirmatory analysis of H3
VARIANTS = {
    "eia930_full": [("common", "even"), ("revenue_neutral", "even"), ("common", "learned")],
    "eia930_matched": [("common", "even")],
    "ercot_matched": [("common", "even")],
}


def status(config: str, rates: str, slots: str, contract: str) -> str:
    """Analyses added or changed after the first full-configuration run are exploratory
    (EXPERIMENTS.md §1, CHANGELOG.md)."""
    if config == "eia930_matched" or slots == "learned" or contract == "exposed":
        return "exploratory"
    if config == "eia930_full" and rates == "common":
        return "confirmatory"
    return "sensitivity"


RULES = {"4CP": ("ercot_4cp.yaml", 1, 4), "12CP": ("ercot_12cp_2026.yaml", 2, 12)}
FIRST_YEAR_POLICY = "MY-M2iso"
MY_MODELS = ("M0", "M2", "M2iso")


def simulate(
    rule_name, k, n_peaks, masks, months, windows, staged_ah, staged_of, rt, dam, rates, slot_mode
):
    """Month-level ledgers for every candidate policy, v and contract over ``months``.
    Months without a peak under the rule (4CP outside June-September) have an empty mask."""
    rows = []
    for y, m in months:
        if y not in staged_of or y not in staged_ah:
            continue
        if (y, m) in masks:
            starts, peak = masks[(y, m)]
        elif windows["month"].eq(m).any():
            continue  # a rule month that is incomplete
        else:
            starts = month_intervals(y, m)
            peak = np.zeros(len(starts), dtype=bool)
        ah, of = staged_ah[y], staged_of[y]
        local = starts.tz_convert(TZ)
        if slot_mode == "learned":
            table = slot_weights(windows, y)[MONTH_CLASS[m]]
            weight = table[local.minute.to_numpy() // 15]
        else:
            weight = None
        probs = {
            f"MY-{mdl}": interval_peak_probability(
                starts, combine(ah.frames[mdl], of.frames[mdl]), k, weight
            )
            for mdl in MY_MODELS
        }
        th = {name: alert_intervals(starts, a) for name, a in of.alerts.items()}
        p_rt = rt.reindex(starts).to_numpy()
        p_da = dam.reindex(starts.floor("h")).to_numpy()
        priced = bool(np.isfinite(p_rt).all() and np.isfinite(p_da).all())
        rate = rates[rule_name]
        for contract in ("hedged", "exposed"):
            if contract == "exposed" and not priced:
                continue
            pr_real = p_rt if contract == "exposed" else None
            pr_dec = p_da if contract == "exposed" else None
            for v in V_GRID:
                x_pf = perfect_foresight(peak, rate, n_peaks, k, v, pr_real)
                led = {"PF": evaluate(x_pf, peak, rate, n_peaks, k, v, pr_real)}
                for name, p in probs.items():
                    x = myopic(incentive_density(p, rate, n_peaks, k), v, pr_dec)
                    led[name] = evaluate(x, peak, rate, n_peaks, k, v, pr_real)
                for name, mask in th.items():
                    led[name] = evaluate(mask.astype(float), peak, rate, n_peaks, k, v, pr_real)
                for name, lg in led.items():
                    rows.append(
                        {
                            "rule": rule_name,
                            "contract": contract,
                            "v": v,
                            "year": y,
                            "month": m,
                            "month_class": MONTH_CLASS[m],
                            "policy": name,
                            "net": lg.net,
                            "transmission": lg.transmission_savings,
                            "energy": lg.energy_savings,
                            "compute_cost": lg.compute_cost,
                            "curtailed_mwh": lg.curtailed_mwh,
                            "reduction": lg.determinant_reduction_mw,
                        }
                    )
    return pd.DataFrame(rows)


def select_policies(ledgers: pd.DataFrame) -> pd.DataFrame:
    """Rolling selection: for each (rule, contract, v) and test year, the candidate with the
    highest summed net value over earlier test years."""
    out = []
    cand = ledgers[ledgers["policy"] != "PF"]
    for _, g in cand.groupby(["rule", "contract", "v"]):
        annual = g.pivot_table(index="policy", columns="year", values="net", aggfunc="sum")
        years = sorted(annual.columns)
        for i, y in enumerate(years):
            prior = annual[years[:i]].sum(axis=1)
            chosen = FIRST_YEAR_POLICY if i == 0 else str(prior.idxmax())
            sel = g[(g["year"] == y) & (g["policy"] == chosen)].copy()
            sel["selected"] = chosen
            out.append(sel)
    best = pd.concat(out)
    best["policy"] = "BEST"
    return best


def month_table(ledgers: pd.DataFrame, best: pd.DataFrame) -> pd.DataFrame:
    """One row per (rule, contract, v, year, month) with selected-policy and PF values."""
    keys = ["rule", "contract", "v", "year", "month", "month_class"]
    pf = ledgers[ledgers["policy"] == "PF"].set_index(keys)
    b = best.set_index(keys)
    t = pd.DataFrame(
        {
            "net_best": b["net"],
            "selected": b["selected"],
            "curtailed_best": b["curtailed_mwh"],
            "reduction_best": b["reduction"],
            "net_pf": pf["net"],
            "curtailed_pf": pf["curtailed_mwh"],
            "reduction_pf": pf["reduction"],
        }
    ).reset_index()
    return t


def alpha(t: pd.DataFrame) -> float:
    den = t["net_pf"].sum()
    return float(t["net_best"].sum() / den) if den > 0 else float("nan")


def bootstrap(t: pd.DataFrame, rng) -> dict:
    """Paired bootstrap of alpha_4, alpha_12 and their difference, plus alpha_12 by class.
    Both rules cover the same months; summer and other months are resampled within each
    year."""
    four = t[t["rule"] == "4CP"].set_index(["year", "month"]).sort_index()
    twelve = t[t["rule"] == "12CP"].set_index(["year", "month"]).sort_index()
    common = four.index.intersection(twelve.index)
    four, twelve = four.loc[common], twelve.loc[common]
    years = sorted(set(common.get_level_values(0)))
    pos = {key: i for i, key in enumerate(common)}
    groups = []
    for y in years:
        ms = [m for (yy, m) in common if yy == y]
        groups.append([pos[(y, m)] for m in ms if m in (6, 7, 8, 9)])
        groups.append([pos[(y, m)] for m in ms if m not in (6, 7, 8, 9)])
    groups = [g for g in groups if g]
    a4n, a4d = four["net_best"].to_numpy(), four["net_pf"].to_numpy()
    a12n, a12d = twelve["net_best"].to_numpy(), twelve["net_pf"].to_numpy()
    cls = twelve["month_class"].to_numpy()
    stats: dict[str, list[float]] = {
        k: []
        for k in (
            "alpha_4",
            "alpha_12",
            "delta",
            "alpha_12_summer",
            "alpha_12_winter",
            "alpha_12_shoulder",
        )
    }
    for _ in range(N_BOOT):
        ix = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        al4 = a4n[ix].sum() / a4d[ix].sum()
        al12 = a12n[ix].sum() / a12d[ix].sum()
        stats["alpha_4"].append(al4)
        stats["alpha_12"].append(al12)
        stats["delta"].append(al12 - al4)
        for c in ("summer", "winter", "shoulder"):
            sc = ix[cls[ix] == c]
            den = a12d[sc].sum()
            stats[f"alpha_12_{c}"].append(a12n[sc].sum() / den if den > 0 else np.nan)
    return {
        k: [float(np.nanquantile(v, 0.05)), float(np.nanquantile(v, 0.95))]
        for k, v in stats.items()
    }


def summarize(t: pd.DataFrame, rng) -> list[dict]:
    rows = []
    for (contract, v), g in t.groupby(["contract", "v"]):
        g4, g12 = g[g["rule"] == "4CP"], g[g["rule"] == "12CP"]
        ci = bootstrap(g, rng)
        rec = {
            "contract": contract,
            "v": v,
            "months_4cp": len(g4),
            "months_12cp": len(g12),
            "alpha_4": alpha(g4),
            "alpha_12": alpha(g12),
            "delta": alpha(g12) - alpha(g4),
        }
        for c in ("summer", "winter", "shoulder"):
            rec[f"alpha_12_{c}"] = alpha(g12[g12["month_class"] == c])
        for key, (lo, hi) in ci.items():
            rec[f"{key}_lo90"], rec[f"{key}_hi90"] = lo, hi
        for r, gr in (("4", g4), ("12", g12)):
            rec[f"pf_value_per_mw_yr_{r}"] = gr["net_pf"].sum() / gr["year"].nunique()
            rec[f"best_value_per_mw_yr_{r}"] = gr["net_best"].sum() / gr["year"].nunique()
            red = gr["reduction_best"].sum()
            n_peaks = 4 if r == "4" else 12
            rec[f"H_best_{r}"] = gr["curtailed_best"].sum() / (red / n_peaks) if red else np.nan
            rec[f"H_pf_{r}"] = gr["curtailed_pf"].sum() / (gr["reduction_pf"].sum() / n_peaks)
            rec[f"determinant_captured_{r}"] = red / gr["reduction_pf"].sum()
        rows.append(rec)
    return rows


def h3_decision(summary: list[dict], contract: str = "hedged") -> dict:
    hedged = [r for r in summary if r["contract"] == contract]
    below = sum(r["delta_hi90"] < -0.05 for r in hedged)
    above = sum(r["delta_lo90"] > 0 for r in hedged)
    verdict = "supported" if below >= 2 else "contradicted" if above >= 2 else "inconclusive"
    return {
        "verdict": verdict,
        "v_with_interval_below_minus_0.05": below,
        "v_with_interval_above_0": above,
        "intervals": {r["v"]: [r["delta_lo90"], r["delta_hi90"]] for r in hedged},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    paths = {
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "forecast": root / "data/interim/ercot/seven_day_forecast_in_use.parquet",
        "rt": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "dam": root / "data/interim/ercot/dam_hub_prices_hourly.parquet",
        "e04": root / "results/e04/summary.json",
    }
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(pd.read_parquet(paths["fuel_mix"]), eia))
    ercot_fc = pd.read_parquet(paths["forecast"])
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    rho = json.loads(paths["e04"].read_text())["results"]["h1b"]["median_rho_R"]
    rate_sets = {
        "common": {"4CP": RATE_2026, "12CP": RATE_2026},
        "revenue_neutral": {"4CP": RATE_2026, "12CP": RATE_2026 * rho},
    }
    rng = np.random.default_rng(SEED)
    all_months, summary_rows, candidates, selections = [], [], [], []
    for cname, (source, train_start, test_years) in CONFIGS.items():
        rules = {
            rname: (cpalloc.load_cp(root / "specs/rules" / spec), k)
            for rname, (spec, k, _) in RULES.items()
        }
        windows, staged = build_information(
            demand,
            eia,
            rules,
            YEARS,
            test_years,
            train_start,
            BUDGETS,
            ercot_forecast=ercot_fc if source == "ercot" else None,
        )
        masks = {r: month_peak_masks(windows[r], RULES[r][1]) for r in RULES}
        months = sorted(masks["12CP"])
        for rset, slot_mode in VARIANTS[cname]:
            ledgers = pd.concat(
                [
                    simulate(
                        rname,
                        k,
                        n,
                        masks[rname],
                        months,
                        windows[rname],
                        staged[(rname, DAY_AHEAD.name)],
                        staged[(rname, DAY_OF.name)],
                        rt,
                        dam,
                        rate_sets[rset],
                        slot_mode,
                    )
                    for rname, (_, k, n) in RULES.items()
                ]
            )
            best = select_policies(ledgers)
            t = month_table(ledgers, best).assign(config=cname, rates=rset, slots=slot_mode)
            all_months.append(t)
            keys = ["rule", "contract", "v"]
            pf_tot = ledgers[ledgers["policy"] == "PF"].groupby(keys)["net"].sum()
            cand = (
                ledgers[ledgers["policy"] != "PF"]
                .groupby([*keys, "policy"])["net"]
                .sum()
                .reset_index()
                .merge(pf_tot.rename("net_pf").reset_index(), on=keys)
            )
            cand["alpha"] = cand["net"] / cand["net_pf"]
            for rec in summarize(t, rng):
                summary_rows.append(
                    {
                        "config": cname,
                        "rates": rset,
                        "slots": slot_mode,
                        "status": status(cname, rset, slot_mode, rec["contract"]),
                        **rec,
                    }
                )
            if (rset, slot_mode) == VARIANTS[cname][0]:
                candidates.append(cand.assign(config=cname))
                selections.append(
                    best.groupby(["rule", "contract", "v", "year"])["selected"]
                    .first()
                    .reset_index()
                    .assign(config=cname)
                )
    months = pd.concat(all_months)
    summary = pd.DataFrame(summary_rows)
    out = root / "results/e07"
    out.mkdir(parents=True, exist_ok=True)
    p8 = out / "table_s8.csv"
    pm = out / "month_values.csv"
    pc = out / "candidate_alpha.csv"
    ps = out / "policy_selection.csv"
    summary.to_csv(p8, index=False, float_format="%.6f")
    months.to_csv(pm, index=False, float_format="%.4f")
    pd.concat(candidates).to_csv(pc, index=False, float_format="%.6f")
    pd.concat(selections).to_csv(ps, index=False)
    primary = [
        r
        for r in summary_rows
        if r["config"] == "eia930_full" and (r["rates"], r["slots"]) == VARIANTS["eia930_full"][0]
    ]
    results = {
        "h3": h3_decision(primary),
        "h3_exposed_contract_exploratory": h3_decision(primary, "exposed"),
        "primary": [
            {
                key: r[key]
                for key in (
                    "contract",
                    "v",
                    "alpha_4",
                    "alpha_4_lo90",
                    "alpha_4_hi90",
                    "alpha_12",
                    "alpha_12_lo90",
                    "alpha_12_hi90",
                    "delta",
                    "delta_lo90",
                    "delta_hi90",
                    "alpha_12_summer",
                    "alpha_12_winter",
                    "alpha_12_shoulder",
                    "H_best_4",
                    "H_best_12",
                )
            }
            for r in primary
        ],
        "rho_revenue_neutral": rho,
        "notes": [
            "alpha is a lower bound on attainability for operators with better forecasts than "
            "the public-information models.",
            "Policies decide twice a day (15:00 on the previous day, 09:00 on the day) and do "
            "not update within the day on observed demand.",
            "Real-time and day-ahead prices are hub averages; a load settled at a load zone or "
            "node faces different prices.",
            "The data end on 20 December 2026, so December 2026 is not evaluated.",
            "The confirmatory analysis uses the fixed-price hedge; under full real-time "
            "exposure (EXPERIMENTS.md default contract) energy arbitrage, identical under both "
            "rules, enters numerator and denominator of alpha, and that analysis is reported "
            "as exploratory.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E07",
        config={
            "v_grid": list(V_GRID),
            "budgets": list(BUDGETS),
            "rate_2026": RATE_2026,
            "first_year_policy": FIRST_YEAR_POLICY,
            "n_boot": N_BOOT,
            "seed": SEED,
            "configs": {
                c: {"source": s, "train_start": str(ts.date()), "test_years": list(ty)}
                for c, (s, ts, ty) in CONFIGS.items()
            },
            "decision_split_hour": DAY_OF_HOUR,
            "variants": {c: [list(x) for x in v] for c, v in VARIANTS.items()},
        },
        inputs=list(paths.values()),
        outputs=[p8, pm, pc, ps],
        results=results,
    )
    cols = [
        "config",
        "rates",
        "slots",
        "status",
        "contract",
        "v",
        "alpha_4",
        "alpha_12",
        "delta",
        "delta_lo90",
        "delta_hi90",
        "alpha_12_summer",
        "alpha_12_winter",
        "alpha_12_shoulder",
        "H_best_4",
        "H_best_12",
    ]
    print(summary[cols].round(3).to_string(index=False))
    print(json.dumps(results["h3"], indent=1))
    print(json.dumps(results["h3_exposed_contract_exploratory"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
