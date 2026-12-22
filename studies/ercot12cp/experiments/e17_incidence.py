"""E17: incidence of the transmission revenue requirement under 4CP, 12CP and 12CP with LLMBD.

TCOS is held at its 2026 value and allocated in proportion to billing demand, so every result
is a share of a fixed total (rates are revenue-neutral by rule and period). Periods pair the 4CP
summer of year p with the 12CP period ending 30 September p, p = 2019-2026. System billing
demands come from the composite system-demand proxy at the peaks each rule selects.

Levels:
  ERCOT     denominators and revenue-neutral rates by rule and period; H7a reconciliation of
            every allocation to TCOS within $1.
  DSP       4CP shares from ERCOT's published DSP 4CP demands (exact). 12CP demands are not
            published, so they are bounded: each DSP's load is assumed to be a nonnegative
            combination of the eight weather-zone load shapes and a flat load, which bounds its
            12CP/4CP ratio by the smallest and largest of those shapes' ratios; together with the
            known ERCOT total this bounds each DSP's 12CP share (no LLMBD, no response). Years
            with published DSP data: 2019, 2020, 2023-2026.
  Classes   scenario entities: a flat 100 MW load; a high-load-factor block of H GW (flat), the
            rest of ERCOT load standing in for summer-peaking load; new covered large loads of
            C GW of contracted demand (equal mix of the E08 facility profiles A1, A2, A3, A4, A5)
            added to system demand; and existing flexible load of F GW following E08's A4
            profile and the P6 rule at $100/MWh with public information (open loop: system
            demand net of its curtailment, peaks reselected).
  Response  covered loads cap their own NCP as deep as the average break-even value of capping
            stays at or above $250/MWh at the revenue-neutral 12CP+LLMBD rate (the E05
            convention); flexible loads as above.
  Archetype annual charge per MW of contracted demand for E08's archetypes (hedged contract,
            public information, central v), from E08's monthly ledgers rescaled to the
            revenue-neutral rate of each rule and period, without and with response; covered
            archetype charges (LLMBD) from the facility profiles, without and with capping.

H7b: the flat load's share change, the summer-peaking residual's share change for each H, the
covered loads' share and the non-covered rate change under LLMBD, by period; a directional claim
is made only when every period (and every scenario value) has the same sign. DSP shares are
reported with bounds and counted as directional only when the bounds exclude zero.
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
from cpflex.data.official import official_calculations, official_intervals
from cpflex.decide.information import build_information
from cpflex.decide.simulate import RuleInfo, analysis_axis, facility_demand, run_lost
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.flex.llmbd import capturable_depth
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
DELTA_H = 0.25
TCOS_2026 = 6_055_595_814.67
PERIODS = range(2019, 2027)
FLAT_MW = 100.0
H_GW = (5.0, 10.0, 20.0)
C_GW = (5.0, 10.0, 20.0)
F_GW = (1.0, 5.0)
V_FLEX = 100.0
V_COVER = 250.0
DEPTH_STEP = 0.0025
FLOOR = 0.85
COVERED = ("A1", "A2", "A3-24h", "A4", "A5")
ZONES = ("COAST", "EAST", "FWEST", "NORTH", "NCENT", "SOUTH", "SCENT", "WEST")
ARCH_INCIDENCE = ("A0", "A1", "A2", "A3-6h", "A3-24h", "A3-72h", "A4", "A5")


def period_bounds(p: int) -> tuple[pd.Timestamp, pd.Timestamp]:
    lo = pd.Timestamp(f"{p - 1}-10-01").tz_localize(TZ).tz_convert("UTC")
    hi = pd.Timestamp(f"{p}-10-01").tz_localize(TZ).tz_convert("UTC")
    return lo, hi


def with_addition(base: pd.Series, ax: pd.DatetimeIndex, add: np.ndarray) -> pd.Series:
    pos = base.index.get_indexer(ax)
    if (pos < 0).any():
        raise ValueError("analysis axis not covered by system demand")
    vals = base.to_numpy(dtype=float).copy()
    vals[pos] += add
    return pd.Series(vals, index=base.index)


def cap_segment(seg: np.ndarray, rate: float) -> tuple[np.ndarray, float]:
    """Covered-load NCP cap over one billing period at the largest depth whose average
    break-even value R x / E(x) is at least V_COVER."""
    ncp = float(seg.max())
    best = 0.0
    for x in np.arange(DEPTH_STEP, capturable_depth(ncp, FLOOR) + 1e-12, DEPTH_STEP):
        energy = float(np.maximum(seg - (ncp - x), 0.0).sum() * DELTA_H)
        if energy > 0 and rate * x / energy >= V_COVER:
            best = float(x)
    return np.minimum(seg, ncp - best), best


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
        "native": root / "data/interim/ercot/native_load_hourly.parquet",
        "e08_months": root / "results/e08/month_values.csv",
    }
    fm = pd.read_parquet(paths["fuel_mix"])
    eia = pd.read_parquet(paths["eia930"])
    demand, _ = composite_demand(system_demand(fm, eia))
    rt = pd.read_parquet(paths["rt"])["HB_HUBAVG"]
    dam = pd.read_parquet(paths["dam"])["HB_HUBAVG"]
    weather = pd.read_parquet(paths["weather"])
    native = pd.read_parquet(paths["native"])
    specs = root / "specs/rules"
    rules = {r: (cpalloc.load_cp(specs / s), k) for r, (s, k, _) in RULES.items()}
    r4, r12 = rules["4CP"][0], rules["12CP"][0]
    ax = analysis_axis(TEST_YEARS.start, "2026-12-01")
    base = {a.name: a for a in E08_ARCHETYPES}
    l0 = {n: facility_demand(base[n], ax, weather, E08_SEED) for n in (*COVERED, "A4")}
    mix = np.mean([l0[n] for n in COVERED], axis=0)

    residuals: list[float] = []

    def allocate(billing: dict[str, float]) -> pd.Series:
        a = cpalloc.allocate(billing, TCOS_2026)
        residuals.append(abs(a.residual_usd))
        return a.charges_usd

    # ERCOT denominators (no response) and peak sets
    peaks = {(p, "4CP"): cpalloc.select_peaks(demand, r4, p) for p in PERIODS}
    peaks |= {(p, "12CP"): cpalloc.select_peaks(demand, r12, p) for p in PERIODS}
    denom = {key: cpalloc.coincident_demand(demand, pk) for key, pk in peaks.items()}

    # ---------- DSP level ----------
    calcs, _ = official_calculations(root)
    oi = official_intervals(calcs)
    zone_hourly = native[list(ZONES)]
    dsp_rows, dsp_years = [], []
    for p in PERIODS:
        if p not in calcs:
            continue
        c = calcs[p]
        dsp = c.dsp[["tdsp_code", "name", "average_published"]].copy()
        total4 = float(dsp["average_published"].sum())
        starts4 = pd.DatetimeIndex(oi[oi["year"] == p]["utc_start"])
        proxy4 = float(demand.reindex(starts4).mean())
        scale = total4 / proxy4
        d12_dsp = scale * denom[(p, "12CP")]
        z4 = zone_hourly.reindex(starts4.floor("h")).mean()
        starts12 = peaks[(p, "12CP")].interval_starts()
        z12 = zone_hourly.reindex(pd.DatetimeIndex(starts12).floor("h")).mean()
        ratios = (z12 / z4).to_dict()
        lo_r = min([*ratios.values(), 1.0])
        hi_r = max([*ratios.values(), 1.0])
        a = dsp["average_published"].to_numpy(dtype=float)
        lo, hi = lo_r * a, hi_r * a
        d_lo = np.maximum(lo, d12_dsp - (hi.sum() - hi))
        d_hi = np.minimum(hi, d12_dsp - (lo.sum() - lo))
        share4 = a / total4
        dsp = dsp.assign(
            year=p,
            share_4cp=share4,
            share_12cp_lo=d_lo / d12_dsp,
            share_12cp_hi=d_hi / d12_dsp,
        )
        dsp["change_lo"] = dsp["share_12cp_lo"] - dsp["share_4cp"]
        dsp["change_hi"] = dsp["share_12cp_hi"] - dsp["share_4cp"]
        charges4 = allocate(dict(zip(dsp["tdsp_code"].astype(str), a, strict=True)))
        dsp["charge_4cp_usd"] = charges4.to_numpy()
        dsp_rows.append(dsp)
        dsp_years.append(
            {
                "year": p,
                "n_dsp": int(len(dsp)),
                "ercot_4cp_mw": total4,
                "proxy_scale": scale,
                "ercot_12cp_mw_scaled": d12_dsp,
                "system_ratio_12_over_4": d12_dsp / total4,
                "envelope_lo": lo_r,
                "envelope_hi": hi_r,
                **{f"ratio_{z}": float(v) for z, v in ratios.items()},
                "dsps_share_up": int((dsp["change_lo"] > 0).sum()),
                "dsps_share_down": int((dsp["change_hi"] < 0).sum()),
                "dsps_undetermined": int(((dsp["change_lo"] <= 0) & (dsp["change_hi"] >= 0)).sum()),
            }
        )
    dsp_table = pd.concat(dsp_rows, ignore_index=True)
    dsp_summary = pd.DataFrame(dsp_years)

    # ---------- class scenarios ----------
    windows, staged = build_information(demand, eia, rules, YEARS, TEST_YEARS, TRAIN_START, BUDGETS)
    a4 = base["A4"]
    x_flex = {}
    for rname, (_, k, n) in RULES.items():
        info = RuleInfo(
            rname, k, n, ax, windows[rname], staged, dam, rt, RATE_2026, MODEL, BUDGETS, TEST_YEARS
        )
        x_flex[rname] = run_lost(a4, info, l0["A4"], False, False, V_FLEX)[0]
    ncp = {
        (n, p): float(
            l0[n][ax.searchsorted(period_bounds(p)[0]) : ax.searchsorted(period_bounds(p)[1])].max()
        )
        for n in COVERED
        for p in PERIODS
    }
    rows = []

    def record(p: int, scenario: str, design: str, billing: dict[str, float]) -> None:
        total = sum(billing.values())
        charges = allocate(billing)
        rate = TCOS_2026 / total
        for entity, b in billing.items():
            rows.append(
                {
                    "period": p,
                    "scenario": scenario,
                    "design": design,
                    "entity": entity,
                    "billing_mw": b,
                    "share": b / total,
                    "charge_usd": float(charges[entity]),
                    "rate_usd_per_mw_yr": rate,
                }
            )

    def entities(total: float, extra: dict[str, float]) -> dict[str, float]:
        """Billing split into the flat load, the H-GW blocks' complement and named extras."""
        out = {"flat_100mw": FLAT_MW, **extra}
        out["rest"] = total - sum(out.values())
        return out

    cover_depths: dict[tuple[float, str], dict[int, float]] = {}
    plain_12cp: dict[tuple[float, str, int], float] = {}
    for p in PERIODS:
        # base
        for rname in RULES:
            record(p, "base", rname, entities(denom[(p, rname)], {}))
        # new covered loads
        for c_gw in C_GW:
            cmw = c_gw * 1000.0
            s1 = with_addition(demand, ax, cmw * mix)
            cov = pd.Series(cmw * mix, index=ax)
            for rname, rule in (("4CP", r4), ("12CP", r12)):
                pk = cpalloc.select_peaks(s1, rule, p)
                tot = cpalloc.coincident_demand(s1, pk)
                d_cov = cpalloc.coincident_demand(cov, pk)
                record(p, f"covered_{c_gw:g}gw", rname, entities(tot, {"covered": d_cov}))
                if rname == "12CP":
                    llmbd = cmw / len(COVERED) * sum(max(FLOOR, ncp[(n, p)]) for n in COVERED)
                    record(
                        p,
                        f"covered_{c_gw:g}gw",
                        "12CP+LLMBD",
                        entities(tot - d_cov + llmbd, {"covered": llmbd}),
                    )
                    rate_llmbd = TCOS_2026 / (tot - d_cov + llmbd)
                    for n in COVERED:  # each profile billed as an ordinary 12CP load instead
                        d12_n = cpalloc.coincident_demand(pd.Series(l0[n], index=ax), pk)
                        plain_12cp[(c_gw, n, p)] = TCOS_2026 / tot * d12_n
            # covered loads cap their NCP at the 12CP+LLMBD rate (only period p matters here)
            i0, i1 = ax.searchsorted(period_bounds(p)[0]), ax.searchsorted(period_bounds(p)[1])
            capped, llmbd_c = [], 0.0
            for n in COVERED:
                seg, depth = cap_segment(l0[n][i0:i1], rate_llmbd)
                cover_depths.setdefault((c_gw, n), {})[p] = depth
                capped.append(seg)
                llmbd_c += cmw / len(COVERED) * max(FLOOR, ncp[(n, p)] - depth)
            mix_c = mix.copy()
            mix_c[i0:i1] = np.mean(capped, axis=0)
            s2 = with_addition(demand, ax, cmw * mix_c)
            pk = cpalloc.select_peaks(s2, r12, p)
            tot = cpalloc.coincident_demand(s2, pk)
            d_cov = cpalloc.coincident_demand(pd.Series(cmw * mix_c, index=ax), pk)
            record(
                p,
                f"covered_{c_gw:g}gw_capping",
                "12CP+LLMBD",
                entities(tot - d_cov + llmbd_c, {"covered": llmbd_c}),
            )
        # existing flexible load following the P6 rule
        for f_gw in F_GW:
            fmw = f_gw * 1000.0
            for rname, rule in (("4CP", r4), ("12CP", r12)):
                xr = x_flex[rname]
                s3 = with_addition(demand, ax, -fmw * xr)
                pk = cpalloc.select_peaks(s3, rule, p)
                tot = cpalloc.coincident_demand(s3, pk)
                resp = cpalloc.coincident_demand(pd.Series(fmw * (l0["A4"] - xr), index=ax), pk)
                record(p, f"flexible_{f_gw:g}gw", rname, entities(tot, {"flexible": resp}))
                # the same load without response, embedded in historical demand
                pk0 = peaks[(p, rname)]
                resp0 = cpalloc.coincident_demand(pd.Series(fmw * l0["A4"], index=ax), pk0)
                record(
                    p,
                    f"flexible_{f_gw:g}gw_no_response",
                    rname,
                    entities(denom[(p, rname)], {"flexible": resp0}),
                )
    s17 = pd.DataFrame(rows)

    # residual (summer-peaking proxy) for each H: rest minus the flat block
    res_rows = []
    for (p, scen, design), g in s17.groupby(["period", "scenario", "design"]):
        tot = g["billing_mw"].sum()
        rest = float(g.loc[g["entity"] == "rest", "billing_mw"].iloc[0])
        for h in H_GW:
            res_rows.append(
                {
                    "period": p,
                    "scenario": scen,
                    "design": design,
                    "h_gw": h,
                    "residual_share": (rest - h * 1000.0) / tot,
                    "block_share": h * 1000.0 / tot,
                }
            )
    residual = pd.DataFrame(res_rows)

    def share(scen: str, design: str, entity: str) -> pd.Series:
        g = s17[(s17["scenario"] == scen) & (s17["design"] == design) & (s17["entity"] == entity)]
        return g.set_index("period")["share"]

    def rate(scen: str, design: str) -> pd.Series:
        g = s17[(s17["scenario"] == scen) & (s17["design"] == design)]
        return g.groupby("period")["rate_usd_per_mw_yr"].first()

    def direction(v: pd.Series | np.ndarray) -> str:
        v = np.asarray(v, dtype=float)
        return "positive" if (v > 0).all() else "negative" if (v < 0).all() else "mixed"

    def summarize(v: pd.Series) -> dict:
        return {
            "median": float(v.median()),
            "min": float(v.min()),
            "max": float(v.max()),
            "direction": direction(v),
        }

    h7b: dict[str, dict] = {}
    flat_ratio = share("base", "12CP", "flat_100mw") / share("base", "4CP", "flat_100mw")
    h7b["flat_share_ratio_12cp_over_4cp_base"] = summarize(flat_ratio - 1.0)
    for c_gw in C_GW:
        sc = f"covered_{c_gw:g}gw"
        h7b[f"flat_share_ratio_12cp_llmbd_over_4cp_{sc}"] = summarize(
            share(sc, "12CP+LLMBD", "flat_100mw") / share(sc, "4CP", "flat_100mw") - 1.0
        )
        h7b[f"noncovered_rate_change_llmbd_vs_12cp_{sc}"] = summarize(
            rate(sc, "12CP+LLMBD") / rate(sc, "12CP") - 1.0
        )
        h7b[f"covered_share_llmbd_{sc}"] = summarize(share(sc, "12CP+LLMBD", "covered"))
        h7b[f"covered_share_change_llmbd_vs_4cp_{sc}"] = summarize(
            share(sc, "12CP+LLMBD", "covered") - share(sc, "4CP", "covered")
        )
        h7b[f"noncovered_rate_change_capping_vs_no_capping_{sc}"] = summarize(
            rate(f"{sc}_capping", "12CP+LLMBD") / rate(sc, "12CP+LLMBD") - 1.0
        )
    for f_gw in F_GW:
        sc = f"flexible_{f_gw:g}gw"
        for rname in RULES:
            h7b[f"rate_change_from_response_{rname}_{sc}"] = summarize(
                rate(sc, rname) / rate(f"{sc}_no_response", rname) - 1.0
            )
            h7b[f"flexible_share_change_from_response_{rname}_{sc}"] = summarize(
                share(sc, rname, "flexible") - share(f"{sc}_no_response", rname, "flexible")
            )
    for h in H_GW:
        r = residual[(residual["scenario"] == "base") & (residual["h_gw"] == h)]
        piv = r.pivot_table(index="period", columns="design", values="residual_share")
        h7b[f"residual_share_change_12cp_vs_4cp_h{h:g}gw"] = summarize(piv["12CP"] - piv["4CP"])
    all_res = residual[residual["scenario"] == "base"].pivot_table(
        index=["period", "h_gw"], columns="design", values="residual_share"
    )
    residual_dir = direction(all_res["12CP"] - all_res["4CP"])

    # ---------- archetype level ----------
    e08 = pd.read_csv(paths["e08_months"])
    e08 = e08[
        (e08["contract"] == "hedged")
        & (e08["information"] == "public")
        & (e08["v_case"] == "central")
        & e08["archetype"].isin(ARCH_INCIDENCE)
    ]
    rate_rn = {(p, r): TCOS_2026 / denom[(p, r)] for p in PERIODS for r in RULES}
    arch_rows = []
    for (aname, rname), g in e08.groupby(["archetype", "rule"]):
        for p in PERIODS:
            if rname == "4CP":
                sel = (g["year"] == p) & g["month"].between(6, 9)
            else:
                sel = ((g["year"] == p - 1) & (g["month"] >= 10)) | (
                    (g["year"] == p) & (g["month"] <= 9)
                )
            gg = g[sel]
            factor = rate_rn[(p, rname)] / RATE_2026
            base_c = float(gg["charge_base"].sum()) * factor
            resp_c = float((gg["charge_base"] - gg["transmission_savings"]).sum()) * factor
            arch_rows.append(
                {
                    "archetype": aname,
                    "status": "existing",
                    "rule": rname,
                    "period": p,
                    "charge_no_response": base_c,
                    "charge_with_response": resp_c,
                }
            )
    for n in COVERED:
        for p in PERIODS:
            sc = "covered_10gw"
            r_ll = float(rate(sc, "12CP+LLMBD").loc[p])
            r_cap = float(rate(f"{sc}_capping", "12CP+LLMBD").loc[p])
            depth = cover_depths[(10.0, n)][p]
            arch_rows.append(
                {
                    "archetype": n,
                    "status": "covered (10 GW scenario)",
                    "rule": "12CP+LLMBD",
                    "period": p,
                    "charge_no_response": r_ll * max(FLOOR, ncp[(n, p)]),
                    "charge_with_response": r_cap * max(FLOOR, ncp[(n, p)] - depth),
                }
            )
    arch = pd.DataFrame(arch_rows)
    piv = arch[arch["status"] == "existing"].pivot_table(
        index=["archetype", "period"],
        columns="rule",
        values=["charge_no_response", "charge_with_response"],
    )
    arch_change = {}
    for aname in ARCH_INCIDENCE:
        sub = piv.loc[aname]
        for col in ("charge_no_response", "charge_with_response"):
            d = sub[(col, "12CP")] - sub[(col, "4CP")]
            arch_change[f"{aname}/{col}"] = {
                "median_4cp": float(sub[(col, "4CP")].median()),
                "median_12cp": float(sub[(col, "12CP")].median()),
                **summarize(d),
            }

    covered_charges = {}
    for n in COVERED:
        cov = arch[(arch["archetype"] == n) & (arch["rule"] == "12CP+LLMBD")].set_index("period")
        plain = pd.Series({p: plain_12cp[(10.0, n, p)] for p in PERIODS})
        covered_charges[n] = {
            "median_llmbd_no_response": float(cov["charge_no_response"].median()),
            "median_llmbd_with_capping": float(cov["charge_with_response"].median()),
            "median_billed_as_ordinary_12cp_load": float(plain.median()),
            "llmbd_premium_over_ordinary": summarize(cov["charge_no_response"] - plain),
        }
    predictions = {
        "high_load_factor_share_rises_under_12cp": h7b["flat_share_ratio_12cp_over_4cp_base"][
            "direction"
        ]
        == "positive",
        "llmbd_lowers_noncovered_rate": all(
            h7b[f"noncovered_rate_change_llmbd_vs_12cp_covered_{c:g}gw"]["direction"] == "negative"
            for c in C_GW
        ),
    }

    out = root / "results/e17"
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "s17": out / "table_s17.csv",
        "residual": out / "residual_shares.csv",
        "dsp": out / "dsp_shares.csv",
        "dsp_summary": out / "dsp_summary.csv",
        "archetypes": out / "archetype_charges.csv",
    }
    s17.to_csv(files["s17"], index=False, float_format="%.6f")
    residual.to_csv(files["residual"], index=False, float_format="%.6f")
    dsp_table.to_csv(files["dsp"], index=False, float_format="%.6f")
    dsp_summary.to_csv(files["dsp_summary"], index=False, float_format="%.6f")
    arch.to_csv(files["archetypes"], index=False, float_format="%.4f")
    largest = dsp_table[dsp_table["year"] == max(dsp_table["year"])].nlargest(10, "share_4cp")[
        ["name", "share_4cp", "change_lo", "change_hi"]
    ]
    results = {
        "status": {"covered_archetype_charges_10gw": "exploratory", "other": "primary"},
        "h7a": {
            "allocations": len(residuals),
            "max_residual_usd": float(max(residuals)),
            "verdict": "holds" if max(residuals) <= 1.0 else "fails",
        },
        "denominators_mw": {f"{p}/{r}": float(denom[(p, r)]) for p in PERIODS for r in RULES},
        "rate_ratio_12cp_over_4cp": summarize(
            pd.Series({p: denom[(p, "4CP")] / denom[(p, "12CP")] for p in PERIODS}) - 1.0
        ),
        "h7b": h7b,
        "residual_direction_all_h": residual_dir,
        "dsp": {
            "years": dsp_summary["year"].tolist(),
            "share_up": dsp_summary["dsps_share_up"].tolist(),
            "share_down": dsp_summary["dsps_share_down"].tolist(),
            "undetermined": dsp_summary["dsps_undetermined"].tolist(),
            "envelope": dsp_summary[
                ["year", "envelope_lo", "envelope_hi", "system_ratio_12_over_4"]
            ].to_dict(orient="records"),
            "largest_latest_year": largest.to_dict(orient="records"),
        },
        "covered_capping_depth_10gw": {
            n: float(np.median(list(cover_depths[(10.0, n)].values()))) for n in COVERED
        },
        "archetype_charge_change_12cp_minus_4cp": arch_change,
        "covered_archetype_charges_10gw": covered_charges,
        "h7b_predictions": predictions,
        "notes": [
            "TCOS is held at its 2026 value; shares and rate ratios do not depend on it.",
            "System billing demands use the composite demand proxy; DSP-level totals are scaled "
            "by each year's ratio of the published ERCOT 4CP to the proxy at the official "
            "intervals.",
            "DSP 12CP shares are bounds under a stated assumption (load as a nonnegative "
            "combination of weather-zone shapes and a flat load), not estimates.",
            "Class entities are scenario constructions; ERCOT does not publish class-level "
            "coincident demands.",
            "Response scenarios are open loop: peaks are reselected once after the response.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E17",
        config={
            "periods": list(PERIODS),
            "tcos_2026": TCOS_2026,
            "flat_mw": FLAT_MW,
            "h_gw": list(H_GW),
            "c_gw": list(C_GW),
            "f_gw": list(F_GW),
            "v_flex": V_FLEX,
            "v_cover": V_COVER,
            "depth_step": DEPTH_STEP,
            "covered_profiles": list(COVERED),
            "zones": list(ZONES),
            "model": MODEL,
            "facility_seed": E08_SEED,
        },
        inputs=list(paths.values()),
        outputs=list(files.values()),
        results=results,
    )
    print(pd.Series({k: v["median"] for k, v in h7b.items()}).round(4).to_string())
    print(
        dsp_summary[
            [
                "year",
                "envelope_lo",
                "envelope_hi",
                "system_ratio_12_over_4",
                "dsps_share_up",
                "dsps_share_down",
                "dsps_undetermined",
            ]
        ].to_string()
    )
    print(largest.round(4).to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
