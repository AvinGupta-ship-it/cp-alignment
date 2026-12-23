"""E09: interactions among forecast skill, deferral, rebound, load factor, price exposure and v.

Factors (uniform over the stated ranges; v on a log scale):
  skill        multiplier on the EIA-930 forecast's log error, 0.5-1.5: the synthetic forecast is
               demand x (forecast / demand)^skill, so 1 is the actual forecast and 0.5 halves its
               errors. The M2iso information is rebuilt at skill 0.5, 0.75, 1, 1.25 and 1.5
               (rolling origins as in E06); interval probabilities are interpolated linearly
               between neighbouring levels.
  deadline_h   deferral deadline T_d, 0-72 h (below 1 h the load is interruptible: no deferral);
  kappa        rebound factor, 1.0-1.2;
  load_factor  annual load factor of the facility, 0.60-0.95, by rescaling the archetype profile's
               distance below its maximum;
  v            value of lost computing, 20-20,000 USD/MWh (log scale);
  phi_p        share of energy at real-time prices, 0-1 (decisions use day-ahead prices).
Each archetype (E08 profiles A1, A2, A3, A4, A5: utilization shape, weather zone, flexible share,
deferral cost) is evaluated under 4CP and 12CP at the common 2026 rate, test years 2018-2026.

Evaluator: a greedy surrogate of the receding-horizon deferral model (E-RH). In each decision
block (as in E-RH: [00:00, 09:00) decided at 15:00 the day before, [09:00, 24:00) decided at
09:00), intervals are ranked by decision-time benefit b_t (public peak density plus phi_p times
the day-ahead price) and matched to rebound slots within the block and its deadline, ranked by
planning cost (the block's own density, climatology after it, plus phi_p times the day-ahead
price), with the headroom left below contracted demand. An interval is deferred when b_t less
c_d less kappa x the marginal slot's cost beats both zero and abandonment at v; otherwise it is
abandoned when b_t exceeds v. Blocks longer than the deadline are split into chunks of the
deadline's length. Without deferral (deadline below 1 h) this is the P6 rule. Outcomes are
evaluated at realized peaks and real-time prices. Verification (prespecified acceptance): on
2023 and the actual forecast, the surrogate's net value is compared with E-RH for deferrable
points (A2, A3; phi_p rounded to 0 or 1) and with curtailment without recovery for
interruptible points (A4), on points drawn from the run's own seed; accepted if Spearman's rho
>= 0.9 and the median absolute relative error <= 25 %. If not accepted, E09 results are
exploratory.

Dependent variables: net value (USD per MW of contracted demand per year), reduction of the
facility's demand at the rule's realized peaks in June-September (MW per MW), and the alignment
index of curtailed MWh with net-load top-1 % intervals (pooled over years).
Analyses: (1) radial one-at-a-time design from a scrambled Sobol sequence (128 base points,
1,024 evaluations per archetype and rule, outcomes averaged over test years): Morris mu* and
sigma, Saltelli first-order and Jansen total Sobol indices with bootstrap intervals, and the
response surface table; (2) Shapley effects with six players: skill, deadline, kappa, load
factor, the group (v, phi_p), and the replay year (weather, prices and load drawn jointly), by
the random-permutation estimator of Song, Nelson and Staum (2016) on single-year outcomes.
"""

from __future__ import annotations

import argparse
import copy
import multiprocessing as mp
import pickle
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED
from scipy.stats import qmc, spearmanr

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
from cpflex.provenance import code_version, write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
SKILL_LEVELS = (0.5, 0.75, 1.0, 1.25, 1.5)
BOUNDS = {
    "skill": (0.5, 1.5),
    "deadline_h": (0.0, 72.0),
    "kappa": (1.0, 1.2),
    "load_factor": (0.60, 0.95),
    "v_log10": (np.log10(20.0), np.log10(20_000.0)),
    "phi_p": (0.0, 1.0),
}
FACTORS = list(BOUNDS)
PLAYERS = (
    ("skill",),
    ("deadline_h",),
    ("kappa",),
    ("load_factor",),
    ("v_log10", "phi_p"),
    ("year",),
)
ARCHS = ("A1", "A2", "A3-24h", "A4", "A5")
N_BASE = 128
N_BOOT = 500
SHAPLEY_PERMUTATIONS = 600
SHAPLEY_NV = 1000
SHAPLEY_NI = 3
SEED = 58009
VERIFY_YEAR = 2023
VERIFY_POINTS = 6
DVS = ("net", "summer_reduction", "alignment")

