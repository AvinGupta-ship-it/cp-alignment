"""E15: robustness of the headline conclusions to ablations (Table S15).

Headline conclusions (primary configuration in brackets):
  HC1 attainability is lower under 12CP: alpha_12 - alpha_4 < 0 (E07, H3) [interruptible flat
      load A4, P6 at $100/MWh, fixed-price hedge, public M2iso information];
  HC2 12CP lowers the private value of flexible load: net_12 - net_4 < 0 (E08) [as HC1];
  HC3 deferral beats loss: net(deferral) - net(loss) > 0 (E10) [A3, 24-hour deadline, v $500/MWh,
      12CP, hedge, public information];
  HC4 incentive-induced curtailment tracks gross-load peaks more than net-load stress:
      A(gross top 1 %) - A(net-load top 1 %) > 0 under 4CP (HC4a) and 12CP (HC4b) (E14) [as HC1];
  HC5 a flat load pays more under 12CP: D_4 / D_12 - 1 > 0 (E17) [system demand proxy, periods
      2019-2026];
  HC6 aggregate efficiency is higher in shoulder months than in summer: gamma_shoulder -
      gamma_summer > 0 (E13, H5) [5 GW, open loop, baseline B0];
  HC7 the minimum bill lowers the non-covered rate (E16, E17) [adopted LLMBD, 10 GW covered];
  HC8 the economically capturable capping slice reaches 15 % of CPD (E05, H2b) [15-min NCP].

Ablations, one at a time: information (climatology M0; public probabilities corrected for
calibration in the large, each stage's monthly mass rescaled by its ratio to realized peaks in
earlier test years; perfect foresight where the conclusion is not defined relative to it); peak
weighting (12CP with 15- and 60-minute windows); price exposure (phi_p 0.5 and 1); workload
recovery (A3 deferrable load in place of the interruptible load); demand source (the proxy without
interchange adjustment, for information and realized peaks); baselines B1 and B2 (E13's
add-back of historical peak-day response, for realized peaks); participation (1-20 GW, HC6);
floors (100 % of CPD and the carve-out, HC7); covered capacity (5-20 GW, HC7); NCP resolution
(HC8); risk aversion (the worst replay year in place of the mean, HC2 and HC3); solver tolerance
(E-RH re-solved at tolerance 1e-9 on spot points). Pass-through to retail classes (TCRF) and the
endogenous fixed point are not evaluable (no public class determinants; the fixed point did not
converge in E13); conclusions resting on them are conditional on wholesale incidence and open-loop
response. Then pairwise combinations of the three ablations with the largest effect on each
surrogate-evaluated conclusion (HC1-HC4).
Criterion: robust if the sign is unchanged across all ablations and the magnitude changes by less
than a factor of two; otherwise conditional, with the breaking ablations listed.
Evaluation of HC1-HC4 uses E09's verified surrogate at the common 2026 rate.
"""

from __future__ import annotations

import argparse
import copy
import itertools
import json
from dataclasses import replace
from pathlib import Path

import e09_interactions as sur
import numpy as np
import pandas as pd
import yaml
from e08_archetypes import ARCHETYPES as E08_ARCHETYPES
from e08_archetypes import BUDGETS, MODEL, RATE_2026, RULES, TEST_YEARS, TRAIN_START, YEARS
from e08_archetypes import SEED as E08_SEED
from e13_aggregate_displacement import ADD_BACK_MW, add_back

import cpalloc
import cpflex.decide.lp as lp_mod
import cpflex.decide.workload as wl_mod
from cpalloc.rules import parse
from cpflex.aggregate.peaks import month_windows
from cpflex.decide.information import build_information
from cpflex.decide.simulate import (
    RuleInfo,
    analysis_axis,
    facility_demand,
    month_ledgers,
    run_deferral,
)
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.forecast.daily import windows_table
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
PERIODS = range(2019, 2027)
V_INT = 100.0
V_DEF = 500.0
RULE_VARIANTS = {"12CP-15min": (15, 1), "12CP-60min": (60, 4)}
SURROGATE_HCS = ("HC1", "HC2", "HC3", "HC4a", "HC4b")
TOL_SPOT = 1e-9


