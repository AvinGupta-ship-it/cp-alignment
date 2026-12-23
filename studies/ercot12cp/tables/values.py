"""Every number quoted in the manuscripts, computed from result files.

Writes ``paper/generated/values.tex`` (one ``\\V{key}`` macro per value) and
``paper/generated/value_sources.csv`` (key, value, source file, field), which is the
numerical-claim audit. A key used in a manuscript but missing here stops the LaTeX build.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

Entry = tuple[str, str, str]  # formatted value, source file, field description


class Registry:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.entries: dict[str, Entry] = {}
        self._cache: dict[str, Any] = {}

    def summary(self, exp: str) -> dict[str, Any]:
        if exp not in self._cache:
            path = (
                "results/validation/e01_summary.json"
                if exp == "e01"
                else "results/validation/e18_report.json"
                if exp == "e18"
                else f"results/{exp}/summary.json"
            )
            doc = json.loads((self.root / path).read_text())
            self._cache[exp] = (path, doc.get("results", doc))
        return self._cache[exp]

    def csv(self, rel: str) -> pd.DataFrame:
        if rel not in self._cache:
            self._cache[rel] = pd.read_csv(self.root / rel)
        return self._cache[rel]

    def add(self, key: str, value: float | int | str, fmt: str, source: str, field: str) -> None:
        if key in self.entries:
            raise KeyError(f"duplicate value key {key}")
        text = value if isinstance(value, str) else format(value, fmt)
        self.entries[key] = (
            text.replace("-", "\\textminus{}") if text.startswith("-") else text,
            source,
            field,
        )

    def s(
        self,
        key: str,
        exp: str,
        path: list[Any],
        fmt: str,
        scale: float = 1.0,
        fn: Callable[[float], float] | None = None,
    ) -> None:
        src, doc = self.summary(exp)
        v: Any = doc
        for p in path:
            v = v[p]
        v = float(v) * scale
        if fn is not None:
            v = fn(v)
        self.add(
            key, v, fmt, src, "/".join(map(str, path)) + (f" x {scale:g}" if scale != 1 else "")
        )


def build(root: Path) -> Registry:  # noqa: PLR0915
    r = Registry(root)
    pct = 100.0
    # E01 proxy validation
    r.s("eOneN", "e01", ["confirmatory_sample", "n"], ".0f")
    r.s("eOneExact", "e01", ["confirmatory_sample", "exact_rate"], ".0f", pct)
    r.s("eOneWithin", "e01", ["confirmatory_sample", "within_1_rate"], ".0f", pct)
    r.s("eOneSameDay", "e01", ["confirmatory_sample", "same_day_rate"], ".0f", pct)
    r.s("eOneMAE", "e01", ["confirmatory_sample", "median_abs_pct_error_at_official"], ".3f")
    r.s("eOneErrSD", "e01", ["proxy_error_sd_pct_at_official"], ".2f")
    # E02 event catalog
    r.s("eTwoMonths", "e02", ["n_months"], ".0f")
    r.s("eTwoIdent", "e02", ["share_identified_p_ge_0.9"], ".0f", pct)
    r.s("eTwoIdentSummer", "e02", ["share_identified_summer"], ".0f", pct)
    r.s("eTwoIdentOther", "e02", ["share_identified_non_summer"], ".0f", pct)
    r.s("eTwoGapSummer", "e02", ["median_g2_pct", "summer"], ".2f")
    r.s("eTwoGapOther", "e02", ["median_g2_pct", "non_summer"], ".1f")
    r.s("eTwoNearSummer", "e02", ["median_near_2pct_days", "summer"], ".0f")
    r.s("eTwoFourInWindow", "e02", ["summer_official_4cp_in_12cp_window"], ".0f", pct)
    src, d2 = r.summary("e02")
    w = d2["window_start_hour_counts"]
    r.add("eTwoWinterSeven", w["winter"]["7"], "d", src, "window_start_hour_counts/winter/7")
    r.add("eTwoWinterN", sum(w["winter"].values()), "d", src, "sum window_start_hour_counts/winter")
    r.add("eTwoSummerSixteen", w["summer"]["16"], "d", src, "window_start_hour_counts/summer/16")
    r.add("eTwoSummerN", sum(w["summer"].values()), "d", src, "sum window_start_hour_counts/summer")
    # E03 stress coincidence
    for rule, key in (
        ("4CP_summer", "FourSummer"),
        ("12CP_summer", "TwelveSummer"),
        ("12CP_winter", "TwelveWinter"),
        ("12CP_fall", "TwelveFall"),
        ("12CP_spring", "TwelveSpring"),
    ):
        for ind, k2 in (
            ("share_s_gross", "Gross"),
            ("share_s_net", "Net"),
            ("share_s_adder", "Adder"),
            ("share_s_price", "Price"),
        ):
            r.s(f"eThree{key}{k2}", "e03", [rule, ind], ".0f", pct)
    # E04 rate ratio
    r.s("rhoMedianPct", "e04", ["h1b", "median_rho_R"], ".1f", fn=lambda v: (v - 1) * 100)
    r.s("rhoMinPct", "e04", ["h1b", "range_rho_R", 0], ".1f", fn=lambda v: (v - 1) * 100)
    r.s("rhoMaxPct", "e04", ["h1b", "range_rho_R", 1], ".1f", fn=lambda v: (v - 1) * 100)
    r.s("rhoYearsAbove", "e04", ["h1b", "years_lo95_above_1.05"], ".0f")
    r.s("proxyVsOfficialPct", "e04", ["proxy_vs_official_4cp_pct"], ".2f")
    oa = ["overview_arithmetic", "rate_2026"]
    r.s("rateKw", "e04", [*oa, "usd_per_kw_yr"], ".2f")
    r.s("rateMw", "e04", [*oa, "usd_per_kw_yr"], ",.0f", 1000.0)
    r.s("flatCharge", "e04", [*oa, "annual_charge_usd_4cp"], ".2f", 1e-6)
    r.s("densityFour", "e04", [*oa, "interval_value_usd_per_mwh_4cp"], ",.0f")
    r.s("densityTwelve", "e04", [*oa, "interval_value_usd_per_mwh_12cp"], ",.0f")
    t1 = r.csv("results/e04/table1.csv")
    r.add(
        "rhoAddbackMax",
        float(t1.loc[t1["year"] >= 2019, "rho_R_addback_4652"].median() - 1) * 100,
        ".1f",
        "results/e04/table1.csv",
        "median rho_R_addback_4652, 2019-2026, minus 1",
    )
    r.add(
        "rhoLlmbdTen",
        float(t1.loc[t1["year"] >= 2019, "rho_R_llmbd_10gw"].median() - 1) * 100,
        ".1f",
        "results/e04/table1.csv",
        "median rho_R_llmbd_10gw, 2019-2026, minus 1",
    )
    # E05 LLMBD regimes
    r.s("eFiveProfileYears", "e05", ["n_profile_years"], ",.0f")
    r.s("eFiveViolations", "e05", ["h2a", "violations_15_and_30r"], ".0f")
    r.s(
        "eFiveWFifteen",
        "e05",
        ["h2b", "max_w250_avg_cpd_by_resolution_lf_ge_0.8", "15"],
        ".1f",
        pct,
    )
    r.s(
        "eFiveWThirty",
        "e05",
        ["h2b", "max_w250_avg_cpd_by_resolution_lf_ge_0.8", "30r"],
        ".2f",
        pct,
    )
    r.s("eFiveShareZero", "e05", ["h2b", "share_zero_w250_lf_ge_0.8"], ".0f", pct)
    r.s("eFiveBreakLo", "e05", ["h2c", "break_even_usd_mwh_range", 0], ".0f")
    r.s("eFiveBreakHi", "e05", ["h2c", "break_even_usd_mwh_range", 1], ".0f")
    r.s("eFiveSaving", "e05", ["h2c", "annual_saving_usd_at_15_mw"], ".2f", 1e-6)
    # E06 forecast skill
    r.s("bssTwelveDayOf", "e06", ["pooled", "eia930_full/12CP/day_of_0900", "bss"], ".2f")
    r.s("bssTwelveDayOfLo", "e06", ["pooled", "eia930_full/12CP/day_of_0900", "bss_90", 0], ".2f")
    r.s("bssTwelveDayOfHi", "e06", ["pooled", "eia930_full/12CP/day_of_0900", "bss_90", 1], ".2f")
    r.s("bssFourDayOf", "e06", ["pooled", "eia930_full/4CP/day_of_0900", "bss"], ".2f")
    r.s("bssFourDayOfLo", "e06", ["pooled", "eia930_full/4CP/day_of_0900", "bss_90", 0], ".2f")
    r.s("bssFourDayOfHi", "e06", ["pooled", "eia930_full/4CP/day_of_0900", "bss_90", 1], ".2f")
    src6, d6 = r.summary("e06")
    ev = pd.DataFrame(d6["ercot_vs_eia930_matched"])
    row = ev[
        (ev["rule"] == "12CP") & (ev["decision"] == "day_ahead_1500") & (ev["class"] == "all")
    ].iloc[0]
    r.add(
        "bssErcotDayAhead",
        float(row["bss_a_vs_b"]),
        ".2f",
        src6,
        "ercot_vs_eia930_matched 12CP day_ahead_1500 all bss_a_vs_b",
    )
    r.add("bssErcotDayAheadLo", float(row["bss_lo90"]), ".2f", src6, "... bss_lo90")
    r.add("bssErcotDayAheadHi", float(row["bss_hi90"]), ".2f", src6, "... bss_hi90")
    # E07 attainability (confirmatory: EIA-930, common rate, even slots, hedged)
    s8 = r.csv("results/e07/table_s8.csv")
    conf = s8[(s8["config"] == "eia930_full") & (s8["rates"] == "common") & (s8["slots"] == "even")]
    for contract, ck in (("hedged", ""), ("exposed", "Exposed")):
        for v, vk in ((100.0, "One"), (1000.0, "Thousand"), (5000.0, "FiveThousand")):
            row = conf[(conf["contract"] == contract) & (conf["v"] == v)].iloc[0]
            for col, ckey in (
                ("alpha_4", "alphaFour"),
                ("alpha_12", "alphaTwelve"),
                ("delta", "deltaAlpha"),
                ("alpha_12_shoulder", "alphaShoulder"),
                ("alpha_12_summer", "alphaSummer"),
                ("alpha_12_winter", "alphaWinter"),
            ):
                for suf, c2 in (("", col), ("Lo", f"{col}_lo90"), ("Hi", f"{col}_hi90")):
                    r.add(
                        f"{ckey}{ck}{vk}{suf}",
                        float(row[c2]),
                        ".2f",
                        "results/e07/table_s8.csv",
                        f"{c2} (eia930_full, common, even, {contract}, v={v:g})",
                    )
    # E08 archetype values (thousand USD per MW-yr; hedged, public, central)
    src8, d8 = r.summary("e08")
    for arch, ak in (("A2", "Two"), ("A3-24h", "Three"), ("A4", "Four"), ("A5", "Five")):
        for rule, rk in (("4CP", "Four"), ("12CP", "Twelve")):
            for contract, ck in (("hedged", ""), ("exposed", "Exposed")):
                k = f"{arch}/{rule}/{contract}/public"
                r.add(
                    f"netA{ak}{rk}{ck}",
                    d8["net_median_central"][k] / 1000,
                    ".1f",
                    src8,
                    f"net_median_central/{k} / 1000",
                )
    # E09 interactions
    src9, d9 = r.summary("e09")
    r.add(
        "eNineRho",
        d9["surrogate_verification"]["spearman"],
        ".3f",
        src9,
        "surrogate_verification/spearman",
    )
    r.add(
        "eNineRelErr",
        d9["surrogate_verification"]["median_abs_relative_error"] * 100,
        ".1f",
        src9,
        "surrogate_verification/median_abs_relative_error x 100",
    )
    r.add(
        "eNinePoints",
        d9["surrogate_verification"]["points"],
        "d",
        src9,
        "surrogate_verification/points",
    )
    s10 = r.csv("results/e09/table_s10.csv")
    net10 = s10[s10["dv"] == "net"]
    for fac, fk in (
        ("phi_p", "Phi"),
        ("v_log10", "V"),
        ("skill", "Skill"),
        ("deadline_h", "Deadline"),
    ):
        tv = net10[net10["factor"] == fac]["total"]
        r.add(
            f"sobol{fk}Lo",
            float(tv.min()),
            ".2f",
            "results/e09/table_s10.csv",
            f"min total index, net, {fac}",
        )
        r.add(
            f"sobol{fk}Hi",
            float(tv.max()),
            ".2f",
            "results/e09/table_s10.csv",
            f"max total index, net, {fac}",
        )
    mu = net10[net10["factor"] == "skill"]["mu_star"]
    r.add(
        "skillMuMax",
        float(mu.max()) / 1000,
        ".1f",
        "results/e09/table_s10.csv",
        "max mu_star, net, skill / 1000",
    )
    # E10 deferral and rebound
    src10, d10 = r.summary("e10")
    dl = d10["deferral_minus_loss_public"]
    r.add(
        "deferGainThree",
        dl["A3-24h/12CP/hedged"]["median"] / 1000,
        ".1f",
        src10,
        "deferral_minus_loss_public/A3-24h/12CP/hedged/median / 1000",
    )
    yrs = [v["years_defer_better"] == v["years"] for k, v in dl.items() if "lost" not in k]
    r.add(
        "deferAllYears",
        "all" if all(yrs) else "not all",
        "s",
        src10,
        "deferral_minus_loss_public/*/years_defer_better == years",
    )
    off = {
        k: v
        for k, v in d10["rebound_offset_share_public"].items()
        if "lost" not in k and np.isfinite(v)
    }
    r.add(
        "reboundOffsetMax",
        max(off.values()) * 100,
        ".1f",
        src10,
        "max rebound_offset_share_public x 100",
    )
    r.add(
        "reboundOffsetThree",
        off["A3-24h/12CP/hedged"] * 100,
        ".1f",
        src10,
        "rebound_offset_share_public/A3-24h/12CP/hedged x 100",
    )
    # E11 break-even
    src11, d11 = r.summary("e11")
    be = pd.DataFrame(d11["break_even"]).set_index(["rule", "information"])
    for rule, rk in (("4CP", "Four"), ("12CP", "Twelve")):
        for info, ik in (("PF", "PF"), ("public_M2iso", "Pub")):
            b = be.loc[(rule, info)]
            r.add(
                f"breakEven{rk}{ik}",
                float(b["break_even_v"]),
                ",.0f",
                src11,
                f"break_even[{rule},{info}]/break_even_v",
            )
            if info != "PF":
                r.add(
                    f"breakEven{rk}{ik}Lo",
                    float(b["break_even_lo90"]),
                    ",.0f",
                    src11,
                    f"break_even[{rule},{info}]/break_even_lo90",
                )
                r.add(
                    f"breakEven{rk}{ik}Hi",
                    float(b["break_even_hi90"]),
                    ",.0f",
                    src11,
                    f"break_even[{rule},{info}]/break_even_hi90",
                )
    cov = pd.DataFrame(d11["covered"]).set_index("profile")
    r.add(
        "coveredDepthMedian",
        float(cov["capturable_depth_median"].median()) * 100,
        ".1f",
        src11,
        "median over profiles of covered/capturable_depth_median x 100",
    )
    ns = cov.drop(index="A4")
    r.add(
        "coveredVStarLo",
        float(ns["v_star_deepest"].min()),
        ",.0f",
        src11,
        "min covered/v_star_deepest excluding A4",
    )
    r.add(
        "coveredVStarHi",
        float(ns["v_star_deepest"].max()),
        ",.0f",
        src11,
        "max covered/v_star_deepest excluding A4",
    )
    r.add(
        "coveredVStarFlat",
        float(cov.loc["A4", "v_star_deepest"]),
        ",.0f",
        src11,
        "covered[A4]/v_star_deepest",
    )
    r.add(
        "coveredDepthFlat",
        float(cov.loc["A4", "deepest_depth"]) * 100,
        ".1f",
        src11,
        "covered[A4]/deepest_depth x 100",
    )
    # E13 aggregate response
    src13, d13 = r.summary("e13")
    h5 = d13["h5"]
    for k, f, fmt in (
        ("gammaShoulder", "mean_gamma_shoulder", ".2f"),
        ("gammaSummer", "mean_gamma_summer", ".3f"),
        ("gammaDiff", "difference", ".2f"),
        ("gammaDiffLo", "difference_lo90", ".2f"),
        ("gammaDiffHi", "difference_hi90", ".2f"),
        ("monthsNoCurtail", "months_without_curtailment_at_peak", ".0f"),
    ):
        r.add(k, float(h5[f]), fmt, src13, f"h5/{f}")
    r.add("pSevenViolations", d13["p7_violations"], "d", src13, "p7_violations")
    fpc = d13["fixed_point_status_counts"]
    r.add("fixedPointRuns", sum(fpc.values()), "d", src13, "sum fixed_point_status_counts")
    r.add(
        "fixedPointConverged",
        fpc.get("converged", 0),
        "d",
        src13,
        "fixed_point_status_counts/converged",
    )
    r.add(
        "hFourShare",
        d13["h4"]["median_share_outside_summer"] * 100,
        ".0f",
        src13,
        "h4/median_share_outside_summer x 100",
    )
    r.add("hFourPsi", d13["h4"]["median_psi"], ".2f", src13, "h4/median_psi")
    mm = r.csv("results/e13/month_metrics.csv")
    o = mm[(mm["mode"] == "open_loop") & (mm["mix"] == "interruptible") & (mm["baseline"] == "B0")]
    for cls, ck in (("summer", "Summer"), ("shoulder", "Shoulder"), ("winter", "Winter")):
        g = o[o["month_class"] == cls]
        r.add(
            f"reduceFive{ck}",
            float(g[g["d_gw"] == 5.0]["reduction_mw"].mean()),
            ",.0f",
            "results/e13/month_metrics.csv",
            f"mean reduction_mw, open_loop interruptible B0, {cls}, 5 GW",
        )
        r.add(
            f"centralFive{ck}",
            float(g[g["d_gw"] == 5.0]["centralized_reduction_mw"].mean()) / 1000,
            ".1f",
            "results/e13/month_metrics.csv",
            f"mean centralized_reduction_mw / 1000, {cls}, 5 GW",
        )
    fp = r.csv("results/e13/fixed_point_status.csv")
    r.add(
        "flipLo",
        float(fp["flip_share"].min()),
        ".1f",
        "results/e13/fixed_point_status.csv",
        "min flip_share",
    )
    r.add(
        "flipHi",
        float(fp["flip_share"].max()),
        ".1f",
        "results/e13/fixed_point_status.csv",
        "max flip_share",
    )
    # E14 alignment
    s14 = r.csv("results/e14/table_s14.csv").set_index(["schedule", "indicator"])
    for sched, sk in (
        ("4CP/interruptible", "Four"),
        ("12CP/interruptible", "Twelve"),
        ("12CP/deferrable_rebound", "Rebound"),
    ):
        for ind, ik in (
            ("s_gross", "Gross"),
            ("s_net", "Net"),
            ("s_adder", "Adder"),
            ("s_price", "Price"),
            ("s_emergency", "Emergency"),
            ("s_temp", "Temp"),
        ):
            row = s14.loc[(sched, ind)]
            r.add(
                f"align{sk}{ik}",
                float(row["A"]),
                ".1f",
                "results/e14/table_s14.csv",
                f"A[{sched},{ind}]",
            )
    cov14 = [f"covered/A{i}" for i in (1, 2, 3, 5)]
    for ind, ik in (("s_gross", "Gross"), ("s_emergency", "Emergency")):
        vals = [float(s14.loc[(c, ind), "A"]) for c in cov14]
        r.add(
            f"alignCovered{ik}Lo",
            min(vals),
            ".0f",
            "results/e14/table_s14.csv",
            f"min A over covered A1,A2,A3,A5, {ind}",
        )
        r.add(
            f"alignCovered{ik}Hi",
            max(vals),
            ".0f",
            "results/e14/table_s14.csv",
            f"max A over covered A1,A2,A3,A5, {ind}",
        )
    for ind, ik in (("s_gross", "Gross"), ("s_emergency", "Emergency")):
        r.add(
            f"alignCoveredFlat{ik}",
            float(s14.loc[("covered/A4", ind), "A"]),
            ".1f",
            "results/e14/table_s14.csv",
            f"A[covered/A4,{ind}]",
        )
    r.add(
        "coveredFlatMWh",
        float(s14.loc[("covered/A4", "s_gross"), "curtailed_mwh"]),
        ",.0f",
        "results/e14/table_s14.csv",
        "curtailed_mwh[covered/A4]",
    )
    src14, d14 = r.summary("e14")
    for ind, ik in (
        ("s_net", "Net"),
        ("s_adder", "Adder"),
        ("s_price", "Price"),
        ("s_emergency", "Emergency"),
    ):
        for f, fk in (("difference", ""), ("lo90", "Lo"), ("hi90", "Hi")):
            r.add(f"hSixB{ik}{fk}", float(d14["h6b"][ind][f]), ".2f", src14, f"h6b/{ind}/{f}")
    r.add("hSixAFour", d14["h6a"]["4CP"]["positive_count"], "d", src14, "h6a/4CP/positive_count")
    r.add(
        "hSixATwelve", d14["h6a"]["12CP"]["positive_count"], "d", src14, "h6a/12CP/positive_count"
    )
    # E15 robustness
    src15, d15 = r.summary("e15")
    robust = sorted(k for k, v in d15["verdicts"].items() if v["verdict"] == "robust")
    r.add("robustCount", len(robust), "d", src15, "count verdicts == robust")
    r.add("hcCount", len(d15["verdicts"]), "d", src15, "count verdicts")
    r.add(
        "solverTolChange",
        d15["solver_tolerance_max_relative_change"] * 100,
        ".3f",
        src15,
        "solver_tolerance_max_relative_change x 100",
    )
    # E16 designs
    src16, d16 = r.summary("e16")
    r.add(
        "robustDominancePairs",
        len(d16["robust_dominance_public"]),
        "d",
        src16,
        "len robust_dominance_public",
    )
    mo = d16["mean_over_periods"]
    for des, dk in (
        ("4CP", "Four"),
        ("12CP", "Twelve"),
        ("12CP+LLMBD", "Adopted"),
        ("12CP-net", "Net"),
        ("stress-weighted", "Stress"),
        ("1CP", "One"),
        ("LLMBD-100", "Full"),
        ("LLMBD-carve-out", "Carve"),
    ):
        r.add(
            f"oOne{dk}",
            mo[des]["o1_private_value"] / 1000,
            ".1f",
            src16,
            f"mean_over_periods/{des}/o1_private_value / 1000",
        )
        r.add(
            f"oTwo{dk}",
            mo[des]["o2_stress_reduction_mw"],
            ",.0f",
            src16,
            f"mean_over_periods/{des}/o2_stress_reduction_mw",
        )
        r.add(
            f"oThree{dk}",
            mo[des]["o3_flat_charge"] / 1e6,
            ".2f",
            src16,
            f"mean_over_periods/{des}/o3_flat_charge / 1e6",
        )
        r.add(
            f"oFour{dk}",
            mo[des]["o4_residual_charge"] / 1e9,
            ".2f",
            src16,
            f"mean_over_periods/{des}/o4_residual_charge / 1e9",
        )
    rk = d16["rankings_under_stated_weights_public"]["equal"]["share_of_draws_ranked_first"]
    r.add(
        "rankOneCPEqual",
        rk.get("1CP", 0.0) * 100,
        ".0f",
        src16,
        "rankings/equal/share_of_draws_ranked_first/1CP x 100",
    )
    # E17 incidence
    src17, d17 = r.summary("e17")
    h7 = d17["h7b"]
    fr = h7["flat_share_ratio_12cp_over_4cp_base"]
    r.add("flatRise", fr["median"] * 100, ".1f", src17, "h7b/flat_share_ratio.../median x 100")
    r.add("flatRiseLo", fr["min"] * 100, ".1f", src17, "h7b/flat_share_ratio.../min x 100")
    r.add("flatRiseHi", fr["max"] * 100, ".1f", src17, "h7b/flat_share_ratio.../max x 100")
    rates = [
        h7[f"noncovered_rate_change_llmbd_vs_12cp_covered_{c}gw"]["median"] for c in (5, 10, 20)
    ]
    r.add(
        "llmbdRateLo",
        -max(rates) * 100,
        ".1f",
        src17,
        "-max over C of noncovered_rate_change_llmbd_vs_12cp median x 100",
    )
    r.add(
        "llmbdRateHi",
        -min(rates) * 100,
        ".1f",
        src17,
        "-min over C of noncovered_rate_change_llmbd_vs_12cp median x 100",
    )
    shares = [h7[f"covered_share_llmbd_covered_{c}gw"]["median"] for c in (5, 10, 20)]
    r.add("coveredShareLo", min(shares) * 100, ".1f", src17, "min covered_share_llmbd median")
    r.add("coveredShareHi", max(shares) * 100, ".1f", src17, "max covered_share_llmbd median")
    r.add(
        "coveredShareTen",
        h7["covered_share_llmbd_covered_10gw"]["median"] * 100,
        ".1f",
        src17,
        "covered_share_llmbd_covered_10gw median x 100",
    )
    cap = h7["noncovered_rate_change_capping_vs_no_capping_covered_10gw"]["median"]
    r.add(
        "cappingRateRise",
        cap * 100,
        ".1f",
        src17,
        "noncovered_rate_change_capping_vs_no_capping_covered_10gw median x 100",
    )
    prem = [
        v["llmbd_premium_over_ordinary"]["median"]
        for v in d17["covered_archetype_charges_10gw"].values()
    ]
    r.add(
        "llmbdPremiumLo",
        min(prem) / 1000,
        ".1f",
        src17,
        "min covered_archetype_charges_10gw/*/llmbd_premium_over_ordinary/median / 1000",
    )
    r.add("llmbdPremiumHi", max(prem) / 1000, ".1f", src17, "max ... / 1000")
    resp = [
        h7[f"rate_change_from_response_{rn}_flexible_{f}gw"]["median"]
        for rn in ("4CP", "12CP")
        for f in (1, 5)
    ]
    r.add("responseRateLo", min(resp) * 100, ".1f", src17, "min rate_change_from_response median")
    r.add("responseRateHi", max(resp) * 100, ".1f", src17, "max rate_change_from_response median")
    dsp = d17["dsp"]
    r.add(
        "dspSigned",
        sum(dsp["share_up"]) + sum(dsp["share_down"]),
        "d",
        src17,
        "sum dsp/share_up + dsp/share_down",
    )
    r.add("dspYears", len(dsp["years"]), "d", src17, "len dsp/years")
    r.add("allocations", d17["h7a"]["allocations"], "d", src17, "h7a/allocations")
    mant, expo = f"{d17['h7a']['max_residual_usd']:.1e}".split("e")
    r.add(
        "maxResidual",
        f"{mant}\\times 10^{{{int(expo)}}}",
        "s",
        src17,
        "h7a/max_residual_usd (LaTeX math)",
    )
    lg = [x for x in dsp["largest_latest_year"] if x["name"].startswith("ONCOR")][0]
    r.add("oncorLo", lg["change_lo"] * 100, ".1f", src17, "dsp/largest_latest_year/ONCOR/change_lo")
    r.add("oncorHi", lg["change_hi"] * 100, ".1f", src17, "dsp/largest_latest_year/ONCOR/change_hi")
    # E18 verification
    src18, d18 = r.summary("e18")
    r.add("eEighteenChecks", len(d18["checks"]), "d", src18, "len checks")
    r.add(
        "eEighteenPassed", sum(c["passed"] for c in d18["checks"]), "d", src18, "sum checks/passed"
    )
    mass = d18["incentive_mass_ratio_diagnostic"]
    r.add(
        "massFour",
        mass["4CP/M2iso/decision"]["mean"],
        ".2f",
        src18,
        "incentive_mass_ratio_diagnostic/4CP/M2iso/decision/mean",
    )
    r.add(
        "massTwelve",
        mass["12CP/M2iso/decision"]["mean"],
        ".2f",
        src18,
        "incentive_mass_ratio_diagnostic/12CP/M2iso/decision/mean",
    )
    tests = r.csv("results/validation/e18_tests.csv")
    r.add("unitTests", len(tests), "d", "results/validation/e18_tests.csv", "rows")
    return r


def write(root: Path) -> Registry:
    reg = build(root)
    out = root / "paper" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    lines = [
        "% Generated by studies/ercot12cp/tables/values.py from result files. Do not edit.",
        "\\makeatletter",
        "\\newcommand{\\V}[1]{\\@ifundefined{val@#1}{\\errmessage{Undefined value key #1}}"
        "{\\@nameuse{val@#1}}}",
    ]
    for k, (v, _, _) in sorted(reg.entries.items()):
        lines.append(f"\\@namedef{{val@{k}}}{{{v}}}")
    lines.append("\\makeatother")
    (out / "values.tex").write_text("\n".join(lines) + "\n")
    with (out / "value_sources.csv").open("w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["key", "value", "source", "field"])
        for k, (v, s, f) in sorted(reg.entries.items()):
            wr.writerow([k, v.replace("\\textminus{}", "-"), s, f])
    return reg