_C: dict = {}


def scale(u: np.ndarray) -> np.ndarray:
    lo = np.array([BOUNDS[f][0] for f in FACTORS])
    hi = np.array([BOUNDS[f][1] for f in FACTORS])
    return lo + u * (hi - lo)


def scaled_forecast(eia: pd.DataFrame, skill: float) -> pd.DataFrame:
    out = eia.copy()
    d, f = eia["demand_mw"], eia["demand_forecast_mw"]
    ok = (d > 0) & (f > 0)
    out.loc[ok, "demand_forecast_mw"] = d[ok] * (f[ok] / d[ok]) ** skill
    return out


def cached(name: str, fn, arg):  # type: ignore[no-untyped-def]
    """Return fn(arg), stored under the run's cache directory (local files, not results)."""
    path = _C["cache_dir"] / f"{name}.pkl"
    if path.exists():
        return pickle.loads(path.read_bytes())
    value = fn(arg)
    path.write_bytes(pickle.dumps(value))
    return value


def info_level(skill: float) -> dict[str, np.ndarray]:
    c = _C
    eia_s = scaled_forecast(c["eia"], skill)
    windows, staged = build_information(
        c["demand"], eia_s, c["rules"], YEARS, TEST_YEARS, TRAIN_START, BUDGETS
    )
    out = {}
    for rname, (_, k, n) in RULES.items():
        info = RuleInfo(
            rname,
            k,
            n,
            c["ax"],
            windows[rname],
            staged,
            c["dam_s"],
            c["rt_s"],
            RATE_2026,
            MODEL,
            BUDGETS,
            TEST_YEARS,
        )
        out[rname] = (info.pi_my * n * k * DELTA_H / RATE_2026).astype(np.float32)
    print("skill level", skill, flush=True)
    return out


def profile(arch_name: str, load_factor: float) -> np.ndarray:
    base, peak, lf0 = _C["profiles"][arch_name]
    s = (1.0 - load_factor) / (1.0 - lf0)
    return np.maximum(peak - s * (peak - base), 0.05 * peak)