def top_flag(values: np.ndarray, year_idx: np.ndarray) -> np.ndarray:
    out = np.zeros(len(values), dtype=bool)
    for y in np.unique(year_idx):
        sel = year_idx == y
        out[sel] = values[sel] >= np.nanquantile(values[sel], 0.99)
    return out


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
        "e13_months": root / "results/e13/month_metrics.csv",
        "e16_table": root / "results/e16/table_s16.csv",
        "e17_summary": root / "results/e17/summary.json",
        "e05_summary": root / "results/e05/summary.json",
    }
    fm = pd.read_parquet(paths["fuel_mix"])
    eia = pd.read_parquet(paths["eia930"])
    sysd = system_demand(fm, eia)
    demand, _ = composite_demand(sysd)
    demand_alt = sysd["demand_no_interchange_mw"].copy()
    rt_s = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam_s = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    specs = root / "specs/rules"
    rules = {r: (cpalloc.load_cp(specs / s), k) for r, (s, k, _) in RULES.items()}
    doc12 = yaml.safe_load((specs / "ercot_12cp_2026.yaml").read_text())
    variants = {}
    for name, (length, k) in RULE_VARIANTS.items():
        d = copy.deepcopy(doc12)
        d["rule_id"] = f"hypothetical_{name}"
        d["status"] = "hypothetical"
        d["interval"]["length_min"] = length
        variants[name] = (parse(d), k)
    all_rules = {**RULES, **{n: ("", k, 12) for n, (_, k) in RULE_VARIANTS.items()}}
    sur.RULES = all_rules  # the surrogate reads N and k from this table
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    pos = demand.index.get_indexer(ax)
    local = ax.tz_convert(TZ)
    renew = fm["Wind"].reindex(ax).to_numpy() + fm["Solar"].reindex(ax).fillna(0.0).to_numpy()

    # ---------- information sets ----------
    def infos_for(dem: pd.Series, rule_map: dict) -> tuple[dict, dict, dict]:
        windows, staged = build_information(
            dem, eia, rule_map, YEARS, TEST_YEARS, TRAIN_START, BUDGETS
        )
        out = {}
        for rname, (_, k) in rule_map.items():
            out[rname] = RuleInfo(
                rname,
                k,
                all_rules[rname][2],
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
        return out, windows, staged

    primary, win_primary, st_primary = infos_for(demand, rules)
    kvar, _, _ = infos_for(demand, variants)
    alt, _, _ = infos_for(demand_alt, rules)
    # baselines: realized peaks on demand plus E13's add-back; information stays primary
    months12 = month_windows(
        win_primary["12CP"][win_primary["12CP"]["year"].isin(list(TEST_YEARS))], ax, 2
    )
    base_infos = {"B0": primary}
    for b in ("B1", "B2"):
        extra = add_back(ax, months12, ADD_BACK_MW[b])
        dem_b = demand.copy()
        vals = dem_b.to_numpy(dtype=float).copy()
        vals[pos] += extra
        dem_b = pd.Series(vals, index=demand.index)
        base_infos[b] = {}
        for rname, (rule, k) in rules.items():
            w = windows_table(dem_b, rule, YEARS)
            base_infos[b][rname] = RuleInfo(
                rname,
                k,
                all_rules[rname][2],
                ax,
                w,
                st_primary,
                dam_s,
                rt_s,
                RATE_2026,
                MODEL,
                BUDGETS,
                TEST_YEARS,
            )

    year_idx = np.full(len(ax), -1)
    year_slices = []
    for i, y in enumerate(TEST_YEARS):
        sel = np.flatnonzero(local.year.to_numpy() == y)
        year_idx[sel] = i
        year_slices.append((int(sel[0]), int(sel[-1]) + 1))
    base = {a.name: a for a in E08_ARCHETYPES}
    archs = {n: base[n] for n in ("A3-24h", "A4")}
    profiles = {}
    for n, a in archs.items():
        p = facility_demand(a, ax, weather, E08_SEED)
        profiles[n] = (p, float(p.max()), float(p.mean() / p.max()))
    stress = {}
    for dname, dem in (("primary", demand), ("alt", demand_alt)):
        g = dem.reindex(ax).to_numpy(dtype=float)
        stress[dname] = {"gross": top_flag(g, year_idx), "net": top_flag(g - renew, year_idx)}

    def probabilities(info: RuleInfo, kind: str, peak: np.ndarray) -> tuple:
        n, k = info.n, info.k
        to_p = n * k * DELTA_H / RATE_2026
        clim = np.zeros(len(ax))
        for y, a in info.pi_clim.items():
            sel = local.year.to_numpy() == y
            clim[sel] = a[sel]
        clim = clim * to_p
        pub = info.pi_my * to_p
        if kind == "public":
            p = pub
        elif kind == "climatology":
            p = clim
        elif kind == "perfect":
            p = peak.astype(float)
        else:  # calibration in the large from earlier test years
            p = pub.copy()
            ratios = []
            for lo, hi in year_slices:
                if ratios:
                    p[lo:hi] = pub[lo:hi] / float(np.mean(ratios))
                realized = float(peak[lo:hi].sum())
                if realized > 0:
                    ratios.append(float(pub[lo:hi].sum()) / realized)
        return p, clim

    def run(config: dict) -> dict:
        """HC1-HC4 for one configuration."""
        dname = config.get("demand", "primary")
        baseline = config.get("baseline", "B0")
        r12 = config.get("rule12", "12CP")
        if dname == "alt":
            if baseline != "B0" or r12 != "12CP":
                return {}
            infos = alt
        else:
            infos = dict(base_infos[baseline])
            if r12 != "12CP":
                if baseline != "B0":
                    return {}
                infos[r12] = kvar[r12]
        rnames = ("4CP", r12)
        info_kind = config.get("information", "public")
        prob, clim, peaks = {}, {}, {}
        for rn in rnames:
            info = infos[rn]
            p, c = probabilities(info, info_kind, info.peak)
            prob[rn] = np.stack([p.astype(np.float32)] * len(sur.SKILL_LEVELS))
            clim[rn] = c
            peaks[rn] = info.peak
            pf_p, _ = probabilities(info, "perfect", info.peak)
            prob[rn + "|pf"] = np.stack([pf_p.astype(np.float32)] * len(sur.SKILL_LEVELS))
            clim[rn + "|pf"] = c
            peaks[rn + "|pf"] = info.peak
            sur.RULES[rn + "|pf"] = sur.RULES[rn]
        sur._C.update(
            prob=prob,
            clim=clim,
            peak=peaks,
            rt=np.nan_to_num(infos["4CP"].rt),
            dam=np.nan_to_num(infos["4CP"].dam),
            summer=np.isin(local.month.to_numpy(), (6, 7, 8, 9)),
            year_idx=year_idx,
            year_slices=year_slices,
            archs=archs,
            profiles=profiles,
            ax=ax,
            blocks=(
                np.array([b[0] for b in infos["4CP"].blocks]),
                np.array([b[1] for b in infos["4CP"].blocks]),
            ),
            stress=stress[dname]["gross"],
        )
        phi = config.get("phi_p", 0.0)
        flex = "A3-24h" if config.get("workload") == "deferrable" else "A4"
        a_flex = archs[flex]
        x_flex = {
            "skill": 1.0,
            "deadline_h": 24.0 if flex == "A3-24h" else 0.0,
            "kappa": 1.0,
            "load_factor": profiles[flex][2],
            "v_log10": np.log10(V_INT),
            "phi_p": phi,
        }
        risk = config.get("risk") == "worst_year"

        def agg(v: np.ndarray) -> float:
            return float(v.min() if risk else v.mean())

        def net(arch, rn: str, x: dict) -> np.ndarray:
            return sur.evaluate(arch, rn, x, 0, len(ax))["net"]

        out = {}
        nets = {rn: net(a_flex, rn, x_flex) for rn in rnames}
        if info_kind != "perfect" and not risk:
            alpha = {rn: nets[rn].sum() / net(a_flex, rn + "|pf", x_flex).sum() for rn in rnames}
            out["HC1"] = float(alpha[r12] - alpha["4CP"])
        out["HC2"] = agg(nets[r12]) - agg(nets["4CP"])
        a3 = archs["A3-24h"]
        x_def = {
            "skill": 1.0,
            "deadline_h": 24.0,
            "kappa": 1.0,
            "load_factor": profiles["A3-24h"][2],
            "v_log10": np.log10(V_DEF),
            "phi_p": phi,
        }
        x_loss = {**x_def, "deadline_h": 0.0}
        out["HC3"] = agg(net(a3, r12, x_def)) - agg(net(a3, r12, x_loss))
        if not risk:
            for label, rn in (("HC4a", "4CP"), ("HC4b", r12)):
                al = {}
                for s in ("gross", "net"):
                    sur._C["stress"] = stress[dname][s]
                    r = sur.evaluate(a_flex, rn, x_flex, 0, len(ax))
                    if r["x"].sum() > 0:
                        al[s] = (r["xs"].sum() / r["x"].sum()) / (r["s"].sum() / r["n"].sum())
                    else:
                        al[s] = np.nan
                out[label] = float(al["gross"] - al["net"])
        return out

    ablations = {
        "primary": {},
        "information=climatology": {"information": "climatology"},
        "information=calibrated": {"information": "calibrated"},
        "information=perfect": {"information": "perfect"},
        "peak=12CP-15min": {"rule12": "12CP-15min"},
        "peak=12CP-60min": {"rule12": "12CP-60min"},
        "exposure=0.5": {"phi_p": 0.5},
        "exposure=1": {"phi_p": 1.0},
        "workload=deferrable": {"workload": "deferrable"},
        "demand=no-interchange": {"demand": "alt"},
        "baseline=B1": {"baseline": "B1"},
        "baseline=B2": {"baseline": "B2"},
        "risk=worst-year": {"risk": "worst_year"},
    }
    results_one = {name: run(cfg) for name, cfg in ablations.items()}
    rows = []
    prim = results_one["primary"]
    for name, res in results_one.items():
        for hc in SURROGATE_HCS:
            if hc in res and name != "primary":
                rows.append({"hc": hc, "ablation": name, "value": res[hc], "primary": prim[hc]})

    # pairwise: the three ablations with the largest effect on each conclusion
    pair_rows = []
    for hc in SURROGATE_HCS:
        eff = []
        for name, res in results_one.items():
            if name == "primary" or hc not in res or not np.isfinite(res[hc]):
                continue
            ratio = res[hc] / prim[hc] if prim[hc] != 0 else np.inf
            eff.append((abs(np.log(abs(ratio))) if ratio > 0 else np.inf, name))
        top = [n for _, n in sorted(eff, reverse=True)[:3]]
        for a, b in itertools.combinations(top, 2):
            ca, cb = ablations[a], ablations[b]
            if set(ca) & set(cb):
                continue
            res = run({**ca, **cb})
            if hc in res:
                pair_rows.append(
                    {"hc": hc, "ablation": f"{a} & {b}", "value": res[hc], "primary": prim[hc]}
                )

    # HC5: flat-load charge ratio under demand sources, baselines and window lengths
    def flat_ratio(dem: pd.Series, r12rule) -> pd.Series:
        vals = {}
        for p in PERIODS:
            d4 = cpalloc.coincident_demand(dem, cpalloc.select_peaks(dem, rules["4CP"][0], p))
            d12 = cpalloc.coincident_demand(dem, cpalloc.select_peaks(dem, r12rule, p))
            vals[p] = d4 / d12 - 1.0
        return pd.Series(vals)

    hc5 = {"primary": flat_ratio(demand, rules["12CP"][0])}
    hc5["demand=no-interchange"] = flat_ratio(demand_alt, rules["12CP"][0])
    for name, (rule, _) in variants.items():
        hc5[f"peak={name}"] = flat_ratio(demand, rule)
    for b in ("B1", "B2"):
        extra = add_back(ax, months12, ADD_BACK_MW[b])
        vals = demand.to_numpy(dtype=float).copy()
        vals[pos] += extra
        hc5[f"baseline={b}"] = flat_ratio(pd.Series(vals, index=demand.index), rules["12CP"][0])
    for name, s in hc5.items():
        if name != "primary":
            rows.append(
                {
                    "hc": "HC5",
                    "ablation": name,
                    "value": float(s.median()),
                    "primary": float(hc5["primary"].median()),
                    "sign_all_periods": bool((np.sign(s) == np.sign(hc5["primary"])).all()),
                }
            )

    # HC6: aggregate efficiency by participation and baseline (E13 open-loop month metrics)
    m13 = pd.read_csv(paths["e13_months"])
    m13 = m13[
        (m13["mode"] == "open_loop") & (m13["mix"] == "interruptible") & (m13["rule"] == "12CP")
    ]

    def gamma_diff(g: pd.DataFrame) -> float:
        g = g.dropna(subset=["gamma"])
        return float(
            g[g["month_class"] == "shoulder"]["gamma"].mean()
            - g[g["month_class"] == "summer"]["gamma"].mean()
        )

    p6 = gamma_diff(m13[(m13["baseline"] == "B0") & (m13["d_gw"] == 5.0)])
    for (b, d), g in m13.groupby(["baseline", "d_gw"]):
        if (b, d) != ("B0", 5.0):
            rows.append(
                {
                    "hc": "HC6",
                    "ablation": f"baseline={b}, participation={d:g} GW",
                    "value": gamma_diff(g),
                    "primary": p6,
                }
            )
    rows.append(
        {
            "hc": "HC6",
            "ablation": "endogeneity=fixed point",
            "value": np.nan,
            "primary": p6,
            "note": "not evaluable: the fixed point did not converge (E13)",
        }
    )

    # HC7: non-covered rate change under floor designs and covered capacity
    t16 = pd.read_csv(paths["e16_table"])
    r16 = t16.pivot_table(index="period", columns="design", values="rate_no_response")
    p7 = float((r16["12CP+LLMBD"] / r16["12CP"] - 1).median())
    for design in ("LLMBD-100", "LLMBD-carve-out"):
        rows.append(
            {
                "hc": "HC7",
                "ablation": f"floor={design}",
                "value": float((r16[design] / r16["12CP"] - 1).median()),
                "primary": p7,
            }
        )
    s17 = json.loads(paths["e17_summary"].read_text())["results"]["h7b"]
    for c in (5, 10, 20):
        rows.append(
            {
                "hc": "HC7",
                "ablation": f"covered={c} GW (E17)",
                "value": s17[f"noncovered_rate_change_llmbd_vs_12cp_covered_{c}gw"]["median"],
                "primary": p7,
            }
        )

    # HC8: W250 by NCP resolution (E05)
    s05 = json.loads(paths["e05_summary"].read_text())["results"]["h2b"]
    w = s05["max_w250_avg_cpd_by_resolution_lf_ge_0.8"]
    for res_name, val in w.items():
        if res_name != "15":
            rows.append(
                {
                    "hc": "HC8",
                    "ablation": f"ncp_resolution={res_name}",
                    "value": val,
                    "primary": w["15"],
                    "note": "H2b contradicted only at >= 0.15 CPD",
                }
            )

    # solver tolerance: E-RH spot points re-solved at a tighter tolerance
    info = primary["12CP"]
    lo_v, hi_v = year_slices[list(TEST_YEARS).index(2023)]
    sub = copy.copy(info)
    sub.blocks = [blk for blk in info.blocks if lo_v <= blk[0] < hi_v]
    sub.month_slices = {k: v for k, v in info.month_slices.items() if k[0] == 2023}
    spot = []
    for deadline, exposed in ((6.0, False), (24.0, False), (24.0, True), (72.0, True)):
        arch = replace(base["A3-24h"], deadline_h=deadline)
        l0 = profiles["A3-24h"][0]
        vals = []
        for tol in (lp_mod.PRIMAL_DUAL_TOL, TOL_SPOT):
            old = (lp_mod.PRIMAL_DUAL_TOL, wl_mod.PRIMAL_DUAL_TOL)
            lp_mod.PRIMAL_DUAL_TOL = wl_mod.PRIMAL_DUAL_TOL = tol
            xx, yy, zz, _ = run_deferral(arch, sub, l0, exposed, False, arch.v)
            lp_mod.PRIMAL_DUAL_TOL, wl_mod.PRIMAL_DUAL_TOL = old
            vals.append(
                sum(r["net"] for r in month_ledgers(arch, sub, l0, xx, yy, zz, exposed, arch.v))
            )
        spot.append(
            {
                "deadline_h": deadline,
                "exposed": exposed,
                "net_default": vals[0],
                "net_tight": vals[1],
                "relative_change": abs(vals[1] - vals[0]) / max(abs(vals[0]), 1.0),
            }
        )
    spot = pd.DataFrame(spot)

    table = pd.DataFrame(rows + pair_rows)
    table["ratio"] = table["value"] / table["primary"]
    table["sign_same"] = np.sign(table["value"]) == np.sign(table["primary"])
    table["within_factor_2"] = table["ratio"].between(0.5, 2.0)
    table["consistent"] = table["sign_same"] & table["within_factor_2"]
    if "sign_all_periods" in table:
        hc5_rows = table["hc"] == "HC5"
        table.loc[hc5_rows, "consistent"] &= table.loc[hc5_rows, "sign_all_periods"].astype(bool)
    evaluable = table["value"].notna()
    verdicts = {}
    primaries = {
        **{hc: prim.get(hc) for hc in SURROGATE_HCS},
        "HC5": float(hc5["primary"].median()),
        "HC6": p6,
        "HC7": p7,
        "HC8": w["15"],
    }
    conditional_on = {
        "HC5": ["wholesale-level incidence (TCRF pass-through not evaluable)"],
        "HC6": ["open-loop response (fixed point not evaluable)"],
    }
    for hc, g in table.groupby("hc"):
        ge = g[evaluable[g.index]]
        breaking = ge.loc[~ge["consistent"], "ablation"].tolist()
        verdicts[hc] = {
            "primary": primaries[hc],
            "ablations_evaluated": int(len(ge)),
            "verdict": "robust" if not breaking else "conditional",
            "breaking_ablations": breaking,
            "sign_flips": ge.loc[~ge["sign_same"], "ablation"].tolist(),
            "also_conditional_on": conditional_on.get(hc, []),
        }
    verdicts["HC8"]["note"] = (
        "The H2b category (contradicted at 0.15 CPD or more) holds at 15-minute NCP metering "
        "only; at 30-minute and hourly metering the slice is 0.1475 CPD, which H2b's rule "
        "classifies as inconclusive."
    )
    out = root / "results/e15"
    out.mkdir(parents=True, exist_ok=True)
    files = {"s15": out / "table_s15.csv", "spot": out / "solver_tolerance.csv"}
    table.to_csv(files["s15"], index=False, float_format="%.6g")
    spot.to_csv(files["spot"], index=False, float_format="%.6g")
    results = {
        "status": {"all": "primary"},
        "verdicts": verdicts,
        "solver_tolerance_max_relative_change": float(spot["relative_change"].max()),
        "notes": [
            "HC1-HC4 use E09's surrogate (verified against E-RH) at the common 2026 rate.",
            "HC1 is not defined under perfect foresight (alpha = 1 for both rules) or under the "
            "worst-year evaluation; HC4 is not evaluated under the worst-year evaluation.",
            "Combinations of the demand-source ablation with window-length or baseline "
            "ablations are not run (information would have to be rebuilt for each).",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E15",
        config={
            "periods": list(PERIODS),
            "v_interruptible": V_INT,
            "v_deferrable": V_DEF,
            "rule_variants": {k: list(v) for k, v in RULE_VARIANTS.items()},
            "ablations": ablations,
            "tol_spot": TOL_SPOT,
            "model": MODEL,
            "rate_2026": RATE_2026,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    for hc, v in verdicts.items():
        print(
            hc,
            v["verdict"],
            round(v["primary"], 4) if v["primary"] is not None else None,
            v["breaking_ablations"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
