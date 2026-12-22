"""E13: aggregate displacement of recomputed peaks and fixed points (H4, H5).

Population. D GW of flexible capacity (D = 1, 2, 5, 10, 20) of one of three mixes, using E08's
facility profiles and public information (M2iso, two decisions a day, EIA-930, test years
2018-2026):
  interruptible   A4 (P6 rule at v = $100/MWh, fixed-price contract), curtailing its flexible
                  share; one flexible MW curtails l0_t / max l0 at a curtailed interval;
  deferrable      A3 with a 24-hour deadline (receding-horizon LP), with rebound;
  blend           half of each.
Baselines. B0: the historical proxy path. B1 and B2 add back ERCOT's published peak-day
reductions (1,501 MW of 4CP response; 4,652 MW including crypto-mining reductions; E04) with an
assumed shape: 15:00-19:00 on summer weekdays whose baseline daily maximum window is within 3 %
of the month's peak window.
Aggregation modes.
  open loop      every agent acts on the public forecast of the baseline and ignores others;
  fixed point    (interruptible population, B0) agents re-evaluate the same fitted models
                 with forecasts and running maxima that include the expected aggregate change
                 (cpflex.aggregate.response), with revenue-neutral rate feedback per test year;
                 damped iteration (lambda 0.5) until the expected change moves by less than
                 1 MW, at most 200 iterations, from five initializations (none, the open-loop
                 response, three random scalings of it); repeated decision patterns are
                 reported as cycles;
  centralized    the monthly min-max LP with the same capacity and the open-loop mix's
                 curtailed energy (upper bound on attainable reduction).
Measures per month. gamma = reduction of the recomputed window maximum / aggregate MW curtailed
in the originally identified peak window (months with curtailment there); gamma over D; the P7
bound gamma* = (peak - theta*) / D with theta* from the capacity used and the energy curtailed;
timing shift; whether rebound sets the new peak.
Decisions. H5 (prespecified configuration: interruptible, B0, open loop, 12CP, D = 5 GW):
supported if the shoulder-minus-summer difference of mean gamma is negative with a 90 % interval
(year bootstrap) excluding zero and both means are below 0.7; contradicted if the difference is
positive with an interval excluding zero. Zero cases of a reduction above the P7 bound. H4:
budgets of 20, 50, 100 and 200 curtailment hours a year allocated by the public densities
(threshold from the previous test year), facility profiles of A1, A4, A5 and a flat load;
supported if, in the median, more than 40 % of 12CP curtailment hours fall outside
June-September and psi (summer-peak reduction under 12CP over that under 4CP, both at the
summer monthly peak windows) is below 0.8; contradicted if median psi is at least 1. psi
measured at the 4CP intervals is reported as a sensitivity (each yardstick favours the rule
whose peak definition it uses). Fixed-point runs also report how many intervals changed
decision during the last ten iterations.
"""

from __future__ import annotations

import argparse
import multiprocessing as mp
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED

import cpalloc
from cpflex.aggregate import (
    MonthWindows,
    centralized_min_max,
    month_windows,
    p7_floor,
    recomputed_peak,
)
from cpflex.aggregate.peaks import window_means
from cpflex.aggregate.response import ResponseAwareInfo
from cpflex.decide.information import build_information
from cpflex.decide.simulate import RuleInfo, analysis_axis, facility_demand, run_deferral
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.forecast.daily import MONTH_CLASS
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
D_GW = (1.0, 2.0, 5.0, 10.0, 20.0)
V_INTERRUPTIBLE = 100.0
ADD_BACK_MW = {"B0": 0.0, "B1": 1501.0, "B2": 4652.0}
ADD_BACK_HOURS = (15, 19)
ALERT_SHARE = 0.97
LAMBDA = 0.5
TOL_MW = 1.0
MAX_ITER = 200
N_INIT = 5
N_BOOT = 2000
BUDGETS_H = (20, 50, 100, 200)
H4_PROFILES = ("A1", "A4", "A5")
H5_D = 5.0
SEED = 58013

_CTX: dict = {}