def evaluate(arch, rname: str, x: dict, lo: int, hi: int) -> dict:
    """Surrogate on axis positions [lo, hi): per-year net value, summer reduction and alignment
    sums."""
    c = _C
    n_, k_ = RULES[rname][2], RULES[rname][1]
    rate_density = RATE_2026 / (n_ * k_ * DELTA_H)
    levels = c["prob"][rname]
    s = float(np.clip(x["skill"], SKILL_LEVELS[0], SKILL_LEVELS[-1]))
    j = min(int(np.searchsorted(SKILL_LEVELS, s, side="right")) - 1, len(SKILL_LEVELS) - 2)
    lam = (s - SKILL_LEVELS[j]) / (SKILL_LEVELS[j + 1] - SKILL_LEVELS[j])
    pr = (1 - lam) * levels[j, lo:hi] + lam * levels[j + 1, lo:hi]
    phi = x["phi_p"]
    v = 10.0 ** x["v_log10"]
    kappa = x["kappa"]
    dam = c["dam"][lo:hi]
    b = rate_density * pr + phi * dam
    load = profile(arch.name, x["load_factor"])[lo:hi]
    depth = arch.flex_share * load
    n = hi - lo
    xd = np.zeros(n)  # deferred
    xl = np.zeros(n)  # lost
    y = np.zeros(n)
    gain_lost = b - v
    w = int(round(x["deadline_h"] * 4))
    if w >= 4:
        # greedy matching per decision block: candidates by decreasing benefit, rebound slots
        # by increasing planning cost (block's own density, climatology after it) with the
        # headroom left below contracted demand
        clim = rate_density * c["clim"][rname][lo:hi] + phi * dam
        cap = np.maximum(1.0 - load, 0.0)
        starts, ends = c["blocks"]
        sel = (starts >= lo) & (starts < hi)
        chunks = [
            (cs, min(cs + w, e_blk), e_blk)
            for s_blk, e_blk in zip(starts[sel] - lo, np.minimum(ends[sel], hi) - lo, strict=True)
            for cs in range(s_blk, e_blk, w)
        ]  # chunks no longer than the deadline, so rebound stays near its deadline window
        for s0, e0, e_blk in chunks:
            h_end = min(e0 + w, n)
            plan = np.concatenate([b[s0:e_blk], clim[e_blk:h_end]])[: h_end - s0]
            bb = b[s0:e0]
            if bb.max() - arch.defer_cost - kappa * plan.min() <= 0:
                lose = gain_lost[s0:e0] > 0
                xl[s0:e0][lose] = depth[s0:e0][lose]
                continue
            order_c = np.argsort(-bb, kind="stable")
            order_s = np.argsort(plan, kind="stable")
            caps = cap[s0:h_end][order_s]
            cum_h = np.cumsum(caps)
            need = kappa * depth[s0:e0][order_c]
            cum_e = np.cumsum(need)
            pos = np.searchsorted(cum_h, cum_e - 1e-12)
            cost = np.where(pos < len(caps), plan[order_s][np.minimum(pos, len(caps) - 1)], np.inf)
            gdef = bb[order_c] - arch.defer_cost - kappa * cost
            defer = gdef > np.maximum(gain_lost[s0:e0][order_c], 0.0)
            # keep the prefix of deferrals so the capacity they use is contiguous in cost order
            if defer.any():
                last = int(np.flatnonzero(defer)[-1])
                defer[: last + 1] = defer[: last + 1] & np.isfinite(cost[: last + 1])
            idx = s0 + order_c[defer]
            xd[idx] = depth[idx]
            total = float(need[defer].sum())
            if total > 0:
                alloc = np.clip(total - (cum_h - caps), 0.0, caps)
                slots = s0 + order_s
                y[slots] += alloc
                cap[slots] -= alloc
            rest = order_c[~defer]
            lose = rest[gain_lost[s0:e0][rest] > 0]
            xl[s0 + lose] = depth[s0 + lose]
    else:
        lose = gain_lost > 0
        xl[lose] = depth[lose]
    peak = c["peak"][rname][lo:hi]
    rt = c["rt"][lo:hi]
    xc = xd + xl
    net_flow = xc - y
    yi = c["year_idx"][lo:hi]
    nyr = len(TEST_YEARS)
    ts = rate_density * DELTA_H * np.bincount(yi, weights=net_flow * peak, minlength=nyr)
    es = phi * DELTA_H * np.bincount(yi, weights=rt * net_flow, minlength=nyr)
    cost_v = DELTA_H * (
        arch.defer_cost * np.bincount(yi, weights=xd, minlength=nyr)
        + v * np.bincount(yi, weights=xl, minlength=nyr)
    )
    summer = peak & c["summer"][lo:hi]
    n_summer = np.bincount(yi, weights=summer.astype(float), minlength=nyr)
    red = np.bincount(yi, weights=net_flow * summer, minlength=nyr)
    stress = c["stress"][lo:hi]
    return {
        "net": ts + es - cost_v,
        "summer_red": red,
        "summer_n": n_summer,
        "xs": np.bincount(yi, weights=xc * stress, minlength=nyr),
        "x": np.bincount(yi, weights=xc, minlength=nyr),
        "s": np.bincount(yi, weights=stress.astype(float), minlength=nyr),
        "n": np.bincount(yi, minlength=nyr).astype(float),
    }


