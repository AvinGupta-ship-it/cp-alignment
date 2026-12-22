"""E10: curtailment without recovery versus deferral with rebound.

Paired runs on E08's archetype table and facility profiles (same seed), information (M2iso,
EIA-930, two decisions a day, test years 2018-2026), rate and contracts:

1. Deferral versus loss. A2 and A3 (deadlines 6, 24, 72 h) with deferral enabled, and the same
   facilities with curtailed work lost at their value of computing (P6 rule). A2 is also run
   with the hourly pause model (minimum pause 1 h, 15 minutes of flexible work redone after
   each pause, no per-MWh rebound overhead).
2. Rebound timing and the peak decomposition. Rebound energy by local hour and month class,
   the share of rebound energy that falls inside realized peak windows, and transmission
   savings split into deferral at the peak and rebound at the peak.
3. Covered loads. Every schedule is also billed as a new interconnection under the minimum bill
   (§25.193(f)): determinant max(0.85 CPD, NCP, 12CP demand) per billing year October-September
   (2019-2026), NCP at 15 minutes. A covered load has no coincident-peak incentive (P2), so it
   is additionally run with deferral for energy prices only (real-time exposure), rebound capped
   at contracted demand or at its own baseline annual peak (an NCP-aware cap).
4. New system peaks, open loop. D = 1, 5 and 10 GW of contracted demand following the same
   public schedule; monthly peaks are recomputed on system demand plus the aggregate change,
   without re-optimizing schedules (Component F closes the loop).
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
    month_ledgers,
    run_deferral,
    run_lost,
)
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.forecast.daily import MONTH_CLASS, windows_table
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
PERIODS = range(2019, 2027)  # billing years ending 30 September
FLOOR = 0.85
D_GW = (1.0, 5.0, 10.0)
SEED = 58010

_base = {a.name: a for a in E08_ARCHETYPES}
DEFER = [_base[n] for n in ("A2", "A3-6h", "A3-24h", "A3-72h")]
DEFER.append(replace(_base["A2"], name="A2-pause", kappa=1.0, min_pause_h=1, restart_h=0.25))
LOST = [
    replace(_base["A2"], name="A2-lost", deadline_h=0, policy="my"),
    replace(_base["A3-24h"], name="A3-lost", deadline_h=0, policy="my"),
]
TWIN = {
    "A2": "A2-lost",
    "A2-pause": "A2-lost",
    "A3-6h": "A3-lost",
    "A3-24h": "A3-lost",
    "A3-72h": "A3-lost",
}
ARCH = {a.name: a for a in DEFER + LOST}

_CTX: dict = {}


def period_slices(ax: pd.DatetimeIndex) -> dict[int, tuple[int, int]]:
    out = {}
    for y in PERIODS:
        lo = pd.Timestamp(f"{y - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{y}-10-01").tz_localize(TZ).tz_convert("UTC")
        if lo >= ax[0] and hi <= ax[-1]:  # whole billing years inside the axis only
            out[y] = (int(ax.searchsorted(lo)), int(ax.searchsorted(hi)))
    return out


def baseline_peak_cap(l0: np.ndarray, ax: pd.DatetimeIndex) -> np.ndarray:
    """Rebound cap that keeps demand at or below the baseline peak of the billing year
    containing each interval (partial years use their own maximum)."""
    local = ax.tz_convert(TZ)
    period = local.year.to_numpy() + (local.month.to_numpy() >= 10)
    ncp0 = pd.Series(l0).groupby(period).transform("max").to_numpy()
    return np.maximum(ncp0 - l0, 0.0)


def covered_bills(l0, x, y, slices, mask12, rate) -> list[dict]:
    """Minimum-bill determinant per billing year without and with the schedule."""
    rows = []
    load = l0 - x + y
    for p, (i0, i1) in slices.items():
        m = mask12[i0:i1]
        n_win = m.sum() / 2
        d12_0 = l0[i0:i1][m].sum() / 2 / n_win if n_win else 0.0
        d12 = load[i0:i1][m].sum() / 2 / n_win if n_win else 0.0
        ncp0, ncp = float(l0[i0:i1].max()), float(load[i0:i1].max())
        det0, det = max(FLOOR, ncp0, d12_0), max(FLOOR, ncp, d12)
        rows.append(
            {
                "period": p,
                "ncp0": ncp0,
                "ncp": ncp,
                "d12_0": d12_0,
                "d12": d12,
                "det0": det0,
                "det": det,
                "bill_change": rate * (det - det0),
                "new_own_peak": bool(ncp > ncp0 + 1e-9),
                "binding_term": ["floor", "ncp", "d12"][int(np.argmax([FLOOR, ncp, d12]))],
            }
        )
    return rows


def timing(info: RuleInfo, x: np.ndarray, y: np.ndarray) -> tuple[list[dict], list[dict]]:
    """Rebound energy by local hour and month class, and the peak decomposition by month."""
    local = info.ax.tz_convert(TZ)
    cls = np.array([MONTH_CLASS[m] for m in local.month.to_numpy()])
    hours = local.hour.to_numpy()
    hist = []
    for c in ("summer", "winter", "shoulder"):
        sel = cls == c
        e = np.bincount(hours[sel], weights=y[sel], minlength=24) * 0.25
        hist += [{"month_class": c, "hour": h, "rebound_mwh": float(e[h])} for h in range(24)]
    dec = []
    for (yr, m), (i0, i1) in info.month_slices.items():
        pk = info.peak[i0:i1]
        if not pk.any():
            continue
        dec.append(
            {
                "year": yr,
                "month": m,
                "deferral_at_peak_mw": float(x[i0:i1][pk].sum() / info.k),
                "rebound_at_peak_mw": float(y[i0:i1][pk].sum() / info.k),
                "rebound_mwh": float(y[i0:i1].sum() * 0.25),
                "rebound_in_peak_mwh": float(y[i0:i1][pk].sum() * 0.25),
            }
        )
    return hist, dec


def _task(t: tuple) -> dict:
    kind, aname, rname, contract, perfect, cap_mode = t
    arch = ARCH[aname]
    info = _CTX["infos"][rname]
    info12 = _CTX["infos"]["12CP"]
    l0 = _CTX["l0"]["A2" if aname.startswith("A2") else "A3"]
    exposed = contract == "exposed"
    cp = kind == "cp"
    rebound_cap = _CTX["aware_cap"][aname[:2]] if cap_mode == "aware" else None
    if arch.policy == "rh":
        x, y, z, solves = run_deferral(arch, info, l0, exposed, perfect, arch.v, cp, rebound_cap)
    else:
        x, y, z, solves = run_lost(arch, info, l0, exposed, perfect, arch.v, cp)
    key = {
        "kind": kind,
        "archetype": aname,
        "rule": rname,
        "contract": contract,
        "information": "PF" if perfect else "public",
        "rebound_cap": cap_mode,
    }
    out: dict = {"key": key, "solves": solves}
    out["covered"] = covered_bills(l0, x, y, _CTX["periods"], info12.peak, RATE_2026)
    price = np.nan_to_num(info.rt)
    for row in out["covered"]:
        i0, i1 = _CTX["periods"][row["period"]]
        row["energy_savings"] = (
            float(((x - y)[i0:i1] * price[i0:i1]).sum() * 0.25) if exposed else 0.0
        )
        row["deferral_cost"] = arch.defer_cost * float(x[i0:i1].sum() * 0.25)
        row["lost_value"] = arch.v * float(z[i0:i1].sum() * 0.25)
        row["net_covered"] = (
            row["energy_savings"] - row["deferral_cost"] - row["lost_value"] - row["bill_change"]
        )
    if cp:
        out["months"] = month_ledgers(arch, info, l0, x, y, z, exposed, arch.v)
        out["hist"], out["decomp"] = timing(info, x, y)
        if not perfect:
            out["delta"] = (y - x).astype(np.float32)
    print(kind, aname, rname, contract, key["information"], cap_mode, "solves", solves, flush=True)
    return out


def open_loop(demand: pd.Series, rule, k: int, delta: np.ndarray, ax, base_w: pd.DataFrame):
    """Recomputed monthly peaks with D GW following the schedule."""
    rows = []
    base_w = base_w[base_w["is_month_peak"] & base_w["year"].isin(list(TEST_YEARS))]
    base = base_w.set_index(["year", "month"])
    for d_gw in D_GW:
        change = pd.Series(d_gw * 1000.0 * delta.astype(float), index=ax)
        mod = demand.add(change.reindex(demand.index).fillna(0.0))
        w = windows_table(mod, rule, TEST_YEARS)
        new = w[w["is_month_peak"]].set_index(["year", "month"])
        agg = change.reindex(demand.index).fillna(0.0)
        for ym, b in base.iterrows():
            if ym not in new.index or ym[0] > 2026 or (ym[0] == 2026 and ym[1] == 12):
                continue
            nw = new.loc[ym]
            orig_idx = pd.date_range(b["start_utc"], periods=k, freq="15min")
            new_idx = pd.date_range(nw["start_utc"], periods=k, freq="15min")
            nominal = -float(agg.reindex(orig_idx).mean())
            rows.append(
                {
                    "d_gw": d_gw,
                    "year": ym[0],
                    "month": ym[1],
                    "moved": bool(nw["start_utc"] != b["start_utc"]),
                    "rebound_set": bool((agg.reindex(new_idx) > 1e-6).any()),
                    "nominal_reduction_mw": nominal,
                    "achieved_reduction_mw": float(b["value"] - nw["value"]),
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
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(pd.read_parquet(paths["fuel_mix"]), eia))
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    rules = {r: (cpalloc.load_cp(root / "specs/rules" / s), k) for r, (s, k, _) in RULES.items()}
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    infos = {
        r: RuleInfo(r, k, n, ax, windows[r], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS)
        for r, (_, k, n) in RULES.items()
    }
    l0 = {
        "A2": facility_demand(_base["A2"], ax, weather, E08_SEED),
        "A3": facility_demand(_base["A3-24h"], ax, weather, E08_SEED),
    }
    _CTX.update(
        infos=infos,
        l0=l0,
        periods=period_slices(ax),
        aware_cap={"A2": baseline_peak_cap(l0["A2"], ax), "A3": baseline_peak_cap(l0["A3"], ax)},
    )
    tasks = []
    for a in DEFER + LOST:
        for r in RULES:
            for c in ("hedged", "exposed"):
                for pf in (False, True):
                    tasks.append(("cp", a.name, r, c, pf, "contracted"))
    for a in DEFER:
        for cap in ("contracted", "aware"):
            for pf in (False, True):
                tasks.append(("covered", a.name, "12CP", "exposed", pf, cap))
    tasks.sort(key=lambda t: (t[1] != "A2-pause", t[3] != "exposed", t[4]))
    with mp.get_context("fork").Pool(2) as pool:
        results = list(pool.imap_unordered(_task, tasks))
    order = ["kind", "archetype", "rule", "contract", "information", "rebound_cap"]
    results.sort(key=lambda r: tuple(str(r["key"][k]) for k in order))  # stable output

    months, hist, decomp, covered, loops = [], [], [], [], []
    for res in results:
        key = res["key"]
        for row in res["covered"]:
            covered.append({**key, **row})
        if key["kind"] != "cp":
            continue
        months += [{**key, **row} for row in res["months"]]
        hist += [{**key, **row} for row in res["hist"]]
        decomp += [{**key, **row} for row in res["decomp"]]
        if "delta" in res:
            rname = key["rule"]
            for row in open_loop(
                demand, rules[rname][0], rules[rname][1], res["delta"], ax, windows[rname]
            ):
                loops.append({**key, **row})
    months_df = pd.DataFrame(months)
    keys = ["archetype", "rule", "contract", "information"]
    annual = (
        months_df.groupby([*keys, "year"])[
            [
                "net",
                "transmission_savings",
                "energy_savings",
                "deferral_cost",
                "lost_value",
                "deferred_mwh",
                "rebound_mwh",
                "lost_mwh",
            ]
        ]
        .sum()
        .reset_index()
    )
    # paired difference: deferral minus loss, same facility, rule, contract, information
    pairs = []
    for (a, r, c, i), g in annual.groupby(keys):
        if a not in TWIN:
            continue
        tw = annual[
            (annual["archetype"] == TWIN[a])
            & (annual["rule"] == r)
            & (annual["contract"] == c)
            & (annual["information"] == i)
        ]
        m = g.merge(tw, on="year", suffixes=("", "_lost"))
        diff = m["net"] - m["net_lost"]
        pairs.append(
            {
                "archetype": a,
                "twin": TWIN[a],
                "rule": r,
                "contract": c,
                "information": i,
                "net_defer_median": float(m["net"].median()),
                "net_lost_median": float(m["net_lost"].median()),
                "diff_median": float(diff.median()),
                "diff_q25": float(diff.quantile(0.25)),
                "diff_q75": float(diff.quantile(0.75)),
                "years_defer_better": int((diff > 0).sum()),
                "years": int(len(m)),
            }
        )
    pairs_df = pd.DataFrame(pairs)
    dec = pd.DataFrame(decomp)
    dec_sum = (
        dec.groupby(keys)[
            ["deferral_at_peak_mw", "rebound_at_peak_mw", "rebound_mwh", "rebound_in_peak_mwh"]
        ]
        .sum()
        .reset_index()
    )
    dec_sum["rebound_in_peak_share"] = dec_sum["rebound_in_peak_mwh"] / dec_sum["rebound_mwh"]
    dec_sum["rebound_offset_share"] = dec_sum["rebound_at_peak_mw"] / dec_sum["deferral_at_peak_mw"]
    cov = pd.DataFrame(covered)
    if cov.empty:
        raise RuntimeError("no complete billing year on the analysis axis")
    ckeys = ["kind", "archetype", "rule", "contract", "information", "rebound_cap"]
    cov_sum = (
        cov.groupby(ckeys)
        .agg(
            periods=("period", "size"),
            new_own_peak=("new_own_peak", "sum"),
            bill_increase_periods=("bill_change", lambda s: int((s > 1.0).sum())),  # > $1
            bill_change_median=("bill_change", "median"),
            net_covered_median=("net_covered", "median"),
            energy_savings_median=("energy_savings", "median"),
        )
        .reset_index()
    )
    loops_df = pd.DataFrame(loops)
    lkeys = ["archetype", "rule", "contract", "d_gw"]
    loop_sum = (
        loops_df.groupby(lkeys)
        .apply(
            lambda g: pd.Series(
                {
                    "months": len(g),
                    "moved_share": g["moved"].mean(),
                    "rebound_set_share": g["rebound_set"].mean(),
                    "survival": (
                        g["achieved_reduction_mw"].sum()
                        / g.loc[g["nominal_reduction_mw"] > 0, "nominal_reduction_mw"].sum()
                        if (g["nominal_reduction_mw"] > 0).any()
                        else np.nan
                    ),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )
    out = root / "results/e10"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "pairs": out / "table_deferral_vs_loss.csv",
        "annual": out / "annual_values.csv",
        "decomp": out / "peak_decomposition.csv",
        "hist": out / "rebound_by_hour.csv",
        "covered": out / "covered_bills.csv",
        "covered_sum": out / "covered_summary.csv",
        "loops": out / "open_loop_peaks.csv",
        "loop_sum": out / "open_loop_summary.csv",
    }
    pairs_df.to_csv(files["pairs"], index=False, float_format="%.4f")
    annual.to_csv(files["annual"], index=False, float_format="%.4f")
    dec_sum.to_csv(files["decomp"], index=False, float_format="%.5f")
    pd.DataFrame(hist).to_csv(files["hist"], index=False, float_format="%.5f")
    cov.to_csv(files["covered"], index=False, float_format="%.5f")
    cov_sum.to_csv(files["covered_sum"], index=False, float_format="%.4f")
    loops_df.to_csv(files["loops"], index=False, float_format="%.3f")
    loop_sum.to_csv(files["loop_sum"], index=False, float_format="%.4f")
    pub = pairs_df[pairs_df["information"] == "public"]
    results = {
        "deferral_minus_loss_public": {
            f"{r.archetype}/{r.rule}/{r.contract}": {
                "median": r.diff_median,
                "iqr": [r.diff_q25, r.diff_q75],
                "years_defer_better": r.years_defer_better,
                "years": r.years,
            }
            for r in pub.itertuples()
        },
        "rebound_in_peak_share_public": {
            f"{r.archetype}/{r.rule}/{r.contract}": r.rebound_in_peak_share
            for r in dec_sum[dec_sum["information"] == "public"].itertuples()
        },
        "rebound_offset_share_public": {
            f"{r.archetype}/{r.rule}/{r.contract}": r.rebound_offset_share
            for r in dec_sum[dec_sum["information"] == "public"].itertuples()
        },
        "covered": cov_sum.to_dict(orient="records"),
        "open_loop": loop_sum.to_dict(orient="records"),
        "notes": [
            "Archetypes and facility profiles are E08's (scenario constructions).",
            "The minimum bill is applied to the 2019-2026 replay as a counterfactual for a new "
            "interconnection; the rule applies from 2027.",
            "Open-loop peaks hold schedules fixed as D grows; Component F re-optimizes.",
            "Pause decisions are made within the operating day; a pause that continues across a "
            "decision block does not re-impose the minimum length.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E10",
        config={
            "archetypes": {a.name: a.__dict__ for a in DEFER + LOST},
            "twins": TWIN,
            "periods": list(PERIODS),
            "floor": FLOOR,
            "d_gw": list(D_GW),
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(pub.round(1).to_string(index=False))
    print(dec_sum[dec_sum["information"] == "public"].round(3).to_string(index=False))
    print(cov_sum.round(1).to_string(index=False))
    print(loop_sum.round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
