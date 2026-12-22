"""E11: break-even compute values.

For a flat interruptible load curtailing at full depth (manual §3.3), a policy that withholds E
MWh per MW and lowers the billing determinant by Delta-B MW per MW is privately worthwhile iff
v < v* = R Delta-B / E + p-bar, with H = E / Delta-B the curtailment hours per MW of
determinant removed. This experiment traces v* against H:

* 4CP and 12CP under perfect foresight and under public information (two decisions a day as in
  E07, hour probabilities of M0, M2 and recalibrated M2 spread evenly over the hour; EIA-930,
  test years 2018-2026). Sweeping the P6 threshold v traces each information set's curve; the
  break-even value of computing is the v at which the P6 policy first stops earning a
  non-negative realized net value (90 % interval from the year-stratified month bootstrap of
  E07). p-bar, the average real-time hub price over the curtailed intervals, is reported so
  the curves can be read for an exposed load.
* Covered new interconnections (minimum bill): only the load's own NCP can be lowered (P2);
  capping it by x requires the energy above NCP - x, so v*(x) = R x / E(x), down to the depth
  where max(0.85 CPD, 12CP demand) takes over; computed on E08's facility profiles by billing
  year October-September 2019-2026, NCP at 15 minutes.
* Expansions keep the 12CP incentive in full where the interconnection-capacity cap does not
  bind (P2'); the share of facility-years where it binds is taken from E05.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED

import cpalloc
from cpflex.decide.information import build_information
from cpflex.decide.simulate import RuleInfo, analysis_axis, facility_demand
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.flex.llmbd import capping_energy_block, capturable_depth
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
V_GRID = np.unique(np.round(np.logspace(0, np.log10(300_000), 400), 2))
MODELS = ("M0", "M2", "M2iso")
PERIODS = range(2019, 2027)
DEPTH_STEP = 0.0025  # NCP reduction grid, fraction of contracted demand
N_BOOT = 2000
SEED = 58011
PROFILES = ("A1", "A2", "A3-24h", "A4", "A5")  # A3 profiles are the same at every deadline


def month_arrays(info: RuleInfo, density: np.ndarray, months: list[tuple[int, int]]):
    """Per month and threshold: determinant reduction (window-mean curtailment), curtailed
    energy and energy-weighted real-time price sum, for a flat load at full depth."""
    n_m, n_v = len(months), len(V_GRID)
    red, energy, price = np.zeros((n_m, n_v)), np.zeros((n_m, n_v)), np.zeros((n_m, n_v))
    rt = np.nan_to_num(info.rt)
    for i, ym in enumerate(months):
        i0, i1 = info.month_slices[ym]
        d = density[i0:i1]
        pk = info.peak[i0:i1]
        order = np.argsort(-d)
        ds = d[order]
        # intervals curtailed at threshold v are those with density strictly above v
        n_cut = np.searchsorted(-ds, -V_GRID, side="left")
        c_peak = np.r_[0, np.cumsum(pk[order])]
        c_price = np.r_[0.0, np.cumsum(rt[i0:i1][order])]
        red[i] = c_peak[n_cut] / info.k
        energy[i] = n_cut * DELTA_H
        price[i] = c_price[n_cut] * DELTA_H
    return red, energy, price


def curve(red, energy, price, n_peaks: int, rate: float) -> pd.DataFrame:
    db = red.sum(axis=0) / n_peaks  # determinant reduction summed over years (MW per MW)
    e = energy.sum(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(db > 0, e / db, np.nan)
        v_avg = np.where(e > 0, rate * db / e, np.nan)
        p_bar = np.where(e > 0, price.sum(axis=0) / e, np.nan)
    net = rate * db - V_GRID * e
    return pd.DataFrame(
        {
            "v": V_GRID,
            "delta_b": db,
            "energy_mwh": e,
            "H": h,
            "v_star": v_avg,
            "p_bar": p_bar,
            "net": net,
        }
    )


def break_even(red, energy, n_peaks: int, rate: float) -> float:
    """Value of computing at which the P6 policy first stops paying: the largest grid v such
    that the policy earns non-negative realized net value at every lower v where it curtails.
    If it never loses, the largest v at which it still curtails. Isolated profitable pockets
    above the first loss (a few lucky intervals) do not count."""
    db = red.sum(axis=0) / n_peaks
    e = energy.sum(axis=0)
    net = rate * db - V_GRID * e
    loss = np.flatnonzero((e > 0) & (net < 0))
    if len(loss):
        return float(V_GRID[loss[0] - 1]) if loss[0] > 0 else float("nan")
    act = np.flatnonzero(e > 0)
    return float(V_GRID[act[-1]]) if len(act) else float("nan")


def bootstrap(red, energy, months, n_peaks, rate, rng) -> list[float]:
    years = sorted({y for y, _ in months})
    groups = []
    for y in years:
        idx = [i for i, (yy, m) in enumerate(months) if yy == y]
        groups.append([i for i in idx if months[i][1] in (6, 7, 8, 9)])
        groups.append([i for i in idx if months[i][1] not in (6, 7, 8, 9)])
    groups = [g for g in groups if g]
    out = []
    for _ in range(N_BOOT):
        ix = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        out.append(break_even(red[ix], energy[ix], n_peaks, rate))
    lo, hi = np.nanquantile(out, [0.05, 0.95])
    return [float(lo), float(hi)]


def covered_curves(
    l0: np.ndarray, ax: pd.DatetimeIndex, mask12: np.ndarray, rate: float, name: str
) -> list[dict]:
    rows = []
    for p in PERIODS:
        lo = pd.Timestamp(f"{p - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
        hi = pd.Timestamp(f"{p}-10-01").tz_localize(TZ).tz_convert("UTC")
        i0, i1 = ax.searchsorted(lo), ax.searchsorted(hi)
        if lo < ax[0] or hi > ax[-1]:
            continue
        seg = l0[i0:i1]
        m = mask12[i0:i1]
        n_win = m.sum() / 2
        d12 = seg[m].sum() / 2 / n_win if n_win else 0.0
        ncp0 = float(seg.max())
        depth_max = capturable_depth(ncp0)
        depths = np.arange(DEPTH_STEP, depth_max + 1e-12, DEPTH_STEP)
        if not len(depths):
            rows.append(
                {
                    "profile": name,
                    "period": p,
                    "ncp": ncp0,
                    "d12": d12,
                    "capturable_depth": depth_max,
                    "depth": 0.0,
                    "energy_mwh": 0.0,
                    "H": np.nan,
                    "v_star": np.nan,
                }
            )
            continue
        e = capping_energy_block(seg, ncp0 - depths, 1)
        for x, ex in zip(depths, e, strict=True):
            rows.append(
                {
                    "profile": name,
                    "period": p,
                    "ncp": ncp0,
                    "d12": d12,
                    "capturable_depth": depth_max,
                    "depth": float(x),
                    "energy_mwh": float(ex),
                    "H": float(ex / x),
                    "v_star": float(rate * x / ex) if ex > 0 else np.inf,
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
        "e05": root / "results/e05/summary.json",
    }
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(pd.read_parquet(paths["fuel_mix"]), eia))
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    rules = {r: (cpalloc.load_cp(root / "specs/rules" / s), k) for r, (s, k, _) in RULES.items()}
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    rng = np.random.default_rng(SEED)
    curves, table = [], []
    info12 = None
    for rname, (_, k, n) in RULES.items():
        for model in MODELS:
            info = RuleInfo(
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
            if rname == "12CP" and model == "M2iso":
                info12 = info
            months = sorted(info.month_slices)
            sets = {f"public_{model}": info.pi_my}
            if model == MODELS[0]:
                sets["PF"] = info.pi_real
            for iname, dens in sets.items():
                red, energy, price = month_arrays(info, dens, months)
                c = curve(red, energy, price, n, RATE_2026)
                c.insert(0, "information", iname)
                c.insert(0, "rule", rname)
                curves.append(c)
                v_hat = break_even(red, energy, n, RATE_2026)
                ci = bootstrap(red, energy, months, n, RATE_2026, rng)
                at = c[c["v"] == v_hat].iloc[0] if np.isfinite(v_hat) else None
                pf_db = info.peak.sum() / k / n
                table.append(
                    {
                        "rule": rname,
                        "information": iname,
                        "break_even_v": v_hat,
                        "break_even_lo90": ci[0],
                        "break_even_hi90": ci[1],
                        "H_at_break_even": float(at["H"]) if at is not None else np.nan,
                        "determinant_captured": (
                            float(at["delta_b"] / pf_db) if at is not None else np.nan
                        ),
                        "p_bar_at_break_even": float(at["p_bar"]) if at is not None else np.nan,
                        "net_per_year_v100": float(c.loc[np.searchsorted(V_GRID, 100.0), "net"])
                        / len(TEST_YEARS),
                        "net_per_year_v1000": float(c.loc[np.searchsorted(V_GRID, 1000.0), "net"])
                        / len(TEST_YEARS),
                        "pf_v_star": RATE_2026 / (n * k * DELTA_H),
                        "pf_H": n * k * DELTA_H,
                    }
                )
    curves_df = pd.concat(curves, ignore_index=True)
    table_df = pd.DataFrame(table)
    base = {a.name: a for a in E08_ARCHETYPES}
    cov_rows = []
    for name in PROFILES:
        l0 = facility_demand(base[name], ax, weather, E08_SEED)
        cov_rows += covered_curves(l0, ax, info12.peak, RATE_2026, name.split("-")[0])
    cov = pd.DataFrame(cov_rows)
    cov_sum = (
        cov[cov["depth"] > 0]
        .groupby(["profile", "depth"])
        .agg(
            periods=("period", "size"),
            H_median=("H", "median"),
            v_star_median=("v_star", "median"),
            v_star_min=("v_star", "min"),
            v_star_max=("v_star", "max"),
        )
        .reset_index()
    )
    depth_sum = (
        cov.groupby("profile")
        .agg(
            capturable_depth_median=("capturable_depth", "median"),
            ncp_median=("ncp", "median"),
            d12_median=("d12", "median"),
        )
        .reset_index()
    )
    first = cov_sum.sort_values("depth").groupby("profile").first().reset_index()
    first = first[["profile", "depth", "H_median", "v_star_median"]].rename(
        columns={"depth": "first_depth", "H_median": "H_first", "v_star_median": "v_star_first"}
    )
    covered_table = depth_sum.merge(first, on="profile", how="left")
    deep = cov_sum.sort_values("depth").groupby("profile").last().reset_index()
    deep = deep[["profile", "depth", "H_median", "v_star_median"]].rename(
        columns={
            "depth": "deepest_depth",
            "H_median": "H_deepest",
            "v_star_median": "v_star_deepest",
        }
    )
    covered_table = covered_table.merge(deep, on="profile", how="left")
    for thr in (250.0, 1000.0):
        ok = cov_sum[cov_sum["v_star_median"] >= thr].groupby("profile")["depth"].max()
        covered_table[f"depth_with_v_star_ge_{int(thr)}"] = (
            covered_table["profile"].map(ok).fillna(0.0)
        )
    e05 = json.loads(paths["e05"].read_text())["results"]["expansion_share_derivative_one"]
    expansions = [
        {"scenario": key.replace("dB_dcp12_", ""), "share_retaining_12cp_incentive": val}
        for key, val in e05.items()
    ]
    out = root / "results/e11"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "table": out / "table_break_even.csv",
        "curves": out / "fig4_curves.csv",
        "covered": out / "covered_capping.csv",
        "covered_sum": out / "covered_capping_summary.csv",
        "covered_table": out / "covered_break_even.csv",
        "expansions": out / "expansions.csv",
    }
    table_df.to_csv(files["table"], index=False, float_format="%.4f")
    curves_df.to_csv(files["curves"], index=False, float_format="%.6f")
    cov.to_csv(files["covered"], index=False, float_format="%.6f")
    cov_sum.to_csv(files["covered_sum"], index=False, float_format="%.4f")
    covered_table.to_csv(files["covered_table"], index=False, float_format="%.4f")
    pd.DataFrame(expansions).to_csv(files["expansions"], index=False, float_format="%.4f")
    results = {
        "break_even": table_df.to_dict(orient="records"),
        "covered": covered_table.to_dict(orient="records"),
        "expansions": expansions,
        "notes": [
            "Flat interruptible load at full depth; v* is the transmission part, add p-bar "
            "for a load exposed to real-time prices.",
            "Public information is two decisions a day with hour probabilities spread evenly "
            "over the hour, as in E07's confirmatory analysis.",
            "Covered capping assumes the load knows its own uncurtailed profile for the "
            "billing year (perfect foresight of its own demand).",
            "Facility profiles are E08's scenario constructions.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E11",
        config={
            "status": {
                "fig4_curves": "primary",
                "covered": "exploratory",
                "break_even": "exploratory",
            },
            "v_grid": [float(V_GRID[0]), float(V_GRID[-1]), len(V_GRID)],
            "models": MODELS,
            "periods": list(PERIODS),
            "depth_step": DEPTH_STEP,
            "n_boot": N_BOOT,
            "seed": SEED,
            "rate_2026": RATE_2026,
            "profiles": PROFILES,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(table_df.round(3).to_string(index=False))
    print(covered_table.round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
