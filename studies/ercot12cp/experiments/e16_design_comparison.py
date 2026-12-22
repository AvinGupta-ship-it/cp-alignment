"""E16: revenue-equivalent comparison of transmission-cost allocation designs (H8).

Every design recovers the same TCOS (2026 value) through a revenue-neutral rate, in each period
p = 2019-2026 (12CP-type periods October-September; the 4CP summer of year p). Designs (all
hypothetical except the adopted 12CP+LLMBD):

  4CP              four summer 15-minute interval peaks;
  12CP             twelve monthly 30-minute window peaks, no minimum bill;
  12CP+LLMBD       the adopted design: 12CP, with covered loads billed max(0.85 CPD, NCP, 12CP);
  12CP-net         twelve monthly 30-minute window peaks of net load (demand less wind and solar),
                   customers billed on their own load in those windows;
  stress-weighted  determinant sum_t w_t l_t with w_t proportional to the excess of net load over
                   its 99th percentile in the period (the top 1 % of intervals);
  LLMBD-carve-out  as adopted, with the 0.85 CPD floor applied to firm (non-curtailable) capacity
                   only: 0.85 (1 - flexible share) CPD;
  LLMBD-100        as adopted, with the floor at 100 % of CPD;
  1CP              the period's single highest 15-minute interval of system demand.

Population and system: historical system demand plus 10 GW of contracted demand of new large
loads (equal mix of E08's profiles A1, A2, A3 with a 24-hour deadline, A4, A5), which are the
covered loads under the LLMBD designs and ordinary loads otherwise. Existing load is not modeled
as responding. A flat 100 MW load and a flat 10 GW high-load-factor block stand for steady
existing load; the rest of existing load is the residual (summer-peaking) class.

Response of the new loads (each profile at its E08 value of lost computing v and flexible share):
  under peak-based designs, curtailment without recovery by the P6 rule against the public
  incentive density: M2iso forecasts for 4CP, 12CP and 12CP-net (the 12CP-net model uses net-load
  windows with the EIA-930 demand forecast as reference); for 1CP the 4CP model's interval
  probabilities times the climatological probability that the month holds the annual peak; for
  the stress-weighted design the climatological mean weight of each interval's calendar slot
  (month, day type, hour, quarter hour) over earlier periods. Rolling origins throughout.
  under LLMBD designs, each load caps its own NCP at the depth that maximizes the bill saving less
  v times the capped energy, within its flexible share (own profile known).

Outcomes per design and period:
  O1 private value per MW of flexible capacity: bill saving at the no-response determinants less
     v times curtailed energy, summed over profiles, divided by the flexible capacity (higher is
     better); reported also under perfect foresight of the design's determinants;
  O2 stress-aligned recomputed-peak reduction: mean net load over the top 1 % of intervals before
     the response less the same after it (each set recomputed), in MW (higher is better);
  O3 flat-load charge: annual charge of the flat 100 MW load after the response, open loop (lower
     is better for steady load);
  O4 residual-class charge: annual charge of existing load other than the flat load and the 10 GW
     block after the response (lower is better for summer-peaking load).

H8: design A robustly dominates design B if A is weakly better on all four outcomes and strictly
better on at least one in at least 80 % of 2,000 bootstrap draws of the eight periods. No optimal
design is declared.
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
from cpflex.decide.simulate import RuleInfo, analysis_axis, facility_demand
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
TCOS_2026 = 6_055_595_814.67
PERIODS = range(2019, 2027)
NEW_GW = 10.0
BLOCK_MW = 10_000.0
FLAT_MW = 100.0
FLOOR = 0.85
DEPTH_STEP = 0.0025
TOP_SHARE = 0.01
N_DRAWS = 2000
SEED = 58016
DOMINANCE = 0.80
PROFILES = ("A1", "A2", "A3-24h", "A4", "A5")
DESIGNS = (
    "4CP",
    "12CP",
    "12CP+LLMBD",
    "12CP-net",
    "stress-weighted",
    "LLMBD-carve-out",
    "LLMBD-100",
    "1CP",
)
LLMBD = {"12CP+LLMBD": "adopted", "LLMBD-carve-out": "carve-out", "LLMBD-100": "full"}
OUTCOMES = {
    "o1_private_value": 1,
    "o2_stress_reduction_mw": 1,
    "o3_flat_charge": -1,
    "o4_residual_charge": -1,
}


def period_slice(ax: pd.DatetimeIndex, p: int, rule: str) -> slice:
    if rule == "4CP":
        lo = pd.Timestamp(f"{p}-06-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{p}-10-01").tz_localize(TZ).tz_convert("UTC")
    else:
        lo = pd.Timestamp(f"{p - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{p}-10-01").tz_localize(TZ).tz_convert("UTC")
    return slice(int(ax.searchsorted(lo)), int(ax.searchsorted(hi)))


def stress_weights(net: np.ndarray) -> np.ndarray:
    q = np.quantile(net, 1.0 - TOP_SHARE)
    w = np.maximum(net - q, 0.0)
    return w / w.sum()


def top_mean(values: np.ndarray) -> float:
    n = max(1, int(round(TOP_SHARE * len(values))))
    return float(np.sort(values)[-n:].mean())


def energy_above(seg: np.ndarray, caps: np.ndarray) -> np.ndarray:
    """Energy (MWh per MW) above each cap over a segment, from sorted values."""
    s = np.sort(seg)[::-1]
    csum = np.concatenate([[0.0], np.cumsum(s)])
    n = len(s) - np.searchsorted(s[::-1], caps, side="right")
    return (csum[n] - n * caps) * DELTA_H


def best_cap(seg: np.ndarray, floor: float, flex: float, rate: float, v: float) -> float:
    """Cap level maximizing R (b(NCP) - b(cap)) - v E(cap), b(c) = max(floor, c), with the
    curtailment within the flexible share (cap >= (1 - flex) NCP)."""
    ncp = float(seg.max())
    lowest = max(floor, (1.0 - flex) * ncp)
    if lowest >= ncp:
        return ncp
    caps = np.unique(np.concatenate([np.arange(ncp, lowest, -DEPTH_STEP), [lowest]]))
    value = rate * (max(floor, ncp) - np.maximum(floor, caps)) - v * energy_above(seg, caps)
    i = int(np.argmax(value))
    return float(caps[i]) if value[i] > 0 else ncp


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
    renew = fm["Wind"].reindex(demand.index) + fm["Solar"].reindex(demand.index).fillna(0.0)
    net_hist = demand - renew
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    specs = root / "specs/rules"
    r4, r12 = (
        cpalloc.load_cp(specs / "ercot_4cp.yaml"),
        cpalloc.load_cp(specs / "ercot_12cp_2026.yaml"),
    )
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    pos = demand.index.get_indexer(ax)
    base = {a.name: a for a in E08_ARCHETYPES}
    arch = [base[n] for n in PROFILES]
    prof = {a.name: facility_demand(a, ax, weather, E08_SEED) for a in arch}
    new_mw = NEW_GW * 1000.0 / len(PROFILES)  # contracted demand per profile
    flex_mw_per_cpd = sum(a.flex_share for a in arch)  # per MW of each profile's CPD
    new_total = new_mw * np.sum([prof[a.name] for a in arch], axis=0)
    s1 = demand.to_numpy(dtype=float).copy()
    s1[pos] += new_total
    nl1 = s1 - renew.to_numpy(dtype=float)
    s1_ax, nl1_ax = s1[pos], nl1[pos]

    # ---------- public information (interval probabilities on the axis) ----------
    rules = {r: (cpalloc.load_cp(specs / s), k) for r, (s, k, _) in RULES.items()}
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    prob = {}
    for rname, (_, k, n) in RULES.items():
        info = RuleInfo(
            rname, k, n, ax, windows[rname], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
        )
        prob[rname] = info.pi_my * n * k * DELTA_H / RATE_2026
    w_net, st_net = build_information(
        net_hist, eia, {"12CP-net": (r12, 2)}, YEARS, TEST_YEARS, TRAIN_START, BUDGETS
    )
    info_net = RuleInfo(
        "12CP-net",
        2,
        12,
        ax,
        w_net["12CP-net"],
        st_net,
        dam,
        rt,
        RATE_2026,
        MODEL,
        BUDGETS,
        TEST_YEARS,
    )
    prob["12CP-net"] = info_net.pi_my * 12 * 2 * DELTA_H / RATE_2026
    # 1CP: Pr(month holds the annual peak) from earlier calendar years, times the 4CP model
    local = ax.tz_convert(TZ)
    month_ax, year_ax = local.month.to_numpy(), local.year.to_numpy()
    hist_local = demand.index.tz_convert(TZ)
    annual_month = demand.groupby(hist_local.year).idxmax().map(lambda t: t.tz_convert(TZ).month)
    p1 = np.zeros(len(ax))
    for y in TEST_YEARS:
        past = annual_month[(annual_month.index >= TRAIN_START.year) & (annual_month.index < y)]
        counts = np.array([(past == m).sum() for m in (6, 7, 8, 9)], dtype=float) + 0.5
        share = dict(zip((6, 7, 8, 9), counts / counts.sum(), strict=True))
        sel = year_ax == y
        p1[sel] = prob["4CP"][sel] * np.array([share.get(m, 0.0) for m in month_ax[sel]])
    prob["1CP"] = p1
    # stress-weighted: climatological mean weight per calendar slot over earlier periods
    slot_ax = (month_ax * 2 + (local.day_of_week.to_numpy() >= 5)) * 96 + (
        local.hour.to_numpy() * 4 + local.minute.to_numpy() // 15
    )
    hist_slot = (
        hist_local.month.to_numpy() * 2 + (hist_local.day_of_week.to_numpy() >= 5)
    ) * 96 + (hist_local.hour.to_numpy() * 4 + hist_local.minute.to_numpy() // 15)
    net_hist_arr = net_hist.to_numpy(dtype=float)
    w_hist = {}
    for q in range(TRAIN_START.year + 1, max(PERIODS)):
        lo = pd.Timestamp(f"{q - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{q}-10-01").tz_localize(TZ).tz_convert("UTC")
        i0, i1 = demand.index.searchsorted(lo), demand.index.searchsorted(hi)
        w_hist[q] = (i0, i1, stress_weights(net_hist_arr[i0:i1]))
    expected_w = np.zeros(len(ax))
    for p in PERIODS:
        sl = period_slice(ax, p, "12CP")
        frames = [
            pd.Series(w, index=hist_slot[i0:i1]) for q, (i0, i1, w) in w_hist.items() if q < p
        ]
        slot_mean = pd.concat(frames).groupby(level=0).mean()
        e = slot_mean.reindex(slot_ax[sl]).fillna(0.0).to_numpy()
        expected_w[sl] = e / e.sum()

    # ---------- determinants ----------
    def determinant_weights(design: str, p: int, s: np.ndarray, nl: np.ndarray) -> tuple:
        """Axis slice and per-interval weights (sum over the slice of weight x load gives the
        determinant in MW) for the peak-based part of a design."""
        series = pd.Series(s, index=demand.index)
        if design == "4CP":
            sl = period_slice(ax, p, "4CP")
            pk = cpalloc.select_peaks(series, r4, p)
            starts, wgt = pk.interval_starts(), 1.0 / 4
        elif design in ("12CP", *LLMBD):
            sl = period_slice(ax, p, "12CP")
            pk = cpalloc.select_peaks(series, r12, p)
            starts, wgt = pk.interval_starts(), 1.0 / 24
        elif design == "12CP-net":
            sl = period_slice(ax, p, "12CP")
            pk = cpalloc.select_peaks(pd.Series(nl, index=demand.index), r12, p)
            starts, wgt = pk.interval_starts(), 1.0 / 24
        elif design == "1CP":
            sl = period_slice(ax, p, "12CP")
            i = int(np.argmax(s[pos[sl]]))
            w = np.zeros(sl.stop - sl.start)
            w[i] = 1.0
            return sl, w
        else:  # stress-weighted
            sl = period_slice(ax, p, "12CP")
            return sl, stress_weights(nl[pos[sl]])
        w = np.zeros(sl.stop - sl.start)
        ix = ax.get_indexer(pd.DatetimeIndex(starts)) - sl.start
        ok = (ix >= 0) & (ix < len(w))
        np.add.at(w, ix[ok], wgt)
        return sl, w

    def floor_of(design: str, a) -> float:
        kind = LLMBD[design]
        return FLOOR if kind == "adopted" else 1.0 if kind == "full" else FLOOR * (1 - a.flex_share)

    n_k = {"4CP": 4 * 1, "12CP": 12 * 2, "12CP-net": 12 * 2, "1CP": 1}
    rows = []
    for design in DESIGNS:
        for p in PERIODS:
            sl, w = determinant_weights(design, p, s1, nl1)
            seg = {a.name: prof[a.name][sl] for a in arch}
            d_sys = float(w @ s1_ax[sl])
            d_new = {a.name: float(w @ seg[a.name]) for a in arch}
            if design in LLMBD:
                bills = {a.name: max(floor_of(design, a), float(seg[a.name].max())) for a in arch}
                total = d_sys + new_mw * sum(bills[n] - d_new[n] for n in bills)
            else:
                bills = d_new
                total = d_sys
            rate = TCOS_2026 / total  # USD per MW-yr, no response
            # response of the new loads
            x = {}
            value_pub, value_pf = 0.0, 0.0
            if design in LLMBD:
                for a in arch:
                    f = floor_of(design, a)
                    cap = best_cap(seg[a.name], f, a.flex_share, rate, a.v)
                    xa = np.maximum(seg[a.name] - cap, 0.0)
                    gain = rate * (max(f, float(seg[a.name].max())) - max(f, cap))
                    val = gain - a.v * float(xa.sum() * DELTA_H)
                    x[a.name] = xa
                    value_pub += val
                    value_pf += val
            else:
                dens_real = rate * w / DELTA_H
                if design == "stress-weighted":
                    dens_pub = rate * expected_w[sl] / DELTA_H
                else:
                    dens_pub = rate * prob[design][sl] / (n_k[design] * DELTA_H)
                for a in arch:
                    depth = a.flex_share * seg[a.name]
                    xa = depth * (dens_pub > a.v)
                    xp = depth * (dens_real > a.v)
                    x[a.name] = xa
                    value_pub += float(((dens_real - a.v) * xa).sum() * DELTA_H)
                    value_pf += float(((dens_real - a.v) * xp).sum() * DELTA_H)
            x_total = new_mw * np.sum([x[n] for n in x], axis=0)
            # stress relief is measured over the whole October-September period for every design
            full = period_slice(ax, p, "12CP")
            x_full = np.zeros(full.stop - full.start)
            x_full[sl.start - full.start : sl.stop - full.start] = x_total
            nl_before = nl1_ax[full]
            o2 = top_mean(nl_before) - top_mean(nl_before - x_full)
            # after the response: reselect determinants, recompute the revenue-neutral split
            s2, nl2 = s1.copy(), nl1.copy()
            s2[pos[sl]] -= x_total
            nl2[pos[sl]] -= x_total
            sl2, w2 = determinant_weights(design, p, s2, nl2)
            seg2 = {n: seg[n] - x[n] for n in seg}
            d_sys2 = float(w2 @ s2[pos[sl2]])
            d_new2 = {n: float(w2 @ seg2[n]) for n in seg2}
            if design in LLMBD:
                bills2 = {a.name: max(floor_of(design, a), float(seg2[a.name].max())) for a in arch}
                total2 = d_sys2 + new_mw * sum(bills2[n] - d_new2[n] for n in bills2)
            else:
                bills2 = d_new2
                total2 = d_sys2
            new_bill = new_mw * sum(bills2.values())
            charges = cpalloc.allocate(
                {
                    "flat": FLAT_MW,
                    "block": BLOCK_MW,
                    "new": new_bill,
                    "residual": total2 - FLAT_MW - BLOCK_MW - new_bill,
                },
                TCOS_2026,
            ).charges_usd
            rows.append(
                {
                    "design": design,
                    "period": p,
                    "rate_no_response": rate,
                    "rate_after_response": TCOS_2026 / total2,
                    "o1_private_value": value_pub / flex_mw_per_cpd,
                    "o1_private_value_pf": value_pf / flex_mw_per_cpd,
                    "o2_stress_reduction_mw": o2,
                    "o3_flat_charge": float(charges["flat"]),
                    "o4_residual_charge": float(charges["residual"]),
                    "new_loads_charge": float(charges["new"]),
                    "new_loads_share": new_bill / total2,
                    "curtailed_gwh": float(x_total.sum() * DELTA_H / 1000.0),
                }
            )
            print(design, p, round(value_pub / flex_mw_per_cpd), round(o2), flush=True)
    s16 = pd.DataFrame(rows)

    # ---------- dominance over bootstrap draws of periods ----------
    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(PERIODS), size=(N_DRAWS, len(PERIODS)))

    def dominance(o1_col: str) -> pd.DataFrame:
        cols = {"o1": o1_col, **{k: k for k in OUTCOMES if k != "o1_private_value"}}
        signs = {"o1": 1, **{k: OUTCOMES[k] for k in OUTCOMES if k != "o1_private_value"}}
        mats = {}
        for design in DESIGNS:
            g = s16[s16["design"] == design].sort_values("period")
            mats[design] = np.column_stack(
                [signs[c] * g[col].to_numpy()[draws].mean(axis=1) for c, col in cols.items()]
            )
        out = []
        for a in DESIGNS:
            for b in DESIGNS:
                if a == b:
                    continue
                diff = mats[a] - mats[b]
                tol = 1e-9 * (np.abs(mats[a]) + np.abs(mats[b]) + 1.0)
                weak = (diff >= -tol).all(axis=1)
                strict = (diff > tol).any(axis=1)
                frac = float((weak & strict).mean())
                out.append(
                    {"design": a, "over": b, "share_of_draws": frac, "robust": frac >= DOMINANCE}
                )
        return pd.DataFrame(out)

    dom_pub = dominance("o1_private_value")
    dom_pf = dominance("o1_private_value_pf")
    point = (
        s16.groupby("design")[
            [
                *OUTCOMES,
                "o1_private_value_pf",
                "new_loads_share",
                "curtailed_gwh",
                "rate_no_response",
            ]
        ]
        .mean()
        .reindex(list(DESIGNS))
    )

    # rankings conditional on stated normative weights (outcomes scaled to [0, 1] across designs,
    # 1 = best), with the share of bootstrap draws in which each design ranks first
    weights = {
        "equal": (0.25, 0.25, 0.25, 0.25),
        "flexibility_first": (0.5, 1 / 6, 1 / 6, 1 / 6),
        "stress_relief_first": (1 / 6, 0.5, 1 / 6, 1 / 6),
        "steady_load_first": (1 / 6, 1 / 6, 0.5, 1 / 6),
        "summer_peaking_load_first": (1 / 6, 1 / 6, 1 / 6, 0.5),
    }
    cube = np.stack(
        [
            np.column_stack(
                [
                    sign
                    * s16[s16["design"] == d]
                    .sort_values("period")[col]
                    .to_numpy()[draws]
                    .mean(axis=1)
                    for col, sign in OUTCOMES.items()
                ]
            )
            for d in DESIGNS
        ]
    )  # designs x draws x outcomes
    lo, hi = cube.min(axis=0, keepdims=True), cube.max(axis=0, keepdims=True)
    scaled = (cube - lo) / np.where(hi > lo, hi - lo, 1.0)
    rankings = {}
    for name, wv in weights.items():
        score = scaled @ np.array(wv)  # designs x draws
        first = np.bincount(score.argmax(axis=0), minlength=len(DESIGNS)) / N_DRAWS
        rankings[name] = {
            "weights_o1_o2_o3_o4": [round(x, 4) for x in wv],
            "share_of_draws_ranked_first": {
                d: float(f) for d, f in zip(DESIGNS, first, strict=True) if f > 0
            },
        }

    def frontier(dom: pd.DataFrame) -> list[str]:
        beaten = set(dom.loc[dom["robust"], "over"])
        return [d for d in DESIGNS if d not in beaten]

    out = root / "results/e16"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "s16": out / "table_s16.csv",
        "dom": out / "dominance.csv",
        "dom_pf": out / "dominance_pf.csv",
    }
    s16.to_csv(files["s16"], index=False, float_format="%.4f")
    dom_pub.to_csv(files["dom"], index=False, float_format="%.4f")
    dom_pf.to_csv(files["dom_pf"], index=False, float_format="%.4f")
    results = {
        "status": {"all": "primary (designs other than 12CP+LLMBD are hypothetical)"},
        "mean_over_periods": point.round(4).to_dict(orient="index"),
        "robust_dominance_public": dom_pub[dom_pub["robust"]][
            ["design", "over", "share_of_draws"]
        ].to_dict(orient="records"),
        "robust_dominance_perfect_foresight": dom_pf[dom_pf["robust"]][
            ["design", "over", "share_of_draws"]
        ].to_dict(orient="records"),
        "not_robustly_dominated_public": frontier(dom_pub),
        "rankings_under_stated_weights_public": rankings,
        "not_robustly_dominated_perfect_foresight": frontier(dom_pf),
        "notes": [
            "Only the new large loads respond; existing load is held fixed.",
            "Curtailment is without recovery at each profile's E08 value of lost computing; "
            "deferrable profiles could capture more.",
            "Public information is weakest for the stress-weighted design (climatology) and "
            "approximate for 1CP (4CP model times a monthly climatology).",
            "Responses are open loop: determinants are reselected once after the response.",
            "Outcome directions encode stated normative positions (more private value and stress "
            "relief, lower charges for steady and for summer-peaking load); they conflict by "
            "construction, so no single design is declared optimal.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E16",
        config={
            "designs": list(DESIGNS),
            "periods": list(PERIODS),
            "new_gw": NEW_GW,
            "profiles": list(PROFILES),
            "block_mw": BLOCK_MW,
            "flat_mw": FLAT_MW,
            "floor": FLOOR,
            "depth_step": DEPTH_STEP,
            "top_share": TOP_SHARE,
            "n_draws": N_DRAWS,
            "seed": SEED,
            "dominance_share": DOMINANCE,
            "outcome_directions": OUTCOMES,
            "model": MODEL,
            "tcos_2026": TCOS_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(point.round(1).to_string())
    print("robust (public):", dom_pub[dom_pub["robust"]][["design", "over"]].to_numpy().tolist())
    print("not dominated (public):", frontier(dom_pub))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