def point_outputs(arch, rname: str, u: np.ndarray) -> tuple[float, float, float]:
    x = dict(zip(FACTORS, scale(u), strict=True))
    r = evaluate(arch, rname, x, 0, len(_C["ax"]))
    net = float(r["net"].mean())
    red = float(r["summer_red"].sum() / r["summer_n"].sum())
    if r["x"].sum() > 0:
        align = (r["xs"].sum() / r["x"].sum()) / (r["s"].sum() / r["n"].sum())
    else:
        align = np.nan
    return net, red, float(align)


def year_output(arch, rname: str, u: np.ndarray, yi: int) -> tuple[float, float]:
    lo, hi = _C["year_slices"][yi]
    x = dict(zip(FACTORS, scale(u), strict=True))
    r = evaluate(arch, rname, x, lo, hi)
    red = r["summer_red"][yi] / r["summer_n"][yi] if r["summer_n"][yi] > 0 else 0.0
    return float(r["net"][yi]), float(red)


def sobol_indices(fa, fb, fab, a, b) -> dict:
    """First-order (Saltelli 2010), total (Jansen) and radial Morris statistics."""
    var = np.var(np.concatenate([fa, fb]), ddof=1)
    out = {}
    for i, f in enumerate(FACTORS):
        d = fab[:, i] - fa
        ee = d / (b[:, i] - a[:, i])
        out[f] = {
            "first": float(np.mean(fb * d) / var) if var > 0 else np.nan,
            "total": float(np.mean(d**2) / (2 * var)) if var > 0 else np.nan,
            "mu_star": float(np.mean(np.abs(ee))),
            "sigma": float(np.std(ee, ddof=1)),
        }
    return out


def shapley(arch, rname: str, rng: np.random.Generator) -> dict:
    """Shapley effects (Song, Nelson and Staum 2016, random permutations, N_o = 1)."""
    ny = len(TEST_YEARS)

    def draw(k: int) -> tuple[np.ndarray, np.ndarray]:
        return rng.random((k, len(FACTORS))), rng.integers(0, ny, k)

    u, yy = draw(SHAPLEY_NV)
    base = np.array([year_output(arch, rname, u[i], yy[i]) for i in range(SHAPLEY_NV)])
    var = base.var(axis=0, ddof=1)
    d = len(PLAYERS)
    sh = np.zeros((d, 2))
    sh_sq = np.zeros((d, 2))
    col = {f: i for i, f in enumerate(FACTORS)}
    for _ in range(SHAPLEY_PERMUTATIONS):
        perm = rng.permutation(d)
        prev = np.zeros(2)
        u0, y0 = draw(1)
        for j in range(d):
            if j == d - 1:
                cost = var
            else:
                fixed_out = perm[j + 1 :]  # complement of the first j+1 players stays fixed
                ui, yi = draw(SHAPLEY_NI)
                vals = []
                for r in range(SHAPLEY_NI):
                    uu, yr = ui[r].copy(), int(yi[r])
                    for p in fixed_out:
                        for f in PLAYERS[p]:
                            if f == "year":
                                yr = int(y0[0])
                            else:
                                uu[col[f]] = u0[0, col[f]]
                    vals.append(year_output(arch, rname, uu, yr))
                cost = np.var(np.array(vals), axis=0, ddof=1)
            sh[perm[j]] += cost - prev
            sh_sq[perm[j]] += (cost - prev) ** 2
            prev = cost
    m = SHAPLEY_PERMUTATIONS
    se = np.sqrt(np.maximum(sh_sq / m - (sh / m) ** 2, 0.0) / m)
    sh /= m
    names = ["+".join(p) for p in PLAYERS]
    return {
        dv: {
            names[i]: {"effect": float(sh[i, k] / var[k]), "se": float(se[i, k] / var[k])}
            if var[k] > 0
            else {"effect": np.nan, "se": np.nan}
            for i in range(d)
        }
        for k, dv in enumerate(("net", "summer_reduction"))
    }


