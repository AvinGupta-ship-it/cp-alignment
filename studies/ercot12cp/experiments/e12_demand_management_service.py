"""E12: large-load demand management service scenario (labeled hypothetical).

PURA §39.170(b) requires ERCOT to procure demand reductions competitively from loads of at
least 75 MW with at least 24 hours' notice and excludes loads that curtail in response to
wholesale prices. The implementing rule (proposed 16 TAC §25.521, Project No. 58482) was not
adopted as of this analysis, so every product parameter here is hypothetical.

Product. A participant commits its flexible share of the facility's peak for obligation months
(June-September and December-February) and is paid an availability price per MW-month. ERCOT
deploys it N times a year (N = 2, 6, 12) for four hours on the days of highest net load (demand
minus wind and solar) in those months, at the day's four highest net-load clock hours, with
at least 24 hours' notice. Targeting uses realized net load, which treats ERCOT's day-ahead
ranking as accurate (favourable to alignment).

Exclusivity. The participant forgoes price-responsive curtailment (fixed-price energy
contract, decisions without wholesale prices). Two readings for coincident-peak response:
  allowed      12CP response continues (it is a transmission charge, not a wholesale price);
  excluded     no discretionary curtailment besides deployments.

Comparison. For E08's archetypes (central parameters, facility profiles and public
information), the break-even availability price is the payment per MW-month of committed
capacity that makes participation as valuable as the best non-participating alternative:
coincident-peak response under the fixed-price contract or under real-time exposure (where
the load also curtails for prices) for existing loads; doing nothing or price response only
for covered new interconnections, billed under the minimum bill (P2). Value per MW of
contracted demand, test years 2018-2026, 2026 postage-stamp rate.

Price sensitivity (large D, sensitivity only). The mean real-time hub price by net-load bin
(finer in the top percentile, made non-decreasing) is fitted on 2018-2026 and used to estimate
how much D GW of deployed reduction would lower prices during deployment hours.
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED

import cpalloc
from cpflex.decide.information import build_information
from cpflex.decide.simulate import (
    RuleInfo,
    analysis_axis,
    facility_demand,
    run_deferral,
    run_lost,
)
from cpflex.decide.workload import deferral_ledger
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
OBLIGATION_MONTHS = (6, 7, 8, 9, 12, 1, 2)
EVENTS = (2, 6, 12)
EVENT_H = 4
PERIODS = range(2019, 2027)
FLOOR = 0.85
D_GW = (1.0, 5.0, 10.0)
PAYMENTS = (0.0, 1_000.0, 2_500.0, 5_000.0, 10_000.0)
ARCHS = ("A1", "A2", "A3-24h", "A4", "A5")

_CTX: dict = {}


def deployment_mask(ax: pd.DatetimeIndex, net: pd.Series, n_events: int) -> np.ndarray:
    """Four-hour deployments on the n highest net-load days per billing year (October-
    September) in obligation months, at each day's highest four consecutive clock hours."""
    hourly = net.reindex(ax).groupby(ax.floor("h")).mean()
    hl = hourly.index.tz_convert(TZ)
    frame = pd.DataFrame(
        {
            "net": hourly.to_numpy(),
            "day": hl.tz_localize(None).normalize(),
            "year": hl.year + (hl.month >= 10),
            "month": hl.month,
        },
        index=hourly.index,
    )
    frame = frame[frame["month"].isin(OBLIGATION_MONTHS)]
    roll = frame.groupby("day")["net"].transform(
        lambda s: s.rolling(EVENT_H, min_periods=EVENT_H).mean()
    )
    frame["win"] = roll
    best = frame.dropna(subset=["win"]).sort_values("win", ascending=False)
    best = best.drop_duplicates("day")
    chosen = best.groupby("year").head(n_events)
    mask = np.zeros(len(ax), dtype=bool)
    for end_hour in chosen.index:  # the rolling window ends at this hour
        lo = end_hour - pd.Timedelta(hours=EVENT_H - 1)
        hi = end_hour + pd.Timedelta(hours=1)
        mask |= (ax >= lo) & (ax < hi)
    return mask


def period_slices(ax: pd.DatetimeIndex) -> dict[int, tuple[int, int]]:
    out = {}
    for y in PERIODS:
        lo = pd.Timestamp(f"{y - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{y}-10-01").tz_localize(TZ).tz_convert("UTC")
        if lo >= ax[0] and hi <= ax[-1]:
            out[y] = (int(ax.searchsorted(lo)), int(ax.searchsorted(hi)))
    return out