def add_back(ax: pd.DatetimeIndex, months: list[MonthWindows], mw_total: float) -> np.ndarray:
    """Assumed shape of historical peak-day response, added back to the baseline."""
    out = np.zeros(len(ax))
    if mw_total == 0:
        return out
    local = ax.tz_convert(TZ)
    day = local.tz_localize(None).normalize()
    hour = local.hour.to_numpy()
    weekday = local.day_of_week.to_numpy() < 5
    for m in months:
        if m.month not in (6, 7, 8, 9):
            continue
        starts = ax[m.start_pos]
        win_day = starts.tz_convert(TZ).tz_localize(None).normalize()
        daily = pd.Series(m.value, index=win_day).groupby(level=0).max()
        alert_days = daily.index[daily >= ALERT_SHARE * m.peak_value]
        sel = (
            day.isin(alert_days)
            & weekday
            & (hour >= ADD_BACK_HOURS[0])
            & (hour < ADD_BACK_HOURS[1])
        )
        out[sel] = mw_total
    return out


def shifted(months: list[MonthWindows], extra: np.ndarray) -> list[MonthWindows]:
    """Month windows on the baseline plus a fixed axis change (add-back)."""
    out = []
    for m in months:
        v = m.value + window_means(extra, m)
        out.append(MonthWindows(m.year, m.month, m.k, m.start_pos, v, int(np.argmax(v))))
    return out


def month_metrics(m: MonthWindows, change: np.ndarray, x_agg: np.ndarray, d_mw: float) -> dict:
    i_new, v_new = recomputed_peak(m, change)
    reduction = m.peak_value - v_new
    pos = m.start_pos[m.peak]
    at_peak = float(x_agg[pos : pos + m.k].mean())
    lo, hi = int(m.start_pos.min()), int(m.start_pos.max()) + m.k
    energy = float(x_agg[lo:hi].sum() * 0.25)
    cap_used = float(x_agg[lo:hi].max()) if hi > lo else 0.0
    theta_star = p7_floor(m, cap_used, energy)
    new_pos = m.start_pos[i_new]
    rebound_set = bool((change[new_pos : new_pos + m.k] > 1e-6).any())
    return {
        "year": m.year,
        "month": m.month,
        "month_class": MONTH_CLASS[m.month],
        "d_mw": d_mw,
        "peak_mw": m.peak_value,
        "new_peak_mw": v_new,
        "reduction_mw": reduction,
        "curtailed_at_peak_mw": at_peak,
        "gamma": reduction / at_peak if at_peak > 1.0 else np.nan,
        "gamma_over_d": reduction / d_mw,
        "bound_reduction_mw": m.peak_value - theta_star,
        "gamma_star": (m.peak_value - theta_star) / d_mw,
        "bound_violation": bool(reduction > m.peak_value - theta_star + 1e-6),
        "energy_mwh": energy,
        "capacity_used_mw": cap_used,
        "moved": bool(i_new != m.peak),
        "shift_hours": float((new_pos - pos) * 0.25),
        "rebound_set": rebound_set,
    }


def open_loop_task(t: tuple) -> list[dict]:
    rname, mix, baseline = t
    months = _CTX["months_base"][(rname, baseline)]
    x_unit, y_unit = _CTX["units"][(rname, mix)]
    rows = []
    for d in D_GW:
        x_agg = d * 1000.0 * x_unit
        change = -x_agg + d * 1000.0 * y_unit
        for m in months:
            rec = month_metrics(m, change, x_agg, d * 1000.0)
            if baseline == "B0" or mix == "interruptible":
                theta_c = centralized_min_max(m, d * 1000.0, rec["energy_mwh"])
                rec["centralized_reduction_mw"] = m.peak_value - theta_c
                # the P7 bound at the same capacity and energy must hold for the LP optimum
                rec["centralized_violation"] = bool(
                    theta_c < p7_floor(m, d * 1000.0, rec["energy_mwh"]) - 1e-6
                )
            rows.append(
                {
                    "mode": "open_loop",
                    "rule": rname,
                    "mix": mix,
                    "baseline": baseline,
                    "d_gw": d,
                    **rec,
                }
            )
    print("open loop", rname, mix, baseline, flush=True)
    return rows