def task(t: tuple) -> dict:
    aname, rname = t
    arch = _C["archs"][aname]
    rng = np.random.default_rng(np.random.SeedSequence([SEED, sum(map(ord, aname + rname))]))
    sob = qmc.Sobol(d=2 * len(FACTORS), scramble=True, seed=rng).random(N_BASE)
    a, b = sob[:, : len(FACTORS)], sob[:, len(FACTORS) :]
    fa = np.array([point_outputs(arch, rname, a[i]) for i in range(N_BASE)])
    fb = np.array([point_outputs(arch, rname, b[i]) for i in range(N_BASE)])
    fab = np.zeros((N_BASE, len(FACTORS), 3))
    rows = []
    for i in range(N_BASE):
        for f in range(len(FACTORS)):
            ab = a[i].copy()
            ab[f] = b[i, f]
            fab[i, f] = point_outputs(arch, rname, ab)
            rows.append(
                {
                    "archetype": aname,
                    "rule": rname,
                    "base": i,
                    "swapped": FACTORS[f],
                    **dict(zip(FACTORS, scale(ab), strict=True)),
                    **dict(zip(DVS, fab[i, f], strict=True)),
                }
            )
        rows.append(
            {
                "archetype": aname,
                "rule": rname,
                "base": i,
                "swapped": "A",
                **dict(zip(FACTORS, scale(a[i]), strict=True)),
                **dict(zip(DVS, fa[i], strict=True)),
            }
        )
        rows.append(
            {
                "archetype": aname,
                "rule": rname,
                "base": i,
                "swapped": "B",
                **dict(zip(FACTORS, scale(b[i]), strict=True)),
                **dict(zip(DVS, fb[i], strict=True)),
            }
        )
    indices = {}
    for k, dv in enumerate(DVS):
        ok = np.isfinite(fa[:, k]) & np.isfinite(fb[:, k]) & np.isfinite(fab[:, :, k]).all(axis=1)
        est = sobol_indices(fa[ok, k], fb[ok, k], fab[ok, :, k], a[ok], b[ok])
        boots = []
        okn = np.flatnonzero(ok)
        for _ in range(N_BOOT):
            s = rng.choice(okn, len(okn), replace=True)
            boots.append(sobol_indices(fa[s, k], fb[s, k], fab[s, :, k], a[s], b[s]))
        for f in FACTORS:
            for m in ("first", "total"):
                vals = np.array([bt[f][m] for bt in boots])
                est[f][f"{m}_lo90"], est[f][f"{m}_hi90"] = (
                    float(q) for q in np.nanquantile(vals, [0.05, 0.95])
                )
        indices[dv] = {"base_points": int(ok.sum()), "factors": est}
    sh = shapley(arch, rname, rng)
    print("done", aname, rname, flush=True)
    return {"key": f"{aname}/{rname}", "rows": rows, "indices": indices, "shapley": sh}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    ap.add_argument("--smoke", action="store_true", help="tiny sizes, output to results/e09_smoke")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    global N_BASE, N_BOOT, SHAPLEY_PERMUTATIONS, SHAPLEY_NV, VERIFY_POINTS
    if args.smoke:
        N_BASE, N_BOOT, SHAPLEY_PERMUTATIONS, SHAPLEY_NV, VERIFY_POINTS = 8, 20, 4, 20, 1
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
    rt_s = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam_s = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    specs = root / "specs/rules"
    rules = {r: (cpalloc.load_cp(specs / s), k) for r, (s, k, _) in RULES.items()}
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    local = ax.tz_convert(TZ)
    _C.update(eia=eia, demand=demand, rules=rules, ax=ax, dam_s=dam_s, rt_s=rt_s)

    # information at the actual forecast (full objects, for verification) and at other levels
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    infos = {
        rname: RuleInfo(
            rname,
            k,
            n,
            ax,
            windows[rname],
            staged,
            dam_s,
            rt_s,
            RATE_2026,
            MODEL,
            BUDGETS,
            TEST_YEARS,
        )
        for rname, (_, k, n) in RULES.items()
    }
    others = [s for s in SKILL_LEVELS if s != 1.0]
    # work is cached per code version so an interrupted run resumes where it stopped
    cache = root / "data/model/e09_cache" / code_version(root)["commit"][:12]
    cache = cache / ("smoke" if args.smoke else "full")
    cache.mkdir(parents=True, exist_ok=True)

    _C["cache_dir"] = cache
    with mp.get_context("fork").Pool(2) as pool:
        level_out = dict(
            zip(
                others,
                pool.starmap(cached, [(f"skill_{s}", info_level, s) for s in others]),
                strict=True,
            )
        )
    level_out[1.0] = {
        r: (infos[r].pi_my * n * k * DELTA_H / RATE_2026).astype(np.float32)
        for r, (_, k, n) in RULES.items()
    }
    prob = {r: np.stack([level_out[s][r] for s in SKILL_LEVELS]) for r in RULES}
    clim = {}
    for rname, (_, k, n) in RULES.items():
        arr = np.zeros(len(ax))
        for y, a in infos[rname].pi_clim.items():
            sel = local.year.to_numpy() == y
            arr[sel] = a[sel]
        clim[rname] = arr * n * k * DELTA_H / RATE_2026
    renew = fm["Wind"].reindex(ax).to_numpy() + fm["Solar"].reindex(ax).fillna(0.0).to_numpy()
    net = demand.reindex(ax).to_numpy() - renew
    stress = np.zeros(len(ax), dtype=bool)
    year_idx = np.full(len(ax), -1)
    year_slices = []
    for i, y in enumerate(TEST_YEARS):
        sel = np.flatnonzero(local.year.to_numpy() == y)
        year_idx[sel] = i
        year_slices.append((int(sel[0]), int(sel[-1]) + 1))
        vals = net[sel]
        thr = np.nanquantile(vals, 0.99)
        stress[sel] = vals >= thr
    if (year_idx < 0).any():
        raise ValueError("analysis axis extends beyond the test years")
    base = {a.name: a for a in E08_ARCHETYPES}
    archs = {n: base[n] for n in ARCHS}
    profiles = {}
    for n, a in archs.items():
        p = facility_demand(a, ax, weather, E08_SEED)
        profiles[n] = (p, float(p.max()), float(p.mean() / p.max()))
    _C.update(
        prob=prob,
        clim=clim,
        peak={r: infos[r].peak for r in RULES},
        rt=np.nan_to_num(infos["12CP"].rt),
        dam=np.nan_to_num(infos["12CP"].dam),
        stress=stress,
        summer=np.isin(local.month.to_numpy(), (6, 7, 8, 9)),
        year_idx=year_idx,
        year_slices=year_slices,
        archs=archs,
        profiles=profiles,
        blocks=(
            np.array([blk[0] for blk in infos["12CP"].blocks]),
            np.array([blk[1] for blk in infos["12CP"].blocks]),
        ),
    )

    # verification of the surrogate against E-RH (deferrable) and the P6 rule (interruptible)
    def verification(_: object) -> list[dict]:
        rng = np.random.default_rng(SEED)
        vi = list(TEST_YEARS).index(VERIFY_YEAR)
        lo_v, hi_v = year_slices[vi]
        ver = []
        for rname, info in infos.items():
            sub = copy.copy(info)
            sub.blocks = [blk for blk in info.blocks if lo_v <= blk[0] < hi_v]
            sub.month_slices = {k: v for k, v in info.month_slices.items() if k[0] == VERIFY_YEAR}
            for aname in ("A2", "A3-24h", "A4"):
                for _ in range(VERIFY_POINTS):
                    u = rng.random(len(FACTORS))
                    x = dict(zip(FACTORS, scale(u), strict=True))
                    x["skill"] = 1.0
                    x["phi_p"] = float(round(x["phi_p"]))
                    if aname == "A4":
                        x["deadline_h"] = 0.0
                    elif x["deadline_h"] < 1.0:
                        x["deadline_h"] = 1.0 + 71.0 * rng.random()
                    ux = (np.array([x[f] for f in FACTORS]) - scale(np.zeros(6))) / (
                        scale(np.ones(6)) - scale(np.zeros(6))
                    )
                    arch = replace(
                        base[aname],
                        deadline_h=x["deadline_h"],
                        kappa=x["kappa"],
                        v=10.0 ** x["v_log10"],
                        policy="rh" if aname != "A4" else "my",
                    )
                    l0 = profile(aname, x["load_factor"])
                    exposed = x["phi_p"] == 1.0
                    runner = run_deferral if aname != "A4" else run_lost
                    xx, yy, zz, _ = runner(arch, sub, l0, exposed, False, arch.v)
                    rows_l = month_ledgers(arch, sub, l0, xx, yy, zz, exposed, arch.v)
                    exact = float(sum(r["net"] for r in rows_l))
                    sur = year_output(base[aname], rname, ux, vi)[0]
                    ver.append(
                        {"rule": rname, "archetype": aname, **x, "e_rh": exact, "surrogate": sur}
                    )
                    print("verify", rname, aname, round(exact), round(sur), flush=True)
        return ver

    ver = cached("verification", verification, None)
    ver = pd.DataFrame(ver)
    rho = float(spearmanr(ver["e_rh"], ver["surrogate"]).statistic)
    rel = (ver["surrogate"] - ver["e_rh"]).abs() / np.maximum(ver["e_rh"].abs(), 1_000.0)
    accepted = bool(rho >= 0.9 and rel.median() <= 0.25)

    tasks = [(a, r) for a in ARCHS for r in RULES]
    with mp.get_context("fork").Pool(2) as pool:
        res = pool.starmap(cached, [(f"task_{a}_{r}", task, (a, r)) for a, r in tasks])
    surface = pd.DataFrame([row for r in res for row in r["rows"]])
    out = root / ("results/e09_smoke" if args.smoke else "results/e09")
    out.mkdir(parents=True, exist_ok=True)
    files = {"surface": out / "response_surface.csv", "verify": out / "surrogate_verification.csv"}
    surface.to_csv(files["surface"], index=False, float_format="%.5f")
    ver.to_csv(files["verify"], index=False, float_format="%.4f")
    s10 = []
    for r in res:
        for dv, d in r["indices"].items():
            for f, est in d["factors"].items():
                s10.append({"key": r["key"], "dv": dv, "factor": f, **est})
    s10 = pd.DataFrame(s10)
    files["s10"] = out / "table_s10.csv"
    s10.to_csv(files["s10"], index=False, float_format="%.4f")
    top = (
        s10[s10["dv"] == "net"]
        .sort_values("total", ascending=False)
        .groupby("key")
        .head(2)[["key", "factor", "total", "first"]]
    )
    results = {
        "status": {
            "sobol_morris": "primary" if accepted else "exploratory (surrogate not verified)",
            "shapley": "exploratory",
        },
        "surrogate_verification": {
            "points": int(len(ver)),
            "spearman": rho,
            "median_abs_relative_error": float(rel.median()),
            "accepted": accepted,
        },
        "largest_total_effects_net": top.to_dict(orient="records"),
        "interaction_share_net": {
            k: float(1 - g["first"].clip(lower=0).sum())
            for k, g in s10[s10["dv"] == "net"].groupby("key")
        },
        "shapley": {r["key"]: r["shapley"] for r in res},
        "notes": [
            "The surrogate decides interval by interval; E-RH plans jointly over each block and "
            "its deadline, so the surrogate is a lower-information approximation for deferral.",
            "Skill below 1 uses synthetic forecasts closer to realized demand; it measures how "
            "value scales with forecast error, not an attainable forecast.",
            "Load factor rescales each profile's distance below its maximum; shapes are kept.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E09",
        config={
            "bounds": {k: list(v) for k, v in BOUNDS.items()},
            "skill_levels": list(SKILL_LEVELS),
            "archetypes": list(ARCHS),
            "n_base": N_BASE,
            "n_boot": N_BOOT,
            "shapley": {
                "permutations": SHAPLEY_PERMUTATIONS,
                "n_v": SHAPLEY_NV,
                "n_i": SHAPLEY_NI,
                "n_o": 1,
            },
            "verify_year": VERIFY_YEAR,
            "verify_points": VERIFY_POINTS,
            "seed": SEED,
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(results["surrogate_verification"])
    print(top.to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