def baseline_peak_cap(l0: np.ndarray, ax: pd.DatetimeIndex) -> np.ndarray:
    local = ax.tz_convert(TZ)
    period = local.year.to_numpy() + (local.month.to_numpy() >= 10)
    ncp0 = pd.Series(l0).groupby(period).transform("max").to_numpy()
    return np.maximum(ncp0 - l0, 0.0)


def value(arch, info: RuleInfo, l0, x, y, z, exposed: bool, covered: bool) -> dict:
    """Value per MW of contracted demand by billing year October-September 2019-2026 (both
    statuses) and in total."""
    rt = np.nan_to_num(info.rt)
    per = []
    for p, (i0, i1) in _CTX["periods"].items():
        rec = {
            "period": p,
            "energy": float(((x - y)[i0:i1] * rt[i0:i1]).sum() * 0.25) if exposed else 0.0,
            "deferral_cost": arch.defer_cost * float(x[i0:i1].sum() * 0.25),
            "lost_value": arch.v * float(z[i0:i1].sum() * 0.25),
            "deferred_mwh": float(x[i0:i1].sum() * 0.25),
            "lost_mwh": float(z[i0:i1].sum() * 0.25),
            "transmission": 0.0,
        }
        if covered:
            m = info.peak[i0:i1]
            n_win = m.sum() / 2
            load = (l0 - x + y)[i0:i1]
            d12_0 = l0[i0:i1][m].sum() / 2 / n_win
            d12 = load[m].sum() / 2 / n_win
            det0 = max(FLOOR, float(l0[i0:i1].max()), d12_0)
            det = max(FLOOR, float(load.max()), d12)
            rec["transmission"] = RATE_2026 * (det0 - det)
        else:
            for j0, j1 in info.month_slices.values():
                if j0 >= i0 and j1 <= i1:
                    led = deferral_ledger(
                        x[j0:j1],
                        y[j0:j1],
                        z[j0:j1],
                        info.peak[j0:j1],
                        RATE_2026,
                        info.n,
                        info.k,
                        arch.v,
                        arch.defer_cost,
                    )
                    rec["transmission"] += led.transmission_savings
        rec["net"] = rec["transmission"] + rec["energy"] - rec["deferral_cost"] - rec["lost_value"]
        per.append(rec)
    tot = {k: float(sum(r[k] for r in per)) for k in per[0] if k != "period"}
    tot["per_period_net"] = {r["period"]: r["net"] for r in per}
    return tot


def _task(t: tuple) -> dict:
    role, aname, status, n_events, reading, contract = t
    arch = _CTX["arch"][aname]
    info = _CTX["info"]
    l0 = _CTX["l0"][aname]
    covered = status == "covered"
    exposed = contract == "exposed"
    cap = _CTX["aware"][aname] if covered else None
    chase = (not covered) and (role == "alternative" or reading == "allowed")
    forced = _CTX["deploy"][n_events] if role == "participant" else None
    if arch.policy == "th" and not chase:
        arch = replace(arch, policy="my")  # without the alert rule: price response only
    if arch.policy == "rh":
        x, y, z, _ = run_deferral(arch, info, l0, exposed, False, arch.v, chase, cap, forced)
    else:
        if chase or (exposed and role == "alternative"):
            x, y, z, _ = run_lost(arch, info, l0, exposed, False, arch.v, chase)
        else:
            x = np.zeros(len(l0))
            y, z = np.zeros(len(l0)), np.zeros(len(l0))
        if forced is not None:
            x = np.maximum(x, arch.flex_share * l0 * forced)
            z = x.copy()
    rec = value(arch, info, l0, x, y, z, exposed, covered)
    if role == "participant":
        dep = arch.flex_share * l0 * forced
        pk = info.peak & np.isin(info.ax.tz_convert(TZ).month, OBLIGATION_MONTHS)
        windows = pk.sum() / 2
        both = forced & info.peak
        rec["windows_in_obligation_months"] = float(windows)
        rec["windows_covered_by_deployments"] = float(
            sum(1 for i in np.flatnonzero(pk & np.r_[True, ~pk[:-1]]) if both[i] and both[i + 1])
        )
        rec["deployed_mwh"] = float(dep.sum() * 0.25)
    print(role, aname, status, n_events, reading, contract, flush=True)
    return {
        "key": {
            "role": role,
            "archetype": aname,
            "status": status,
            "events": n_events,
            "reading": reading,
            "contract": contract,
        },
        **rec,
    }