def year_rate_factor(
    ra: ResponseAwareInfo, months: list[MonthWindows], change: np.ndarray, years_of_axis: np.ndarray
) -> np.ndarray:
    """Revenue-neutral rate factor R'/R per interval: baseline mean of monthly peaks over the
    adjusted mean, by test year."""
    base: dict[int, list[float]] = {}
    new: dict[int, list[float]] = {}
    for m in months:
        base.setdefault(m.year, []).append(m.peak_value)
        new.setdefault(m.year, []).append(recomputed_peak(m, change)[1])
    factor = {y: float(np.mean(base[y]) / np.mean(new[y])) for y in base}
    return np.array([factor.get(int(y), 1.0) for y in years_of_axis])


def fixed_point_task(t: tuple) -> dict:
    rname, d, init = t
    ra: ResponseAwareInfo = _CTX["ra"][rname]
    months = _CTX["months_base"][(rname, "B0")]
    shape = _CTX["shape_interruptible"]
    years = _CTX["axis_year"]
    d_mw = d * 1000.0

    def phi(expected: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        factor = year_rate_factor(ra, months, expected, years)
        dens = ra.densities(expected, RATE_2026) * factor
        mask = dens > V_INTERRUPTIBLE
        return -d_mw * shape * mask, mask, factor

    open_resp, _, _ = phi(np.zeros(len(shape)))
    rng = np.random.default_rng(np.random.SeedSequence([SEED, int(d * 10), init, len(rname)]))
    if init == 0:
        expected = np.zeros(len(shape))
    elif init == 1:
        expected = open_resp.copy()
    else:
        expected = open_resp * rng.uniform(0.0, 1.0, len(shape))
    hashes: list[int] = []
    recent: list[np.ndarray] = []
    status, iterations, period, move = "max_iter", 0, 0, float("inf")
    while iterations < MAX_ITER:
        iterations += 1
        resp, mask, factor = phi(expected)
        new = (1 - LAMBDA) * expected + LAMBDA * resp
        move = float(np.abs(new - expected).max())
        expected = new
        hashes.append(hash(np.packbits(mask).tobytes()))
        recent = [*recent[-9:], mask]
        if move < TOL_MW:
            status = "converged"
            break
        period = next(
            (
                p
                for p in range(2, 11)
                if len(hashes) >= 3 * p + 1
                and all(hashes[-1 - j] == hashes[-1 - j - p] for j in range(2 * p + 1))
            ),
            0,
        )
        if period:  # decision pattern repeating with this period for three periods
            status = "cycle"
            break
    realized, mask, factor = phi(expected)
    x_agg = -realized
    stack = np.vstack(recent)
    flipping = int((stack.any(axis=0) & ~stack.all(axis=0)).sum())
    rows = [
        {
            "mode": "fixed_point",
            "rule": rname,
            "mix": "interruptible",
            "baseline": "B0",
            "d_gw": d,
            "init": init,
            **month_metrics(m, realized, x_agg, d_mw),
        }
        for m in months
    ]
    print("fixed point", rname, d, init, status, iterations, flush=True)
    return {
        "rows": rows,
        "status": {
            "rule": rname,
            "d_gw": d,
            "init": init,
            "status": status,
            "iterations": iterations,
            "cycle_period": period,
            "final_move_mw": move,
            "intervals_flipping_last10": flipping,
            "intervals_curtailed": int(mask.sum()),
            "flip_share": flipping / max(int(mask.sum()), 1),
            "rate_factor_mean": float(np.mean(np.unique(factor))),
        },
        "mask_hash": hash(np.packbits(mask).tobytes()),
        "expected": expected.astype(np.float32),
    }


def h5_decision(df: pd.DataFrame, rng) -> dict:
    g = df[
        (df["mode"] == "open_loop")
        & (df["mix"] == "interruptible")
        & (df["baseline"] == "B0")
        & (df["rule"] == "12CP")
        & (df["d_gw"] == H5_D)
    ]
    g = g.dropna(subset=["gamma"])
    sh, su = g[g["month_class"] == "shoulder"], g[g["month_class"] == "summer"]
    years = sorted(g["year"].unique())
    diffs = []
    for _ in range(N_BOOT):
        ys = rng.choice(years, size=len(years), replace=True)
        a = pd.concat([sh[sh["year"] == y] for y in ys])["gamma"]
        b = pd.concat([su[su["year"] == y] for y in ys])["gamma"]
        if len(a) and len(b):
            diffs.append(float(a.mean() - b.mean()))
    lo, hi = np.quantile(diffs, [0.05, 0.95])
    m_sh, m_su = float(sh["gamma"].mean()), float(su["gamma"].mean())
    below = m_sh < 0.7 and m_su < 0.7
    if hi < 0 and below:
        verdict = "supported"
    elif lo > 0:
        verdict = "contradicted"
    else:
        verdict = "inconclusive"
    return {
        "verdict": verdict,
        "mean_gamma_shoulder": m_sh,
        "mean_gamma_summer": m_su,
        "difference": m_sh - m_su,
        "difference_lo90": float(lo),
        "difference_hi90": float(hi),
        "months_shoulder": int(len(sh)),
        "months_summer": int(len(su)),
        "months_without_curtailment_at_peak": int(
            (
                df[
                    (df["mode"] == "open_loop")
                    & (df["mix"] == "interruptible")
                    & (df["baseline"] == "B0")
                    & (df["rule"] == "12CP")
                    & (df["d_gw"] == H5_D)
                ]["gamma"].isna()
            ).sum()
        ),
    }


def h4(
    infos: dict[str, RuleInfo],
    l0s: dict[str, np.ndarray],
    flex: dict[str, float],
    ax: pd.DatetimeIndex,
) -> tuple[pd.DataFrame, dict]:
    local = ax.tz_convert(TZ)
    year = local.year.to_numpy()
    month = local.month.to_numpy()
    summer = np.isin(month, (6, 7, 8, 9))
    peak12 = infos["12CP"].peak & summer  # summer monthly peak windows (12CP)
    peak4 = infos["4CP"].peak & summer  # 4CP intervals (sensitivity yardstick)
    rows = []
    for prof, l0 in l0s.items():
        depth = flex[prof] * l0
        for budget in BUDGETS_H:
            out = {}
            for rname in ("4CP", "12CP"):
                dens = infos[rname].pi_my
                mask = np.zeros(len(ax), dtype=bool)
                for y in range(TEST_YEARS.start + 1, TEST_YEARS.stop):
                    prev = dens[year == y - 1]
                    n = int(budget * 4)
                    tau = np.sort(prev)[::-1][min(n, len(prev) - 1)] if n < len(prev) else 0.0
                    sel = year == y
                    mask[sel] = dens[sel] > tau
                ev = year >= TEST_YEARS.start + 1
                x = depth * mask
                out[rname] = {
                    "hours": float(mask[ev].sum() / 4 / (TEST_YEARS.stop - TEST_YEARS.start - 1)),
                    "share_outside_summer": float(
                        (mask & ev & ~summer).sum() / max((mask & ev).sum(), 1)
                    ),
                    "summer_peak_reduction": float(x[peak12 & ev].sum() / 2),
                    "reduction_at_4cp_intervals": float(x[peak4 & ev].sum()),
                }
            rows.append(
                {
                    "profile": prof,
                    "budget_h": budget,
                    "hours_4cp": out["4CP"]["hours"],
                    "hours_12cp": out["12CP"]["hours"],
                    "share_outside_summer_12cp": out["12CP"]["share_outside_summer"],
                    "share_outside_summer_4cp": out["4CP"]["share_outside_summer"],
                    "psi": out["12CP"]["summer_peak_reduction"]
                    / out["4CP"]["summer_peak_reduction"]
                    if out["4CP"]["summer_peak_reduction"] > 0
                    else np.nan,
                    "psi_at_4cp_intervals": out["12CP"]["reduction_at_4cp_intervals"]
                    / out["4CP"]["reduction_at_4cp_intervals"]
                    if out["4CP"]["reduction_at_4cp_intervals"] > 0
                    else np.nan,
                }
            )
    t = pd.DataFrame(rows)
    share, psi = float(t["share_outside_summer_12cp"].median()), float(t["psi"].median())
    verdict = (
        "supported"
        if share > 0.4 and psi < 0.8
        else "contradicted"
        if psi >= 1.0
        else "inconclusive"
    )
    return t, {
        "verdict": verdict,
        "median_share_outside_summer": share,
        "median_psi": psi,
        "median_psi_at_4cp_intervals_sensitivity": float(t["psi_at_4cp_intervals"].median()),
        "configurations": int(len(t)),
    }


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
    fits: dict = {}
    windows, staged = build_information(
        demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS, fits_out=fits
    )
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    base = {a.name: a for a in E08_ARCHETYPES}
    l0 = {
        name: facility_demand(base[name], ax, weather, E08_SEED)
        for name in ("A1", "A3-24h", "A4", "A5")
    }
    infos, ras, months_base, units = {}, {}, {}, {}
    validation = {}
    shape = l0["A4"] / l0["A4"].max()
    for rname, (_, k, n) in RULES.items():
        info = RuleInfo(
            rname, k, n, ax, windows[rname], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
        )
        infos[rname] = info
        mws = month_windows(windows[rname][windows[rname]["year"].isin(list(TEST_YEARS))], ax, k)
        ra = ResponseAwareInfo(
            k,
            n,
            ax,
            mws,
            {
                "day_ahead_1500": fits[(rname, "day_ahead_1500")],
                "day_of_0900": fits[(rname, "day_of_0900")],
            },
        )
        ras[rname] = ra
        zero = ra.densities(np.zeros(len(ax)), RATE_2026)
        validation[rname] = float(np.abs(zero - info.pi_my).max())
        if validation[rname] > 1e-6:
            raise AssertionError(f"response-aware densities differ at zero response ({rname})")
        for b, mw in ADD_BACK_MW.items():
            months_base[(rname, b)] = shifted(mws, add_back(ax, mws, mw))
        x_int = shape * (info.pi_my > V_INTERRUPTIBLE)
        a3 = base["A3-24h"]
        xd, yd, _, _ = run_deferral(a3, info, l0["A3-24h"], False, False, a3.v)
        per_flex = a3.flex_share * l0["A3-24h"].max()
        units[(rname, "interruptible")] = (x_int, np.zeros(len(ax)))
        units[(rname, "deferrable")] = (xd / per_flex, yd / per_flex)
        units[(rname, "blend")] = (0.5 * x_int + 0.5 * xd / per_flex, 0.5 * yd / per_flex)
    local = ax.tz_convert(TZ)
    _CTX.update(
        months_base=months_base,
        units=units,
        ra=ras,
        shape_interruptible=shape,
        axis_year=local.year.to_numpy(),
    )
    ol_tasks = [
        (r, mix, b)
        for r in RULES
        for mix in ("interruptible", "deferrable", "blend")
        for b in ADD_BACK_MW
    ]
    fp_tasks = [(r, d, i) for r in RULES for d in D_GW for i in range(N_INIT)]
    with mp.get_context("fork").Pool(2) as pool:
        ol = [row for rows in pool.imap_unordered(open_loop_task, ol_tasks) for row in rows]
        fp = list(pool.imap_unordered(fixed_point_task, fp_tasks))
    fp.sort(key=lambda r: (r["status"]["rule"], r["status"]["d_gw"], r["status"]["init"]))
    rows = pd.DataFrame(ol + [row for r in fp for row in r["rows"]])
    rows = rows.sort_values(
        ["mode", "rule", "mix", "baseline", "d_gw", "init", "year", "month"], na_position="first"
    ).reset_index(drop=True)
    status = pd.DataFrame([r["status"] for r in fp])
    limits = []
    for (rname, d), g in pd.DataFrame(
        [
            {
                "rule": r["status"]["rule"],
                "d_gw": r["status"]["d_gw"],
                "status": r["status"]["status"],
                "expected": r["expected"],
            }
            for r in fp
        ]
    ).groupby(["rule", "d_gw"]):
        conv = [e for e, s in zip(g["expected"], g["status"], strict=True) if s == "converged"]
        distinct: list[np.ndarray] = []
        for e in conv:
            if not any(float(np.abs(e - o).max()) < TOL_MW for o in distinct):
                distinct.append(e)
        limits.append(
            {
                "rule": rname,
                "d_gw": d,
                "converged_runs": len(conv),
                "distinct_limits": len(distinct),
            }
        )
    limits_df = pd.DataFrame(limits)
    rng = np.random.default_rng(SEED)
    h5 = h5_decision(rows, rng)
    flex = {p: base[p].flex_share for p in H4_PROFILES}
    l0_h4 = {p: l0[p] for p in H4_PROFILES}
    l0_h4["flat"] = np.full(len(ax), 1.0)
    flex["flat"] = 1.0
    h4_table, h4_res = h4(infos, l0_h4, flex, ax)
    keys = ["mode", "rule", "mix", "baseline", "d_gw"]
    summ = (
        rows.groupby([*keys, "month_class"])
        .agg(
            months=("year", "size"),
            gamma_mean=("gamma", "mean"),
            gamma_over_d_mean=("gamma_over_d", "mean"),
            gamma_star_mean=("gamma_star", "mean"),
            centralized_reduction_mean=("centralized_reduction_mw", "mean"),
            moved_share=("moved", "mean"),
            rebound_set_share=("rebound_set", "mean"),
            violations=("bound_violation", "sum"),
        )
        .reset_index()
    )
    out = root / "results/e13"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "months": out / "month_metrics.csv",
        "summary": out / "table_s13.csv",
        "status": out / "fixed_point_status.csv",
        "limits": out / "fixed_point_limits.csv",
        "h4": out / "h4_budgets.csv",
    }
    rows.to_csv(files["months"], index=False, float_format="%.4f")
    summ.to_csv(files["summary"], index=False, float_format="%.4f")
    status.to_csv(files["status"], index=False, float_format="%.4f")
    limits_df.to_csv(files["limits"], index=False)
    h4_table.to_csv(files["h4"], index=False, float_format="%.4f")
    violations = int(rows["bound_violation"].sum())
    c_viol = int(rows.get("centralized_violation", pd.Series(dtype=bool)).fillna(False).sum())
    results = {
        "h5": h5,
        "h4": h4_res,
        "p7_violations": violations,
        "centralized_above_bound": c_viol,
        "zero_response_density_max_abs_diff": validation,
        "fixed_point_status_counts": status["status"].value_counts().to_dict(),
        "fixed_point_limits": limits_df.to_dict(orient="records"),
        "notes": [
            "Wholesale prices are held at historical values (partial equilibrium).",
            "Agents in the fixed point re-evaluate models fitted on historical data with "
            "forecasts that include the expected change; fitted trajectories and recalibration "
            "maps are not refitted.",
            "B1 and B2 shapes are assumptions; no conclusion rests on B1 alone.",
            "No output is an estimate of avoided unserved energy, congestion relief or avoided "
            "transmission investment.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E13",
        config={
            "d_gw": list(D_GW),
            "v_interruptible": V_INTERRUPTIBLE,
            "add_back_mw": ADD_BACK_MW,
            "add_back_hours": list(ADD_BACK_HOURS),
            "alert_share": ALERT_SHARE,
            "lambda": LAMBDA,
            "tol_mw": TOL_MW,
            "max_iter": MAX_ITER,
            "n_init": N_INIT,
            "n_boot": N_BOOT,
            "budgets_h": list(BUDGETS_H),
            "h4_profiles": list(H4_PROFILES) + ["flat"],
            "h5_d_gw": H5_D,
            "seed": SEED,
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    show = summ[(summ["baseline"] == "B0")]
    print(show.round(3).to_string(index=False))
    print(status.groupby(["rule", "d_gw"])["status"].value_counts().to_string())
    print(results["h5"], results["h4"], "violations", violations, c_viol)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
