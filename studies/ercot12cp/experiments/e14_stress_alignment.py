"""E14: alignment of incentive-induced curtailment with grid stress (H6).

Alignment index A_r(s) = (share of curtailed MWh in stress intervals of indicator s) / (share of
all intervals that are stress intervals), over intervals where the indicator is observed.
Indicators (Component B, E03): gross load and net load in the top 1 % of their year, a positive
real-time reserve or reliability price adder, hub price at or above $1,000/MWh, ERCOT
conservation requests and emergency operations (compiled DS-09 table), and temperature
extremes (reported, not counted).

Curtailment is induced by the transmission incentive alone (fixed-price energy contract, so no
price response), on E08's facility profiles and public information (M2iso, two decisions a day,
EIA-930), test years 2018-2026:
  interruptible  A4, P6 rule at $100/MWh (prespecified for the H6a and H6b decisions);
  deferrable     A3 with a 24-hour deadline (deferred MWh; rebound reported separately);
  perfect        A4 under perfect foresight (reference);
  covered        E-NCP: each covered profile (A1, A2, A3, A4, A5) caps its own billing-year
                 peak down to where 0.85 CPD or 12CP demand takes over, curtailing the energy
                 above the cap (billing years October-September 2019-2026; the load is assumed
                 to know its own profile).
Uncertainty: E07's year-stratified month bootstrap (2,000 replicates, paired across rules,
indicators and schedules).
H6a: supported if, for both rules, A(gross) - A(s) is positive with a 90 % interval excluding
zero for at least three of net load, adder, price and emergency operations; otherwise not
supported. H6b: A_12 - A_4 for each scarcity indicator with its interval; a direction is claimed
only if every interval excludes zero on the same side. H6c: covered-load alignment reported.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED

import cpalloc
from cpflex.decide.information import build_information
from cpflex.decide.simulate import RuleInfo, analysis_axis, facility_demand, run_deferral, run_lost
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.events.stress import emergency_flag, indicator_table, load_weighted_temperature
from cpflex.flex.llmbd import capturable_depth
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
INDICATORS = ("s_gross", "s_net", "s_adder", "s_price", "s_emergency", "s_temp")
AVAILABLE = {"s_adder": "has_adder", "s_price": "has_price", "s_temp": "has_temp"}
COUNTED = ("s_net", "s_adder", "s_price", "s_emergency")
SCARCITY = ("s_net", "s_adder", "s_price", "s_emergency")
COVERED_PROFILES = ("A1", "A2", "A3-24h", "A4", "A5")
PERIODS = range(2019, 2027)
FLOOR = 0.85
N_BOOT = 2000
SEED = 58014


def covered_capping(l0: np.ndarray, ax: pd.DatetimeIndex, mask12: np.ndarray) -> np.ndarray:
    """E-NCP curtailment: energy above the billing-year cap at the capturable depth."""
    x = np.zeros(len(l0))
    for p in PERIODS:
        lo = pd.Timestamp(f"{p - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{p}-10-01").tz_localize(TZ).tz_convert("UTC")
        if lo < ax[0] or hi > ax[-1]:
            continue
        i0, i1 = ax.searchsorted(lo), ax.searchsorted(hi)
        seg = l0[i0:i1]
        m = mask12[i0:i1]
        n_win = m.sum() / 2
        d12 = seg[m].sum() / 2 / n_win if n_win else 0.0
        ncp = float(seg.max())
        cap = ncp - capturable_depth(ncp, d12, FLOOR)
        x[i0:i1] = np.maximum(seg - cap, 0.0)
    return x


def month_sums(x: np.ndarray, flags: pd.DataFrame, month_id: np.ndarray, n_months: int) -> dict:
    """Per-month sums for each indicator: curtailed MWh in stress, curtailed MWh observed,
    stress intervals, observed intervals."""
    out = {}
    for s in INDICATORS:
        avail = flags[AVAILABLE[s]].to_numpy() if s in AVAILABLE else np.ones(len(x), bool)
        stress = flags[s].to_numpy() & avail
        out[s] = np.vstack(
            [
                np.bincount(month_id, weights=x * stress, minlength=n_months),
                np.bincount(month_id, weights=x * avail, minlength=n_months),
                np.bincount(month_id, weights=stress.astype(float), minlength=n_months),
                np.bincount(month_id, weights=avail.astype(float), minlength=n_months),
            ]
        )
    return out


def alignment(sums: np.ndarray, idx: np.ndarray | None = None) -> float:
    s = sums if idx is None else sums[:, idx]
    a, b, c, d = s.sum(axis=1)
    if b <= 0 or c <= 0:
        return float("nan")
    return float((a / b) / (c / d))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    paths = {
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "native": root / "data/interim/ercot/native_load_hourly.parquet",
        "rt": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "adders": root / "data/interim/ercot/rt_price_adders_15min.parquet",
        "dam": root / "data/interim/ercot/dam_hub_prices_hourly.parquet",
        "weather": root / "data/interim/noaa/zone_temperature_hourly.parquet",
        "emergency": root / "specs/events/ercot_conservation_emergency.csv",
    }
    fm = pd.read_parquet(paths["fuel_mix"])
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(fm, eia))
    prices = pd.read_parquet(paths["rt"])
    rt = prices["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    temp_lw = load_weighted_temperature(weather, pd.read_parquet(paths["native"]))
    ind = indicator_table(demand, fm, prices, pd.read_parquet(paths["adders"]), temp_lw)
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    flags = ind.reindex(ax)
    for col in (
        "s_gross",
        "s_net",
        "s_adder",
        "s_price",
        "s_temp",
        "has_price",
        "has_adder",
        "has_temp",
    ):
        flags[col] = flags[col].fillna(False).astype(bool)
    flags["s_emergency"] = emergency_flag(ax, pd.read_csv(paths["emergency"])).to_numpy()
    rules = {r: (cpalloc.load_cp(root / "specs/rules" / s), k) for r, (s, k, _) in RULES.items()}
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    base = {a.name: a for a in E08_ARCHETYPES}
    l0 = {n: facility_demand(base[n], ax, weather, E08_SEED) for n in COVERED_PROFILES}
    schedules: dict[str, np.ndarray] = {}
    infos = {}
    for rname, (_, k, n) in RULES.items():
        info = RuleInfo(
            rname, k, n, ax, windows[rname], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
        )
        infos[rname] = info
        a4, a3 = base["A4"], base["A3-24h"]
        schedules[f"{rname}/interruptible"] = run_lost(a4, info, l0["A4"], False, False, a4.v)[0]
        schedules[f"{rname}/perfect"] = run_lost(a4, info, l0["A4"], False, True, a4.v)[0]
        xd, yd, _, _ = run_deferral(a3, info, l0["A3-24h"], False, False, a3.v)
        schedules[f"{rname}/deferrable"] = xd
        schedules[f"{rname}/deferrable_rebound"] = yd
    for name in COVERED_PROFILES:
        schedules[f"covered/{name.split('-')[0]}"] = covered_capping(
            l0[name], ax, infos["12CP"].peak
        )
    local = ax.tz_convert(TZ)
    ym = local.year.to_numpy() * 12 + local.month.to_numpy() - 1
    month_keys, month_id = np.unique(ym, return_inverse=True)
    n_months = len(month_keys)
    sums = {name: month_sums(x, flags, month_id, n_months) for name, x in schedules.items()}
    # covered schedules are evaluated over complete billing years only
    cov_lo = pd.Timestamp(f"{PERIODS.start - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
    cov_months = np.unique(month_id[ax >= cov_lo])
    years = month_keys // 12
    months = month_keys % 12 + 1
    groups = []
    for y in np.unique(years):
        sel = np.flatnonzero(years == y)
        groups.append([i for i in sel if months[i] in (6, 7, 8, 9)])
        groups.append([i for i in sel if months[i] not in (6, 7, 8, 9)])
    groups = [g for g in groups if g]
    rng = np.random.default_rng(SEED)
    draws = [
        np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        for _ in range(N_BOOT)
    ]
    rows = []
    for name, ss in sums.items():
        idx_all = cov_months if name.startswith("covered/") else None
        for s in INDICATORS:
            point = alignment(ss[s], idx_all)
            boots = []
            for dr in draws:
                ix = dr if idx_all is None else dr[np.isin(dr, idx_all)]
                boots.append(alignment(ss[s], ix))
            lo, hi = np.nanquantile(boots, [0.05, 0.95])
            share_x = ss[s][0].sum() / ss[s][1].sum() if ss[s][1].sum() > 0 else np.nan
            rows.append(
                {
                    "schedule": name,
                    "indicator": s,
                    "A": point,
                    "A_lo90": float(lo),
                    "A_hi90": float(hi),
                    "curtailed_share_in_stress": float(share_x),
                    "stress_share_of_intervals": float(ss[s][2].sum() / ss[s][3].sum()),
                    "curtailed_mwh": float(ss[s][1].sum() * 0.25),
                }
            )
    table = pd.DataFrame(rows)

    def diff_interval(f) -> tuple[float, float, float]:
        point = f(None)
        vals = [f(dr) for dr in draws]
        lo, hi = np.nanquantile(vals, [0.05, 0.95])
        return float(point), float(lo), float(hi)

    h6a = {}
    for rname in RULES:
        ss = sums[f"{rname}/interruptible"]
        res = {}
        for s in COUNTED:
            res[s] = diff_interval(
                lambda ix, s=s, ss=ss: alignment(ss["s_gross"], ix) - alignment(ss[s], ix)
            )
        h6a[rname] = {s: {"difference": v[0], "lo90": v[1], "hi90": v[2]} for s, v in res.items()}
        h6a[rname]["positive_count"] = int(sum(v[1] > 0 for v in res.values()))
    h6a_verdict = (
        "supported" if all(h6a[r]["positive_count"] >= 3 for r in RULES) else "not supported"
    )
    h6b = {}
    for s in SCARCITY:
        v = diff_interval(
            lambda ix, s=s: (
                alignment(sums["12CP/interruptible"][s], ix)
                - alignment(sums["4CP/interruptible"][s], ix)
            )
        )
        h6b[s] = {"difference": v[0], "lo90": v[1], "hi90": v[2]}
    above = all(v["lo90"] > 0 for v in h6b.values())
    below = all(v["hi90"] < 0 for v in h6b.values())
    h6b_direction = "12CP higher" if above else "12CP lower" if below else "no directional claim"
    h6c = table[table["schedule"].str.startswith("covered/")][
        ["schedule", "indicator", "A", "A_lo90", "A_hi90"]
    ].to_dict(orient="records")
    out = root / "results/e14"
    out.mkdir(parents=True, exist_ok=True)
    files = {"s14": out / "table_s14.csv"}
    table.to_csv(files["s14"], index=False, float_format="%.4f")
    results = {
        "h6a": {"verdict": h6a_verdict, **h6a},
        "h6b": {"direction": h6b_direction, **h6b},
        "h6c": h6c,
        "stress_interval_counts": {s: int(flags[s].sum()) for s in INDICATORS},
        "notes": [
            "Curtailment is driven by the transmission incentive only (fixed-price contract).",
            "The emergency indicator is compiled from ERCOT's conservation fact sheet and news "
            "release titles; requests without stated hours use a default window.",
            "Covered E-NCP capping assumes the load knows its own uncurtailed profile.",
            "Alignment measures coincidence with stress indicators, not avoided unserved energy.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E14",
        config={
            "indicators": list(INDICATORS),
            "counted": list(COUNTED),
            "scarcity": list(SCARCITY),
            "covered_profiles": list(COVERED_PROFILES),
            "periods": list(PERIODS),
            "n_boot": N_BOOT,
            "seed": SEED,
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(table.pivot_table(index="schedule", columns="indicator", values="A").round(2).to_string())
    print(h6a_verdict, {r: h6a[r]["positive_count"] for r in RULES}, h6b_direction)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