def price_sensitivity(net: pd.Series, rt: pd.Series, deploy: np.ndarray, ax) -> list[dict]:
    both = pd.DataFrame(
        {"net": net.reindex(ax).to_numpy(), "p": rt.reindex(ax).to_numpy()}, index=ax
    ).dropna()
    qs = np.unique(np.r_[np.linspace(0, 0.99, 100), np.linspace(0.99, 1.0, 21)])
    edges = np.quantile(both["net"], qs)
    bins = np.clip(np.searchsorted(edges, both["net"], side="right") - 1, 0, len(edges) - 2)
    med = both.groupby(bins).agg(net=("net", "median"), p=("p", "mean"))
    med["p"] = np.maximum.accumulate(med["p"].to_numpy())  # non-decreasing in net load
    centers, prices = med["net"].to_numpy(), med["p"].to_numpy()
    ev = pd.Series(deploy, index=ax).reindex(both.index).fillna(False).to_numpy(dtype=bool)
    base = np.interp(both["net"][ev], centers, prices)
    rows = []
    for d in D_GW:
        new = np.interp(both["net"][ev] - d * 1000.0, centers, prices)
        rows.append(
            {
                "d_gw": d,
                "observed_mean_price": float(both["p"][ev].mean()),
                "fitted_mean_price": float(base.mean()),
                "fitted_mean_price_with_reduction": float(new.mean()),
                "fitted_reduction": float((base - new).mean()),
            }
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
    fm = pd.read_parquet(paths["fuel_mix"])
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(fm, eia))
    net = demand - fm["Wind"].reindex(demand.index) - fm["Solar"].reindex(demand.index).fillna(0)
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    spec, k, n = RULES["12CP"]
    rules = {"12CP": (cpalloc.load_cp(root / "specs/rules" / spec), k)}
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    info = RuleInfo(
        "12CP", k, n, ax, windows["12CP"], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
    )
    base = {a.name: a for a in E08_ARCHETYPES}
    l0 = {a: facility_demand(base[a], ax, weather, E08_SEED) for a in ARCHS}
    _CTX.update(
        info=info,
        arch={a: base[a] for a in ARCHS},
        l0=l0,
        aware={a: baseline_peak_cap(l0[a], ax) for a in ARCHS},
        deploy={e: deployment_mask(ax, net, e) for e in EVENTS},
        periods=period_slices(ax),
    )
    tasks = []
    for a in ARCHS:
        for status in ("existing", "covered"):
            for contract in ("hedged", "exposed"):
                tasks.append(("alternative", a, status, 0, "-", contract))
            for e in EVENTS:
                readings = ("allowed", "excluded") if status == "existing" else ("excluded",)
                for r in readings:
                    tasks.append(("participant", a, status, e, r, "hedged"))
    tasks.sort(key=lambda t: (base[t[1]].policy != "rh", t[5] != "exposed"))
    with mp.get_context("fork").Pool(2) as pool:
        res = list(pool.imap_unordered(_task, tasks))
    rows = pd.DataFrame(
        [{**r["key"], **{k_: v for k_, v in r.items() if k_ != "key"}} for r in res]
    )
    rows = rows.sort_values(["archetype", "status", "role", "events", "reading", "contract"])
    per_period = rows.pop("per_period_net")
    rows["per_period_net"] = per_period
    n_years = len(_CTX["periods"])
    obligation_months = n_years * len(OBLIGATION_MONTHS)
    alt = rows[rows["role"] == "alternative"]
    table = []
    part = rows[rows["role"] == "participant"].copy()
    # where coincident-peak response is allowed it is optional: keep the better of responding
    # or only following deployments (the excluded run with the same deployments)
    for i, p in part[part["reading"] == "allowed"].iterrows():
        ex = part[
            (part["archetype"] == p["archetype"])
            & (part["status"] == p["status"])
            & (part["events"] == p["events"])
            & (part["reading"] == "excluded")
        ].iloc[0]
        if ex["net"] > p["net"]:
            part.loc[i, ["net", "transmission", "lost_value", "deferral_cost"]] = ex[
                ["net", "transmission", "lost_value", "deferral_cost"]
            ].to_numpy()
            part.at[i, "per_period_net"] = ex["per_period_net"]  # noqa: PD008 (dict cell)
    for _, p in part.iterrows():
        a_rows = alt[(alt["archetype"] == p["archetype"]) & (alt["status"] == p["status"])]
        alternatives = [
            (r["net"], f"{r['contract']} response", r["per_period_net"])
            for _, r in a_rows.iterrows()
        ]
        alternatives.append((0.0, "no response", dict.fromkeys(p["per_period_net"], 0.0)))
        v_alt, alt_label, alt_per = max(alternatives, key=lambda t: t[0])
        arch = base[p["archetype"]]
        q = arch.flex_share * float(l0[p["archetype"]].max())  # committed MW per MW CPD
        a_star = (v_alt - p["net"]) / (q * obligation_months)
        fixed = [t for t in alternatives if t[1] in ("hedged response", "no response")]
        v_fixed, fixed_label, _ = max(fixed, key=lambda t: t[0])
        a_fixed = (v_fixed - p["net"]) / (q * obligation_months)
        a_year = [
            (alt_per[yr] - p["per_period_net"][yr]) / (q * len(OBLIGATION_MONTHS))
            for yr in p["per_period_net"]
        ]
        rec = {
            "archetype": p["archetype"],
            "status": p["status"],
            "events_per_year": int(p["events"]),
            "exclusivity_reading": p["reading"],
            "committed_mw_per_mw_cpd": q,
            "alternative": alt_label,
            "alternative_value_per_year": v_alt / n_years,
            "participant_value_before_payment_per_year": p["net"] / n_years,
            "participant_transmission_per_year": p["transmission"] / n_years,
            "participant_lost_or_deferral_cost_per_year": (p["lost_value"] + p["deferral_cost"])
            / n_years,
            "break_even_availability_usd_per_mw_month": a_star,
            "break_even_median_year": float(np.median(a_year)),
            "fixed_price_alternative": fixed_label,
            "break_even_vs_fixed_price_alternative": a_fixed,
            "break_even_min_year": float(np.min(a_year)),
            "break_even_max_year": float(np.max(a_year)),
            "windows_covered_share": p["windows_covered_by_deployments"]
            / p["windows_in_obligation_months"],
        }
        for pay in PAYMENTS:
            gain = p["net"] + pay * q * obligation_months - v_alt
            rec[f"gain_vs_alternative_per_year_at_{int(pay)}"] = gain / n_years
        table.append(rec)
    s12 = pd.DataFrame(table)
    sens = pd.DataFrame(price_sensitivity(net, rt, _CTX["deploy"][6], ax))
    out = root / "results/e12"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "s12": out / "table_s12.csv",
        "runs": out / "runs.csv",
        "sensitivity": out / "price_sensitivity.csv",
    }
    s12.to_csv(files["s12"], index=False, float_format="%.3f")
    rows.drop(columns=["per_period_net"]).to_csv(files["runs"], index=False, float_format="%.3f")
    sens.to_csv(files["sensitivity"], index=False, float_format="%.3f")
    results = {
        "label": "hypothetical: proposed 16 TAC §25.521 not adopted; all product parameters "
        "are scenario values",
        "break_even": s12[
            [
                "archetype",
                "status",
                "events_per_year",
                "exclusivity_reading",
                "alternative",
                "break_even_availability_usd_per_mw_month",
                "windows_covered_share",
            ]
        ].to_dict(orient="records"),
        "price_sensitivity": sens.to_dict(orient="records"),
        "notes": [
            "Deployments target the realized highest net-load days, treating ERCOT's day-ahead "
            "ranking as accurate.",
            "Committed capacity is the flexible share of the facility's peak; payments are per "
            "MW-month of committed capacity over obligation months.",
            "Covered loads are billed under the minimum bill; existing loads under 12CP.",
            "The price relation is the mean real-time price by net-load bin (finer in the top "
            "percentile), made non-decreasing; it is a sensitivity, not a market model.",
            "Average break-even payments are dominated by extreme years (February 2021); the "
            "median-year values are reported alongside.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E12",
        config={
            "status": {
                "table_s12": "primary except A5 rows (exploratory)",
                "break_even_by_year": "exploratory",
                "price_sensitivity": "exploratory",
                "break_even_vs_fixed_price_alternative": "exploratory",
            },
            "obligation_months": list(OBLIGATION_MONTHS),
            "events": list(EVENTS),
            "event_hours": EVENT_H,
            "periods": list(PERIODS),
            "payments": list(PAYMENTS),
            "d_gw": list(D_GW),
            "archetypes": list(ARCHS),
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    cols = [
        "archetype",
        "status",
        "events_per_year",
        "exclusivity_reading",
        "alternative",
        "alternative_value_per_year",
        "participant_value_before_payment_per_year",
        "break_even_availability_usd_per_mw_month",
        "windows_covered_share",
        "break_even_median_year",
        "break_even_vs_fixed_price_alternative",
    ]
    print(s12[cols].round(2).to_string(index=False))
    print(sens.round(2).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
