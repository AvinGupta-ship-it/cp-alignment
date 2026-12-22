"""E18: analytical limits and negative controls.

Part 1 runs the unit and property test suites of both packages and maps each E18 test to the
tests that carry it. Part 2 repeats the limits on the experiment pipeline with ERCOT data (E08
facility profiles, public information M2iso, test years 2018-2026, both rules):

  no response      zero curtailment, zero net value, and baseline charges equal to cpalloc's
                   coincident-peak charge at independently selected peaks;
  zero flexibility no curtailment under any information or contract;
  v -> infinity    no curtailment under any information or contract;
  constant price   with a flat price p the exposed schedule and value at v equal the hedged
                   ones at v - p;
  known peaks      public decisions given the realized peaks equal perfect foresight, and the
                   value equals the P6 closed form;
  flat load        P4 with ERCOT system demand: the 12CP/4CP charge ratio of a flat load is the
                   inverse ratio of the denominators, and exceeds one when the 12 monthly
                   window peaks average below the four summer interval peaks;
  floors           P2 on facility profiles (12CP demand <= rolling 30-min NCP <= 15-min NCP),
                   the LLMBD never set by the 12CP term alone, and P8 on real profiles: capping
                   by x saves min(x, NCP - 0.85 CPD), zero when the floor binds;
  deferral = loss  deferral without rebound capacity and without a deferral cost reproduces
                   curtailment without recovery;
  single customer  one customer pays TCOS under each rule and year;
  myopic = LP      the P6 rule equals the HiGHS LP optimum on every test month;
  enumeration      the pause MILP equals exhaustive enumeration on 16-interval segments around
                   real month peaks;
  gamma <= gamma*  P7 for the centralized optimum and for aggregate open-loop curtailment.

The incentive mass of each forecast model per calendar year (2018-2025, ratio to R) is
reported as a diagnostic. P3 gives R for probabilities conditioned on one information set. The
models give each day's probability given that day's information, so a year's mass equals R only
in expectation for calibrated probabilities; M0's pseudo-count adds about one over the number of
training years; the 09:00 stage excludes hours before the decision; "decision" combines the two
stages as the policies use them.
Decision: all checks pass; a failure blocks downstream experiments.
Outputs: results/validation/e18_report.json, results/validation/e18_tests.csv.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED

import cpalloc
from cpflex.aggregate.peaks import (
    centralized_min_max,
    month_windows,
    p7_floor,
    recomputed_peak,
)
from cpflex.decide.information import build_information
from cpflex.decide.lp import solve_month_lp, solve_month_milp
from cpflex.decide.simulate import (
    RuleInfo,
    analysis_axis,
    facility_demand,
    month_ledgers,
    run_deferral,
    run_lost,
)
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.flex.llmbd import capturable_depth
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
TCOS_2026 = 6_055_595_814.67
V = 100.0
CONST_PRICE = 40.0
COVERED_PROFILES = ("A1", "A2", "A3-24h", "A4", "A5")
D_MW = (1_000.0, 5_000.0)
ENERGY_HOURS = 8.0  # centralized energy budget per month, in hours at full capacity
SEGMENT = 16
SEG_MAX_INTERVALS = 5
SEG_MIN_RUN = 3

UNIT_MAP = {
    "P1 dilution invariance": [
        "test_p1_dilution_invariance",
        "test_density_matches_finite_difference_and_integrates_to_rate",
    ],
    "P2 non-binding 12CP term": [
        "test_p2_cp12_never_exceeds_ncp",
        "test_p2_counterexample_at_coarse_clock_resolution",
        "test_coarse_metering_bound",
    ],
    "P2' expanded interconnections": ["test_p2prime_expansion_derivative", "test_regime_helpers"],
    "P3 incentive mass": [
        "test_density_matches_finite_difference_and_integrates_to_rate",
        "test_expected_density_mass",
        "test_expected_incentive_mass_is_rate_over_n_times_probability",
    ],
    "P4 revenue-neutral rate ratio": ["test_p4_revenue_neutral_rate_ratio"],
    "P5 floors in the denominator": [
        "test_p5_floors_in_denominator",
        "test_dsp_billing_demand_adds_floor_excess",
    ],
    "P6 myopic optimality": [
        "test_p6_closed_form_value",
        "test_unconstrained_lp_reproduces_p6_rule",
    ],
    "P7 load-duration bound": [
        "test_centralized_optimum_respects_p7_and_its_limits",
        "test_energy_floor_brackets_the_centralized_optimum",
    ],
    "P8 piecewise-linear regimes": [
        "test_p8_piecewise_linear_capping_value",
        "test_regime_helpers",
    ],
    "P9 transfer neutrality": ["test_p9_transfer_neutrality", "test_conservation_and_relabeling"],
    "zero flexibility, v to infinity, known peaks": ["test_limiting_cases"],
    "deferral versus loss": [
        "test_deferral_ledger_reduces_to_interruptible_ledger_without_rebound",
        "test_without_rebound_capacity_work_is_abandoned_when_worth_it",
    ],
    "single customer pays TCOS": ["test_single_customer_pays_tcos"],
    "myopic closed form equals LP": ["test_unconstrained_lp_reproduces_p6_rule"],
    "enumeration equals MILP": ["test_milp_matches_exhaustive_enumeration"],
    "gamma <= gamma*": ["test_centralized_optimum_respects_p7_and_its_limits"],
}


def run_unit_tests(root: Path) -> pd.DataFrame:
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = Path(tmp) / "junit.xml"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "packages",
                "-q",
                "-p",
                "no:cacheprovider",
                f"--junitxml={xml_path}",
            ],
            cwd=root,
            check=False,
            capture_output=True,
        )
        tree = ET.parse(xml_path)
    rows = []
    for case in tree.iter("testcase"):
        outcome = "passed"
        for tag in ("failure", "error", "skipped"):
            if case.find(tag) is not None:
                outcome = {"failure": "failed", "error": "error", "skipped": "skipped"}[tag]
        name = case.get("name", "")
        module = case.get("classname", "").replace(".", "/")
        rows.append(
            {"module": module, "test": name, "function": name.split("[")[0], "outcome": outcome}
        )
    return pd.DataFrame(rows)


def check(name: str, passed: bool, **detail: object) -> dict:
    return {"check": name, "passed": bool(passed), **detail}


def year_bounds(year: int, months: tuple[int, int]) -> tuple[pd.Timestamp, pd.Timestamp]:
    lo = pd.Timestamp(year=year if months[0] <= months[1] else year - 1, month=months[0], day=1)
    hi = pd.Timestamp(year=year, month=months[1], day=1) + pd.offsets.MonthBegin(1)
    return (lo.tz_localize(TZ).tz_convert("UTC"), hi.tz_localize(TZ).tz_convert("UTC"))


def milp_brute(c: np.ndarray, depth: float) -> float:
    n = len(c)
    z = np.array(list(itertools.product((0, 1), repeat=n)), dtype=np.int8)
    ok = z.sum(axis=1) <= SEG_MAX_INTERVALS
    prev = np.concatenate([np.zeros((len(z), 1), np.int8), z[:, :-1]], axis=1)
    starts = (z == 1) & (prev == 0)
    for t in range(n):
        for tau in range(t + 1, min(t + SEG_MIN_RUN, n)):
            ok &= ~(starts[:, t] & (z[:, tau] == 0))
    vals = (z[ok] @ c) * depth * DELTA_H
    return float(max(vals.max(), 0.0))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()

    # Part 1: unit and property tests
    tests = run_unit_tests(root)
    tests["e18_checks"] = tests["function"].map(
        lambda f: "; ".join(k for k, v in UNIT_MAP.items() if f in v)
    )
    unit = []
    for k, funcs in UNIT_MAP.items():
        sel = tests[tests["function"].isin(funcs)]
        found = set(sel["function"])
        unit.append(
            check(
                k,
                len(found) == len(set(funcs)) and (sel["outcome"] == "passed").all(),
                tests=int(len(sel)),
                missing=sorted(set(funcs) - found),
            )
        )
    suite = check(
        "full test suite",
        (tests["outcome"] == "passed").all(),
        tests=int(len(tests)),
        failed=int((tests["outcome"] != "passed").sum()),
    )

    # Part 2: pipeline controls with ERCOT data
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
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    specs = root / "specs/rules"
    rules = {r: (cpalloc.load_cp(specs / s), k) for r, (s, k, _) in RULES.items()}
    floor_rule = cpalloc.load_floor(specs / "ercot_llmbd_2026.yaml")
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    base = {a.name: a for a in E08_ARCHETYPES}
    a4 = base["A4"]
    l0 = {n: facility_demand(base[n], ax, weather, E08_SEED) for n in COVERED_PROFILES}
    infos = {}
    for rname, (_, k, n) in RULES.items():
        infos[rname] = RuleInfo(
            rname, k, n, ax, windows[rname], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
        )
    periods = {"4CP": (range(2018, 2027), (6, 9)), "12CP": (range(2019, 2027), (10, 9))}
    controls = []

    def net_total(info: RuleInfo, arch, x, exposed: bool, v: float) -> float:
        rows = month_ledgers(arch, info, l0["A4"], x, np.zeros_like(x), x, exposed, v)
        return float(sum(r["net"] for r in rows))

    for rname, info in infos.items():
        rule, _ = rules[rname]
        yrs, months = periods[rname]
        # no response
        none = replace(a4, policy="none")
        x0 = run_lost(none, info, l0["A4"], True, False, V)[0]
        rows = month_ledgers(none, info, l0["A4"], x0, x0, x0, True, V)
        nets = [abs(r["net"]) for r in rows]
        load = pd.Series(l0["A4"], index=ax)
        rel = []
        for y in yrs:
            peaks = cpalloc.select_peaks(demand, rule, y)
            direct = cpalloc.cp_charge(load, peaks, RATE_2026 / 1000.0)
            lo, hi = year_bounds(y, months)
            mine = sum(
                r["charge_base"]
                for r in rows
                if lo
                <= pd.Timestamp(year=int(r["year"]), month=int(r["month"]), day=1)
                .tz_localize(TZ)
                .tz_convert("UTC")
                < hi
            )
            rel.append(abs(mine - direct) / direct)
        controls.append(
            check(
                f"{rname}: no response equals baseline",
                x0.max() == 0 and max(nets) <= 1e-9 and max(rel) <= 1e-9,
                max_abs_net=float(max(nets)),
                max_rel_charge_gap=float(max(rel)),
                periods=len(rel),
            )
        )
        # zero flexibility and v -> infinity
        flat = replace(a4, flex_share=0.0)
        zero = [
            run_lost(flat, info, l0["A4"], e, p, V)[0].max()
            for e in (False, True)
            for p in (False, True)
        ]
        big = [
            run_lost(a4, info, l0["A4"], e, p, 1e15)[0].max()
            for e in (False, True)
            for p in (False, True)
        ]
        controls.append(check(f"{rname}: zero flexibility", max(zero) == 0))
        controls.append(check(f"{rname}: v to infinity", max(big) == 0))
        # constant price
        flat_info = copy.copy(info)
        flat_info.rt = np.full(len(ax), CONST_PRICE)
        flat_info.dam = np.full(len(ax), CONST_PRICE)
        xe = run_lost(a4, flat_info, l0["A4"], True, False, V)[0]
        xh = run_lost(a4, flat_info, l0["A4"], False, False, V - CONST_PRICE)[0]
        ne = net_total(flat_info, a4, xe, True, V)
        nh = net_total(flat_info, a4, xh, False, V - CONST_PRICE)
        controls.append(
            check(
                f"{rname}: constant price shifts v",
                np.array_equal(xe, xh) and abs(ne - nh) <= 1e-6 * max(1.0, abs(nh)),
                net_exposed=ne,
                net_hedged_shifted=nh,
            )
        )
        # known peaks equal perfect foresight; value equals the P6 closed form
        known = copy.copy(info)
        known.pi_my = info.pi_real.copy()
        xk = run_lost(a4, known, l0["A4"], False, False, V)[0]
        xp = run_lost(a4, info, l0["A4"], False, True, V)[0]
        in_month = np.zeros(len(ax), dtype=bool)
        for i0, i1 in info.month_slices.values():
            in_month[i0:i1] = True
        depth = a4.flex_share * l0["A4"]
        closed = float((np.maximum(info.pi_real - V, 0.0) * depth)[in_month].sum() * DELTA_H)
        npf = net_total(info, a4, xp, False, V)
        controls.append(
            check(
                f"{rname}: known peaks equal perfect foresight",
                np.array_equal(xk, xp) and abs(npf - closed) <= 1e-6 * closed,
                net_pf=npf,
                closed_form=closed,
            )
        )
        # deferral without rebound capacity or deferral cost equals loss
        a3 = replace(base["A3-24h"], defer_cost=0.0)
        xd = run_deferral(a3, info, l0["A3-24h"], False, False, V, rebound_cap=np.zeros(len(ax)))[0]
        xl = run_lost(replace(a3, policy="my"), info, l0["A3-24h"], False, False, V)[0]
        decisive = np.abs(info.pi_my - V) > 1e-3
        gap = float(np.abs(xd - xl)[decisive].max())
        controls.append(
            check(
                f"{rname}: deferral without rebound equals loss",
                gap <= 1e-6,
                max_gap_mw_per_mw=gap,
                energy_deferral=float(xd.sum() * DELTA_H),
                energy_loss=float(xl.sum() * DELTA_H),
            )
        )
        # myopic equals LP on every month
        worst_obj, worst_x = 0.0, 0.0
        for i0, i1 in info.month_slices.values():
            coef = info.pi_my[i0:i1] - V
            xlp, rec = solve_month_lp(coef, depth[i0:i1])
            closed_m = float((np.maximum(coef, 0.0) * depth[i0:i1]).sum() * DELTA_H)
            got = float((coef * xlp).sum() * DELTA_H)
            worst_obj = max(worst_obj, abs(got - closed_m) / max(1.0, closed_m))
            dec = np.abs(coef) > 1e-4
            rule_x = np.where(coef > 0, depth[i0:i1], 0.0)
            if dec.any():
                worst_x = max(worst_x, float(np.abs(xlp - rule_x)[dec].max()))
        controls.append(
            check(
                f"{rname}: myopic rule equals LP",
                worst_obj <= 1e-7 and worst_x <= 1e-7,
                months=len(info.month_slices),
                max_rel_objective_gap=worst_obj,
                max_decisive_gap=worst_x,
            )
        )
        # enumeration equals MILP around the largest month peaks
        mws = month_windows(
            windows[rname][windows[rname]["year"].isin(list(TEST_YEARS))], ax, info.k
        )
        top = sorted(mws, key=lambda m: -m.peak_value)[:6]
        gaps = []
        for m in top:
            c0 = int(m.start_pos[m.peak]) - SEGMENT // 2
            coef = info.pi_my[c0 : c0 + SEGMENT] - V
            _, rec = solve_month_milp(
                coef, 1.0, max_intervals=SEG_MAX_INTERVALS, min_run=SEG_MIN_RUN
            )
            gaps.append(abs(rec.objective - milp_brute(coef, 1.0)))
        controls.append(
            check(
                f"{rname}: enumeration equals MILP",
                max(gaps) <= 1e-6,
                segments=len(gaps),
                max_gap=float(max(gaps)),
            )
        )
        # gamma <= gamma*: centralized optimum and open-loop aggregate curtailment
        x_unit = run_lost(a4, info, l0["A4"], False, False, V)[0]
        viol_c, viol_o, n_m = 0, 0, 0
        for m in mws:
            for d in D_MW:
                n_m += 1
                theta_c = centralized_min_max(m, d, d * ENERGY_HOURS)
                viol_c += int(theta_c < p7_floor(m, d, d * ENERGY_HOURS) - 1e-6)
                x_agg = d * x_unit
                _, v_new = recomputed_peak(m, -x_agg)
                lo, hi = int(m.start_pos.min()), int(m.start_pos.max()) + m.k
                energy = float(x_agg[lo:hi].sum() * DELTA_H)
                cap = float(x_agg[lo:hi].max())
                bound = m.peak_value - p7_floor(m, cap, energy)
                viol_o += int(m.peak_value - v_new > bound + 1e-6)
        controls.append(
            check(
                f"{rname}: gamma <= gamma*",
                viol_c == 0 and viol_o == 0,
                month_capacity_pairs=n_m,
                centralized_violations=viol_c,
                open_loop_violations=viol_o,
            )
        )
        # single customer pays TCOS
        worst = 0.0
        for y in yrs:
            b = cpalloc.coincident_demand(demand, cpalloc.select_peaks(demand, rule, y))
            a = cpalloc.allocate({"ercot": b * 1000.0}, TCOS_2026)
            worst = max(worst, abs(float(a.charges_usd["ercot"]) - TCOS_2026) / TCOS_2026)
        controls.append(
            check(f"{rname}: single customer pays TCOS", worst <= 1e-12, max_rel_gap=worst)
        )

    # flat load (P4) with ERCOT demand
    p4_rows = []
    r4, r12 = rules["4CP"][0], rules["12CP"][0]
    for y in range(2019, 2027):
        pk4, pk12 = cpalloc.select_peaks(demand, r4, y), cpalloc.select_peaks(demand, r12, y)
        sb4, sb12 = cpalloc.coincident_demand(demand, pk4), cpalloc.coincident_demand(demand, pk12)
        flat_mw = 100.0
        charges = {}
        for name, sb in (("4CP", sb4), ("12CP", sb12)):
            a = cpalloc.allocate({"flat": flat_mw, "rest": sb - flat_mw}, TCOS_2026)
            charges[name] = float(a.charges_usd["flat"])
        cond = sb12 < sb4
        p4_rows.append(
            {
                "year": y,
                "sum_b_4cp_mw": sb4,
                "sum_b_12cp_mw": sb12,
                "charge_ratio_12_over_4": charges["12CP"] / charges["4CP"],
                "inverse_denominator_ratio": sb4 / sb12,
                "condition": cond,
                "higher_under_12cp": charges["12CP"] > charges["4CP"],
            }
        )
    p4 = pd.DataFrame(p4_rows)
    controls.append(
        check(
            "flat load: P4 with ERCOT demand",
            bool(
                np.allclose(
                    p4["charge_ratio_12_over_4"], p4["inverse_denominator_ratio"], rtol=1e-12
                )
                and (~p4["condition"] | p4["higher_under_12cp"]).all()
            ),
            years=int(len(p4)),
            condition_years=int(p4["condition"].sum()),
            ratio_range=[
                float(p4["charge_ratio_12_over_4"].min()),
                float(p4["charge_ratio_12_over_4"].max()),
            ],
        )
    )

    # floors: P2 on facility profiles, LLMBD terms and P8 on real profiles
    mask12 = infos["12CP"].peak
    p2_viol, cp12_only, p8_gap, n_py = 0, 0, 0.0, 0
    floor_cases = {"binding": 0, "nonbinding": 0}
    for name in COVERED_PROFILES:
        for p in range(2019, 2027):
            lo, hi = year_bounds(p, (10, 9))
            i0, i1 = ax.searchsorted(lo), ax.searchsorted(hi)
            for scale_to in (None, 0.80):
                seg = l0[name][i0:i1].copy()
                if scale_to is not None:
                    seg *= scale_to / seg.max()
                m = mask12[i0:i1]

                def terms(s: np.ndarray, m: np.ndarray = m) -> tuple[float, float, float]:
                    d12 = float(s[m].sum() / m.sum())
                    pair = 0.5 * (s[1:] + s[:-1])
                    return d12, float(pair.max()), float(s.max())

                d12, ncp30, ncp15 = terms(seg)
                n_py += 1
                p2_viol += int(d12 > ncp30 + 1e-12 or ncp30 > ncp15 + 1e-12)
                res = cpalloc.llmbd_new_interconnection(
                    floor_rule, contracted_peak_demand=1.0, ncp=ncp15, cp12=d12
                )
                cp12_only += int(res.binding == ("cp12",))
                floor_cases["binding" if ncp15 <= 0.85 else "nonbinding"] += 1
                for x in (0.02, 0.05, 0.10, 0.20):
                    capped = np.minimum(seg, ncp15 - x)
                    d12c, _, ncpc = terms(capped)
                    after = cpalloc.llmbd_new_interconnection(
                        floor_rule, contracted_peak_demand=1.0, ncp=ncpc, cp12=d12c
                    ).value
                    saving = res.value - after
                    p8_gap = max(p8_gap, abs(saving - min(x, capturable_depth(ncp15))))
    controls.append(
        check(
            "floors: P2, LLMBD terms and P8 on facility profiles",
            p2_viol == 0 and cp12_only == 0 and p8_gap <= 1e-12,
            profile_periods=n_py,
            p2_violations=p2_viol,
            cp12_only_binding=cp12_only,
            max_p8_gap=p8_gap,
            **floor_cases,
        )
    )

    # diagnostic: expected incentive mass per model and stage (ratio to R)
    mass = {}
    for rname, (_, k, n) in RULES.items():
        for model in ("M0", "M2", "M2iso"):
            info_m = (
                infos[rname]
                if model == MODEL
                else RuleInfo(
                    rname,
                    k,
                    n,
                    ax,
                    windows[rname],
                    staged,
                    dam,
                    rt,
                    RATE_2026,
                    model,
                    BUDGETS,
                    TEST_YEARS,
                )
            )
            local_year = ax.tz_convert(TZ).year.to_numpy()
            stages = (
                ("day_ahead", info_m.pi_ah),
                ("day_of", info_m.pi_of),
                ("decision", info_m.pi_my),
            )
            for stage, arr in stages:
                ratios = [
                    float(arr[local_year == y].sum() * DELTA_H / RATE_2026)
                    for y in range(2018, 2026)
                ]
                mass[f"{rname}/{model}/{stage}"] = {
                    "mean": float(np.mean(ratios)),
                    "median": float(np.median(ratios)),
                    "min": float(min(ratios)),
                    "max": float(max(ratios)),
                }

    all_checks = [suite, *unit, *controls]
    verdict = "all pass" if all(c["passed"] for c in all_checks) else "failures"
    out = root / "results/validation"
    out.mkdir(parents=True, exist_ok=True)
    files = {"tests": out / "e18_tests.csv", "p4": out / "e18_flat_load_p4.csv"}
    tests.to_csv(files["tests"], index=False)
    p4.to_csv(files["p4"], index=False, float_format="%.6f")
    write_sidecar(
        root,
        out,
        experiment="E18",
        config={
            "v": V,
            "constant_price": CONST_PRICE,
            "covered_profiles": list(COVERED_PROFILES),
            "d_mw": list(D_MW),
            "energy_hours": ENERGY_HOURS,
            "segment": SEGMENT,
            "segment_max_intervals": SEG_MAX_INTERVALS,
            "segment_min_run": SEG_MIN_RUN,
            "model": MODEL,
            "rate_2026": RATE_2026,
            "tcos_2026": TCOS_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results={"verdict": verdict, "checks": all_checks, "incentive_mass_ratio_diagnostic": mass},
        name="e18_report.json",
    )
    for c in all_checks:
        print(("PASS " if c["passed"] else "FAIL ") + c["check"])
    print(verdict)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
