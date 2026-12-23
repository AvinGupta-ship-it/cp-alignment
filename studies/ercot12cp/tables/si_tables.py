# ruff: noqa: E501
"""Supplementary tables S1-S19 as LaTeX, from result files only.

Each table is written to ``paper/generated/si/tableSxx.tex``. Table numbers follow the
experiment specification (S1 for E01, S2 for E02, ...); S4 holds the billing-engine
reproduction, S18 the analytical checks and S19 the complete hypothesis outcomes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

R = r">{\raggedright\arraybackslash}"


def _minus(text: str) -> str:
    return re.sub(r"(?<![\w\-{])-(?=\d)", r"\\textminus{}", text)


def _esc(x: Any) -> str:
    s = str(x)
    return s.replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def f(x: Any, fmt: str = ".2f") -> str:
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "--"
    if isinstance(x, str):
        return _esc(x)
    return format(x, fmt)


def ci(v: float, lo: float, hi: float, fmt: str = ".2f") -> str:
    return f"{f(v, fmt)} [{f(lo, fmt)}, {f(hi, fmt)}]"


def table(
    label: str,
    caption: str,
    header: Sequence[str],
    rows: Sequence[Sequence[str]],
    spec: str,
    long: bool = False,
    size: str = "\\footnotesize",
) -> str:
    head = " & ".join(header) + r" \\"
    body = "\n".join(" & ".join(r) + r" \\" for r in rows)
    cap = rf"\caption*{{\textbf{{Table {label}.}} {caption}}}"
    if long:
        return (
            f"{{{size}\n\\begin{{longtable}}{{{spec}}}\n{cap}\\\\\n\\toprule\n{head}\n\\midrule\n"
            f"\\endfirsthead\n\\toprule\n{head}\n\\midrule\n\\endhead\n\\bottomrule\n\\endlastfoot\n"
            f"{body}\n\\end{{longtable}}}}\n"
        )
    return (
        f"\\begin{{table}}[!htbp]\n\\centering\n{cap}\n{size}\n\\begin{{tabular}}{{{spec}}}\n\\toprule\n"
        f"{head}\n\\midrule\n{body}\n\\bottomrule\n\\end{{tabular}}\n\\end{{table}}\n"
    )


def summary(root: Path, exp: str) -> dict[str, Any]:
    path = "results/validation/e18_report.json" if exp == "e18" else f"results/{exp}/summary.json"
    doc = json.loads((root / path).read_text())
    return doc.get("results", doc)


def s1(root: Path) -> str:
    t = pd.read_csv(root / "results/validation/e01_match_table.csv")
    t = t[t["proxy_series"] == "demand_mw"]
    rows = []
    for y, g in t.groupby("year"):
        rows.append(
            [
                str(y),
                str(len(g)),
                str(int(g["exact"].sum())),
                str(int(g["within_1"].sum())),
                f(g["pct_error_at_official"].abs().median(), ".3f"),
                f(g["pct_error_at_official"].abs().max(), ".3f"),
            ]
        )
    rows.append(
        [
            "All",
            str(len(t)),
            str(int(t["exact"].sum())),
            str(int(t["within_1"].sum())),
            f(t["pct_error_at_official"].abs().median(), ".3f"),
            f(t["pct_error_at_official"].abs().max(), ".3f"),
        ]
    )
    return table(
        "S1",
        "Reproduction of official 4CP intervals by the interchange-adjusted system demand proxy "
        "(confirmatory sample). Exact: same 15-minute interval; within one: offset of at most one "
        "interval; errors are absolute percentage errors of the proxy at the official interval.",
        ["Summer", "Months", "Exact", "Within one", "Median error (\\%)", "Max error (\\%)"],
        rows,
        "rrrrrr",
    )


def s2(root: Path) -> str:
    c = pd.read_csv(root / "results/e02/event_catalog_12cp.csv")
    c = c[(c["series"] == "demand_mw") & c["period_end_year"].between(2016, 2026) & c["eligible"]]
    summer = c["month"].isin([6, 7, 8, 9])
    rows = []
    for p, g in c.groupby("period_end_year"):
        gs, go = g[summer.loc[g.index]], g[~summer.loc[g.index]]
        rows.append(
            [
                str(p),
                str(len(g)),
                str(int((g["p_identified"] >= 0.9).sum())),
                f(gs["g2_pct"].median(), ".2f") if len(gs) else "--",
                f(go["g2_pct"].median(), ".2f") if len(go) else "--",
                f(gs["near_2pct_days"].median(), ".0f") if len(gs) else "--",
                str(int(gs["official_4cp_in_window"].fillna(False).astype(bool).sum()))
                if len(gs)
                else "--",
            ]
        )
    return table(
        "S2",
        "Counterfactual 12CP event catalog by 12CP period (October to September, labeled by the "
        "ending year). Identified: identification probability of at least 0.9 under the proxy-error "
        "model. Separation $g_2$ is the gap between the monthly peak window and the second-highest "
        "window on a different day, as a share of the peak. The first period with interchange data "
        "is partial.",
        [
            "Period",
            "Months",
            "Identified",
            "$g_2$ summer (\\%)",
            "$g_2$ other (\\%)",
            "Near-peak days, summer",
            "4CP in window",
        ],
        rows,
        "rrrrrrr",
    )


def s3(root: Path) -> str:
    d = summary(root, "e03")
    rows = []
    for rule, lab in (
        ("4CP_summer", "4CP, summer"),
        ("12CP_summer", "12CP, summer"),
        ("12CP_winter", "12CP, winter"),
        ("12CP_spring", "12CP, spring"),
        ("12CP_fall", "12CP, fall"),
    ):
        r = d[rule]
        rows.append(
            [lab, str(r.get("n", ""))]
            + [
                f(r[k] * 100, ".0f")
                for k in ("share_s_gross", "share_s_net", "share_s_adder", "share_s_price")
            ]
        )
    return table(
        "S3",
        "Share of measured intervals (4CP) or windows (12CP) that coincide with each stress "
        "indicator (\\%). Gross and net load: top 1\\,\\% of intervals of the local year; adder: "
        "real-time reserve or reliability price adder above zero; price: hub price of at least "
        "1,000~USD/MWh.",
        ["Rule and season", "$n$", "Gross load", "Net load", "Adder", "Price"],
        rows,
        "lrrrrr",
    )


def s4(root: Path) -> str:
    t = pd.read_csv(root / "results/validation/component_a_4cp_reproduction.csv")
    rows = [
        [
            str(r.year),
            str(r.n_dsp),
            f(r.ercot_average_published_mw, ",.1f"),
            f(r.ercot_average_reproduced_mw, ",.1f"),
            f(r.dsp_average_max_abs_err_mw, ".1e"),
        ]
        for r in t.itertuples()
    ]
    return table(
        "S4",
        "Reproduction of ERCOT's published 4CP calculations by the billing engine: ERCOT average "
        "4CP demand and the largest absolute error over DSP averages.",
        ["Year", "DSPs", "Published (MW)", "Reproduced (MW)", "Max DSP error (MW)"],
        rows,
        "rrrrr",
        long=True,
    )


def s5(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e05/table_s5.csv", dtype={"resolution": str})
    rows = []
    for res, g in t.groupby("resolution", sort=False):
        w = g["n"]
        hi = g[g["lf_bin"].isin(["0.8-0.9", ">=0.9"])]
        rows.append(
            [
                {
                    "15": "15 min",
                    "30r": "30 min rolling",
                    "30c": "30 min clock",
                    "60": "60 min",
                }.get(str(res), str(res)),
                f(int(w.sum()), ","),
                f((g["share_binding_cpd"] * w).sum() / w.sum() * 100, ".1f"),
                f((g["share_binding_ncp"] * w).sum() / w.sum() * 100, ".1f"),
                f((g["share_binding_cp12"] * w).sum() / w.sum() * 100, ".2f"),
                f(g["max_omega_cpd"].max() * 100, ".2f"),
                f(hi["max_w250_avg_cpd"].max() * 100, ".2f") if len(hi) else "--",
            ]
        )
    a = table(
        "S5a",
        "LLMBD regimes of new covered interconnections, by NCP metering resolution, over facility "
        "profile-years crossed with the grid of contracted-to-peak ratios $\\kappa$ (cases): share of cases (\\%) in which each term of the minimum bill binds, the "
        "largest excess $\\omega$ of 12CP demand over NCP, and the largest capturable slice "
        "$W_{250}$ for load factors of at least 0.8 (all as \\% of CPD where applicable). The "
        "$W_{250}$ column is exploratory (changelog 1.5.0).",
        [
            "NCP metering",
            "Cases",
            "0.85 CPD binds",
            "NCP binds",
            "12CP binds",
            "Max $\\omega$",
            "Max $W_{250}$",
        ],
        rows,
        "lrrrrrr",
    )
    e = pd.read_csv(root / "results/e11/expansions.csv")
    rows_b = []
    for r in e.itertuples():
        m = re.match(r"s([\d.]+)_(inc|tot)_tic([\d.]+)", r.scenario)
        if m:
            share, basis, tic = m.groups()
            rows_b.append(
                [
                    f"{float(share) * 100:.0f}",
                    "incremental" if basis == "inc" else "total",
                    tic,
                    f(r.share_retaining_12cp_incentive * 100, ".1f"),
                ]
            )
        else:
            rows_b.append(
                [_esc(r.scenario), "", "", f(r.share_retaining_12cp_incentive * 100, ".1f")]
            )
    b = table(
        "S5b",
        "Expanded interconnections (P2$'$): share of facility-years in which the 12CP term keeps a "
        "marginal incentive, by expansion size relative to the existing site, expansion basis and "
        "total interconnection capacity (TIC) relative to contracted demand.",
        ["Expansion (\\% of site)", "Basis", "TIC / CPD", "Keeps 12CP incentive (\\%)"],
        rows_b,
        "rlrr",
    )
    return a, b


def s6(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e06/table_s6.csv")
    t = t[(t["config"] == "eia930_full") & t["class"].isin(["all", "summer", "winter", "shoulder"])]
    rows = []
    for r in t.itertuples():
        rows.append(
            [
                r.rule,
                "09:00 D" if r.decision.startswith("day_of") else "15:00 D$-$1",
                r[4],
                str(r.n_months),
                f(r.brier_m0, ".4f"),
                f(r.brier_m2, ".4f"),
                ci(r.bss_m2_vs_m0, r.bss_lo90, r.bss_hi90),
                f(r.cal_slope_m2, ".2f"),
                f(r.cal_slope_m2_iso, ".2f"),
                f(r.daily_peak_mape, ".2f"),
            ]
        )
    a = table(
        "S6a",
        "Forecast skill of public peak probabilities (EIA-930 configuration, test years 2018--2026). "
        "Brier scores for climatology (M0) and the scenario model (M2); Brier skill of M2 against M0 "
        "with 90\\,\\% block-bootstrap intervals; calibration slopes of M2 and of isotonic-"
        "recalibrated M2 (acceptance range 0.8--1.2); daily-peak MAPE (\\%).",
        [
            "Rule",
            "Decision",
            "Months",
            "$n$",
            "Brier M0",
            "Brier M2",
            "BSS M2",
            "Slope M2",
            "Slope iso",
            "MAPE",
        ],
        rows,
        "llllrrlrrr",
        size="\\scriptsize",
    )
    p = pd.read_csv(root / "results/e06/table_s6_paired.csv")
    rows_b = [
        [
            r.rule,
            "09:00 day-of" if r.decision.startswith("day_of") else "15:00 day-ahead",
            _esc(r[3]),
            str(r.n_days),
            ci(r.bss_a_vs_b, r.bss_lo90, r.bss_hi90),
        ]
        for r in p.itertuples()
    ]
    b = table(
        "S6b",
        "ERCOT's seven-day load forecast against the EIA-930 forecast on matched days, 2025--2026: "
        "Brier skill of the ERCOT-based scenario model relative to the EIA-930-based model, with "
        "90\\,\\% intervals. Exploratory (changelog 1.1.0).",
        ["Rule", "Decision", "Months", "Days", "BSS (ERCOT vs EIA-930)"],
        rows_b,
        "lllrl",
    )
    return a, b


def s7(root: Path) -> str:
    t = pd.read_csv(root / "results/e06/table_s7.csv")
    t = t[(t["config"] == "eia930_full") & t["decision"].str.startswith("day_of")]
    rows = [
        [
            r.rule,
            r.model,
            str(r.budget),
            f(r.recall, ".2f"),
            f(r.alerts_per_month, ".1f"),
            f(r.false_alarms_per_capture, ".1f"),
        ]
        for r in t.sort_values(["rule", "model", "budget"]).itertuples()
    ]
    return table(
        "S7",
        "Alert trade-offs at the 09:00 decision (EIA-930 configuration): share of measured periods "
        "captured (recall), realized alerted hours per month and false alarms per capture, for "
        "budgeted alert hours per month.",
        ["Rule", "Model", "Budget (h)", "Recall", "Alerts per month", "False alarms per capture"],
        rows,
        "llrrrr",
        long=True,
    )


def s8(root: Path) -> str:
    t = pd.read_csv(root / "results/e07/table_s8.csv")
    rows = [
        [
            "; ".join(_esc(x).replace("\\_", " ") for x in (r.config, r.rates, r.slots)),
            r.contract,
            f(r.v, ",.0f"),
            ci(r.alpha_4, r.alpha_4_lo90, r.alpha_4_hi90),
            ci(r.alpha_12, r.alpha_12_lo90, r.alpha_12_hi90),
            ci(r.delta, r.delta_lo90, r.delta_hi90),
            _esc(r.status),
        ]
        for r in t.itertuples()
    ]
    return table(
        "S8",
        "Information attainability $\\alpha$ of the interruptible load, all configurations, with "
        "90\\,\\% block-bootstrap intervals. The confirmatory analysis is EIA-930, common 2026 rate, "
        "even spread of hour probabilities over intervals, fixed-price (hedged) contract; other rows "
        "are sensitivities or exploratory analyses as labeled.",
        [
            "Forecast; rates; slots",
            "Contract",
            "$v$",
            "$\\alpha_4$",
            "$\\alpha_{12}$",
            "$\\Delta\\alpha$",
            "Status",
        ],
        rows,
        R + "p{0.16\\linewidth}lrlll" + R + "p{0.11\\linewidth}",
        long=True,
        size="\\scriptsize",
    )


ARCH = {
    "A1": "A1 inference",
    "A2": "A2 training",
    "A3-6h": "A3 batch, 6 h",
    "A3-24h": "A3 batch, 24 h",
    "A3-72h": "A3 batch, 72 h",
    "A4": "A4 mining",
    "A5": "A5 mixed site",
}


def s9(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e08/table_s9.csv")
    t = t[(t["v_case"] == "central") & (t["information"] == "public") & t["archetype"].isin(ARCH)]
    rows = []
    for a in ARCH:
        for contract in ("hedged", "exposed"):
            for rule in ("4CP", "12CP"):
                g = t[(t["archetype"] == a) & (t["contract"] == contract) & (t["rule"] == rule)]
                if g.empty:
                    continue
                r = g.iloc[0]
                rows.append(
                    [
                        ARCH[a],
                        f(r["v"], ",.0f"),
                        contract,
                        rule,
                        ci(r["net_median"] / 1e3, r["net_q25"] / 1e3, r["net_q75"] / 1e3, ".1f"),
                        f(r["transmission_savings_median"] / 1e3, ".1f"),
                        f(r["energy_savings_median"] / 1e3, ".1f"),
                        f(r["lost_mwh_median"] + r["deferred_mwh_median"], ".0f"),
                        f(r["peaks_captured"], ".1f"),
                    ]
                )
    a = table(
        "S9a",
        "Archetype outcomes with public information at the central value of computing $v$ "
        "(USD/MWh): median net value with interquartile range over test years, transmission and "
        "energy savings (thousand USD per MW-year), energy curtailed or deferred (MWh per MW-year) "
        "and measured periods captured per year.",
        [
            "Archetype",
            "$v$",
            "Contract",
            "Rule",
            "Net value",
            "Transmission",
            "Energy",
            "MWh moved",
            "Peaks",
        ],
        rows,
        "lrllrrrrr",
        long=True,
        size="\\scriptsize",
    )
    d = pd.read_csv(root / "results/e10/table_deferral_vs_loss.csv")
    d = d[d["information"] == "public"]
    rows_b = [
        [
            _esc(r.archetype),
            r.rule,
            r.contract,
            f(r.net_defer_median / 1e3, ".1f"),
            f(r.net_lost_median / 1e3, ".1f"),
            ci(r.diff_median / 1e3, r.diff_q25 / 1e3, r.diff_q75 / 1e3, ".1f"),
            f"{r.years_defer_better} of {r.years}",
        ]
        for r in d.itertuples()
    ]
    b = table(
        "S9b",
        "Deferral with rebound against loss of the same work (public information; thousand USD per "
        "MW-year): medians over test years, the paired difference with interquartile range, and the "
        "number of years in which deferral is better.",
        ["Archetype", "Rule", "Contract", "Deferral", "Loss", "Difference", "Years better"],
        rows_b,
        "lllrrll",
        long=True,
        size="\\scriptsize",
    )
    return a, b


FACTORS = {
    "skill": "Skill",
    "deadline_h": "Deadline",
    "kappa": "$\\kappa$",
    "load_factor": "Load factor",
    "v_log10": "$v$",
    "phi_p": "$\\phi_p$",
}


def s10(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e09/table_s10.csv")
    t = t[t["dv"] == "net"]
    rows = []
    for key, g in t.groupby("key", sort=False):
        vals = g.set_index("factor")
        rows.append(
            [_esc(key.replace("/", ", "))]
            + [f(vals.loc[k, "total"], ".2f") if k in vals.index else "--" for k in FACTORS]
        )
    a = table(
        "S10a",
        "Total Sobol indices of net value by archetype and rule (radial design, 128 base points; "
        "outcomes averaged over test years). Skill is a multiplier on the forecast's log error "
        "(0.5--1.5); $\\kappa$ the ratio of contracted to peak demand; $\\phi_p$ the share of energy "
        "at real-time prices.",
        ["Archetype, rule"] + list(FACTORS.values()),
        rows,
        "lrrrrrr",
    )
    v = pd.read_csv(root / "results/e09/surrogate_verification.csv")
    rel = (v["surrogate"] - v["e_rh"]).abs() / v["e_rh"].abs().clip(lower=1.0)
    rows_b = []
    for (rule, arch), g in v.groupby(["rule", "archetype"]):
        rr = rel.loc[g.index]
        rows_b.append(
            [
                rule,
                _esc(arch),
                str(len(g)),
                f(g["e_rh"].median() / 1e3, ".1f"),
                f(g["surrogate"].median() / 1e3, ".1f"),
                f(rr.median() * 100, ".1f"),
            ]
        )
    b = table(
        "S10b",
        "Verification of the greedy surrogate against the receding-horizon program on points drawn "
        "from the run's own seed: median net values (thousand USD per MW-year) and median absolute "
        "relative error.",
        ["Rule", "Archetype", "Points", "Receding horizon", "Surrogate", "Rel. error (\\%)"],
        rows_b,
        "llrrrr",
    )
    return a, b


def s11(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e11/table_break_even.csv")
    info = {
        "PF": "perfect foresight",
        "public_M0": "climatology (M0)",
        "public_M2": "scenario model (M2)",
        "public_M2iso": "recalibrated (M2iso)",
    }
    rows = [
        [
            r.rule,
            info.get(r.information, _esc(r.information)),
            ci(r.break_even_v, r.break_even_lo90, r.break_even_hi90, ",.0f"),
            f(r.H_at_break_even, ".1f"),
            f(r.determinant_captured, ".2f"),
            f(r.pf_v_star, ",.0f"),
        ]
        for r in t.itertuples()
    ]
    a = table(
        "S11a",
        "Break-even values of computing (USD/MWh) for the interruptible load at full depth under the "
        "P6 rule, with 90\\,\\% intervals; curtailment hours per MW of determinant $H$ and share of "
        "the determinant captured at the break-even point; analytical perfect-foresight value "
        "$R/H$. Exploratory (changelog 1.3.0).",
        ["Rule", "Information", "Break-even $v$", "$H$ (h)", "Captured", "$R/H$ analytical"],
        rows,
        "lllrrr",
    )
    c = pd.read_csv(root / "results/e11/covered_break_even.csv")
    rows_b = [
        [
            _esc(r.profile),
            f(r.capturable_depth_median * 100, ".1f"),
            f(r.deepest_depth * 100, ".1f"),
            f(r.H_deepest, ".0f"),
            f(r.v_star_deepest, ",.0f"),
            f(r.depth_with_v_star_ge_250 * 100, ".2f"),
            f(r.depth_with_v_star_ge_1000 * 100, ".2f"),
        ]
        for r in c.itertuples()
    ]
    b = table(
        "S11b",
        "Covered loads capping their own NCP (15-minute metering, billing years 2019--2026): median "
        "capturable depth $\\mathrm{NCP}-0.85\\,\\mathrm{CPD}$, deepest modeled depth, curtailment "
        "hours per MW of NCP removed at that depth and its break-even value (USD/MWh), and the "
        "depth whose average break-even value is at least 250 and 1,000~USD/MWh (\\% of CPD). "
        "Exploratory (changelog 1.5.0).",
        [
            "Profile",
            "Capturable (\\%)",
            "Deepest (\\%)",
            "$H$ (h)",
            "$v^*$",
            "Depth, $v^*\\ge 250$",
            "Depth, $v^*\\ge 1{,}000$",
        ],
        rows_b,
        "lrrrrrr",
    )
    return a, b


def s12(root: Path) -> str:
    t = pd.read_csv(root / "results/e12/table_s12.csv")
    rows = [
        [
            _esc(r.archetype),
            r.status,
            str(r.events_per_year),
            r.exclusivity_reading,
            _esc(r.alternative),
            f(r.break_even_availability_usd_per_mw_month, ",.0f"),
            f(r.windows_covered_share * 100, ".1f"),
        ]
        for r in t.itertuples()
    ]
    return table(
        "S12",
        "Hypothetical 24-hour-notice demand-management product (proposed 16 TAC \\S25.521, not "
        "adopted): break-even availability payment (USD per MW-month) against the best "
        "non-participating alternative, and the share of 12CP windows falling in deployment "
        "events. All product parameters are scenario values.",
        [
            "Archetype",
            "Status",
            "Events per year",
            "CP response",
            "Alternative",
            "Break-even",
            "Windows covered (\\%)",
        ],
        rows,
        "llrlllr",
        long=True,
        size="\\scriptsize",
    )


def s13(root: Path) -> tuple[str, str, str]:
    t = pd.read_csv(root / "results/e13/table_s13.csv")
    sel = t[(t["mode"] == "open_loop") & (t["rule"] == "12CP") & (t["baseline"] == "B0")]
    rows = [
        [
            r.mix,
            f(r.d_gw, ".0f"),
            r.month_class,
            str(r.months),
            f(r.gamma_mean, ".3f"),
            f(r.gamma_star_mean, ".3f"),
            f(r.centralized_reduction_mean / 1e3, ".2f"),
            f(r.moved_share * 100, ".0f"),
            str(r.violations),
        ]
        for r in sel.sort_values(["mix", "d_gw", "month_class"]).itertuples()
    ]
    a = table(
        "S13a",
        "Aggregate response, open loop, 12CP, baseline B0: efficiency $\\gamma$ and its bound "
        "$\\gamma^*$ (means over months with curtailment in the identified window), centralized "
        "reduction with the same energy (GW), share of months in which the peak moved to another "
        "window, and P7 violations.",
        [
            "Mix",
            "$D$ (GW)",
            "Months",
            "$n$",
            "$\\gamma$",
            "$\\gamma^*$",
            "Centralized (GW)",
            "Moved (\\%)",
            "P7 viol.",
        ],
        rows,
        "lrlrrrrrr",
        long=True,
        size="\\scriptsize",
    )
    fp = pd.read_csv(root / "results/e13/fixed_point_status.csv")
    rows_b = []
    for (rule, d), g in fp.groupby(["rule", "d_gw"]):
        rows_b.append(
            [
                rule,
                f(d, ".0f"),
                str(len(g)),
                str(int((g["status"] == "converged").sum())),
                str(int((g["status"] == "cycle").sum())),
                f(g["final_move_mw"].median(), ",.0f"),
                f"{g['flip_share'].min():.2f}--{g['flip_share'].max():.2f}",
            ]
        )
    b = table(
        "S13b",
        "Response-aware fixed point of the interruptible population with revenue-neutral rate "
        "feedback (five initializations, damping 0.5, tolerance 1~MW, at most 200 iterations): "
        "runs, converged runs, short cycles, median sup-norm move in the last iteration (MW), and "
        "intervals switching decision in the last ten iterations relative to intervals curtailed.",
        ["Rule", "$D$ (GW)", "Runs", "Converged", "Cycles", "Final move (MW)", "Switching ratio"],
        rows_b,
        "lrrrrrl",
    )
    h = pd.read_csv(root / "results/e13/h4_budgets.csv")
    rows_c = [
        [
            _esc(r.profile),
            str(r.budget_h),
            f(r.hours_4cp, ".1f"),
            f(r.hours_12cp, ".1f"),
            f(r.share_outside_summer_12cp * 100, ".0f"),
            f(r.psi, ".2f"),
            f(r.psi_at_4cp_intervals, ".2f"),
        ]
        for r in h.itertuples()
    ]
    c = table(
        "S13c",
        "Redistribution of a fixed curtailment-hour budget (H4): realized hours under each rule, "
        "share of 12CP hours outside June--September, and summer peak relief under 12CP relative "
        "to 4CP, $\\psi$, at the summer 12CP windows and at the 4CP intervals.",
        [
            "Profile",
            "Budget (h)",
            "Hours 4CP",
            "Hours 12CP",
            "Outside summer (\\%)",
            "$\\psi$",
            "$\\psi$ at 4CP intervals",
        ],
        rows_c,
        "lrrrrrr",
    )
    return a, b, c


IND = {
    "s_gross": "gross load",
    "s_net": "net load",
    "s_adder": "price adder",
    "s_price": "price $\\ge$ 1,000",
    "s_emergency": "emergency",
    "s_temp": "temperature",
}


def s14(root: Path) -> str:
    t = pd.read_csv(root / "results/e14/table_s14.csv")
    rows = [
        [
            _esc(r.schedule).replace("/", ", ").replace("\\_", " "),
            IND.get(r.indicator, _esc(r.indicator)),
            ci(r.A, r.A_lo90, r.A_hi90, ".1f"),
            f(r.curtailed_share_in_stress * 100, ".1f"),
            f(r.stress_share_of_intervals * 100, ".2f"),
            f(r.curtailed_mwh, ",.0f"),
        ]
        for r in t.itertuples()
    ]
    return table(
        "S14",
        "Alignment index $A$ of incentive-induced curtailment with each stress indicator, with "
        "90\\,\\% intervals: share of curtailed MWh in stress intervals, share of all intervals in "
        "stress, and curtailed MWh per MW-year (summed over test years for existing loads; covered "
        "loads cap their own NCP; their rows are exploratory, changelog 1.5.0).",
        ["Schedule", "Indicator", "$A$", "Curtailed in stress (\\%)", "Stress share (\\%)", "MWh"],
        rows,
        "llrrrr",
        long=True,
        size="\\scriptsize",
    )


def s15(root: Path) -> str:
    t = pd.read_csv(root / "results/e15/table_s15.csv")
    rows = []
    for r in t.itertuples():

        def num(x: Any) -> str:
            if isinstance(x, float) and np.isfinite(x):
                return f"{x:.3g}"
            return "--"

        rows.append(
            [
                r.hc,
                _esc(r.ablation),
                num(r.value),
                num(r.primary),
                num(r.ratio),
                "yes" if r.sign_same else "no",
                "yes" if r.within_factor_2 else "no",
            ]
        )
    return table(
        "S15",
        "Robustness of the headline conclusions (HC1--HC8) to each ablation: value under the "
        "ablation, primary value, their ratio, and whether the sign and the factor-of-two criterion "
        "hold. A conclusion is robust only if both hold for every ablation.",
        ["HC", "Ablation", "Value", "Primary", "Ratio", "Same sign", "Within 2$\\times$"],
        rows,
        R + "p{0.05\\linewidth}" + R + "p{0.36\\linewidth}rrrcc",
        long=True,
        size="\\scriptsize",
    )


def s16(root: Path) -> tuple[str, str]:
    d = summary(root, "e16")["mean_over_periods"]
    rows = [
        [
            _esc(k),
            f(v["o1_private_value"] / 1e3, ".1f"),
            f(v["o1_private_value_pf"] / 1e3, ".1f"),
            f(v["o2_stress_reduction_mw"], ",.0f"),
            f(v["o3_flat_charge"] / 1e6, ".2f"),
            f(v["o4_residual_charge"] / 1e9, ".3f"),
            f(v["new_loads_share"] * 100, ".1f"),
            f(v["rate_no_response"] / 1e3, ".2f"),
        ]
        for k, v in d.items()
    ]
    a = table(
        "S16a",
        "Revenue-equivalent designs with 10~GW of new large loads, means over periods 2019--2026: "
        "O1 private value per MW of flexible capacity with public information and with perfect "
        "foresight (thousand USD per MW-year), O2 reduction of mean net load over the top 1\\,\\% of "
        "intervals (MW), O3 flat 100~MW charge (million USD), O4 residual-class charge (billion "
        "USD), the new loads' share of TCOS and the rate before response (USD/kW-year).",
        ["Design", "O1", "O1 (PF)", "O2", "O3", "O4", "New loads (\\%)", "Rate"],
        rows,
        "lrrrrrrr",
    )
    dm = pd.read_csv(root / "results/e16/dominance.csv")
    designs = list(d)
    piv = dm.pivot_table(index="design", columns="over", values="share_of_draws", aggfunc="first")
    short = {k: str(i + 1) for i, k in enumerate(designs)}
    rows_b = [
        [f"{short[a]} {_esc(a)}"]
        + ["--" if a == b else f(piv.loc[a, b] * 100, ".0f") for b in designs]
        for a in designs
    ]
    b = table(
        "S16b",
        "Share of bootstrap draws (\\%) in which the row design weakly dominates the column design "
        "on all four outcomes and strictly on one. Robust dominance requires at least 80\\,\\%.",
        ["Design"] + [short[k] for k in designs],
        rows_b,
        "l" + "r" * len(designs),
    )
    return a, b


def s17(root: Path) -> tuple[str, str]:
    t = pd.read_csv(root / "results/e17/table_s17.csv")
    flat = t[(t["entity"] == "flat_100mw") & (t["scenario"] == "base")]
    piv = flat.pivot_table(index="period", columns="design", values="charge_usd", aggfunc="first")
    rows = [
        [str(p)]
        + [f(piv.loc[p, c] / 1e6, ".3f") for c in ("4CP", "12CP")]
        + [f(piv.loc[p, "12CP"] / piv.loc[p, "4CP"] * 100 - 100, ".1f")]
        for p in piv.index
    ]
    a = table(
        "S17a",
        "Annual charge of a flat 100~MW load under revenue-neutral rates with TCOS held at its 2026 "
        "value (million USD), and the change from 4CP to 12CP (\\%).",
        ["Period", "4CP", "12CP", "Change (\\%)"],
        rows,
        "rrrr",
    )
    s = pd.read_csv(root / "results/e17/dsp_summary.csv")
    rows_b = [
        [
            str(r.year),
            str(r.n_dsp),
            f(r.system_ratio_12_over_4, ".3f"),
            f"{r.envelope_lo:.3f}--{r.envelope_hi:.3f}",
            str(r.dsps_share_up),
            str(r.dsps_share_down),
            str(r.dsps_undetermined),
        ]
        for r in s.itertuples()
    ]
    b = table(
        "S17b",
        "Partial identification of DSP 12CP shares: ratio of the ERCOT 12CP to 4CP determinant, the "
        "envelope of 12CP-to-4CP ratios spanned by the weather-zone load shapes and a flat load, and "
        "the number of DSPs whose share is bounded above, below or undetermined.",
        ["Year", "DSPs", "ERCOT ratio", "Envelope", "Share up", "Share down", "Undetermined"],
        rows_b,
        "rrrlrrr",
    )
    return a, b


def s18(root: Path) -> str:
    d = summary(root, "e18")
    rows = [[_esc(c["check"]), "pass" if c["passed"] else "fail"] for c in d["checks"]]
    return table(
        "S18",
        "Analytical limits and negative controls (E18). The first row is the full unit and "
        "property test suite; P-rows are the propositions; the remaining rows are pipeline controls "
        "on ERCOT data for each rule.",
        ["Check", "Result"],
        rows,
        "ll",
        long=True,
    )


def s19(root: Path) -> str:
    """Complete hypothesis outcomes, including sub-hypotheses absent from main Table 3."""
    main = (root / "paper/generated/table3.tex").read_text()
    body = main.split("\\midrule\n", 1)[1].split("\\bottomrule", 1)[0].strip().splitlines()
    e05 = summary(root, "e05")
    e07 = pd.read_csv(root / "results/e07/table_s8.csv")
    conf = e07[
        (e07["config"] == "eia930_full")
        & (e07["rates"] == "common")
        & (e07["slots"] == "even")
        & (e07["contract"] == "hedged")
        & (e07["v"] == 100.0)
    ].iloc[0]
    s14 = pd.read_csv(root / "results/e14/table_s14.csv").set_index(["schedule", "indicator"])
    cov = [s14.loc[(f"covered/A{i}", "s_gross"), "A"] for i in (1, 2, 3, 5)]
    flat = s14.loc[("covered/A4", "s_gross"), "A"]
    extra = {
        "H2b": f"H2c & consequence & savings from capping 15 MW of a 100 MW site; break-even range & {e05['h2c']['annual_saving_usd_at_15_mw'] / 1e6:.2f} million USD per year; {e05['h2c']['break_even_usd_mwh_range'][0]:.0f}--{e05['h2c']['break_even_usd_mwh_range'][1]:.0f} USD/MWh & reported \\\\",
        "H3 ": f"H3 (sec.) & predictive & shortfall concentrated in shoulder months & $\\alpha_{{12}}$: summer {conf['alpha_12_summer']:.2f}, shoulder {conf['alpha_12_shoulder']:.2f}, winter {conf['alpha_12_winter']:.2f} & not borne out \\\\",
        "H6b": f"H6c & counterfactual & alignment of NCP capping by covered loads (gross load) & $A$ = {min(cov):.0f}--{max(cov):.0f} for inference, training, batch and mixed profiles; {flat:.1f} for the flatter mining profile & reported \\\\",
    }
    out = []
    for line in body:
        out.append(line)
        for k, v in extra.items():
            if line.startswith(k):
                out.append(v)
    rows_txt = "\n".join(out)
    spec = (
        R
        + "p{0.07\\linewidth}"
        + R
        + "p{0.13\\linewidth}"
        + R
        + "p{0.22\\linewidth}"
        + R
        + "p{0.30\\linewidth}"
        + R
        + "p{0.13\\linewidth}"
    )
    return (
        "{\\scriptsize\n\\begin{longtable}{" + spec + "}\n"
        "\\caption*{\\textbf{Table S19.} Complete hypothesis outcomes, including the "
        "sub-hypotheses and secondary predictions not shown in main Table~3. Intervals are 90\\,\\% "
        "bootstrap intervals unless stated; H1b uses 95\\,\\% proxy-uncertainty intervals.}\\\\\n"
        "\\toprule\n & Type & Estimand & Estimate & Decision \\\\\n\\midrule\n\\endfirsthead\n"
        "\\toprule\n & Type & Estimand & Estimate & Decision \\\\\n\\midrule\n\\endhead\n"
        "\\bottomrule\n\\endlastfoot\n" + rows_txt + "\n\\end{longtable}}\n"
    )


def write(root: Path) -> list[str]:
    out = root / "paper" / "generated" / "si"
    out.mkdir(parents=True, exist_ok=True)
    builders: list[tuple[str, Callable[[Path], Any]]] = [
        ("S1", s1),
        ("S2", s2),
        ("S3", s3),
        ("S4", s4),
        ("S5", s5),
        ("S6", s6),
        ("S7", s7),
        ("S8", s8),
        ("S9", s9),
        ("S10", s10),
        ("S11", s11),
        ("S12", s12),
        ("S13", s13),
        ("S14", s14),
        ("S15", s15),
        ("S16", s16),
        ("S17", s17),
        ("S18", s18),
        ("S19", s19),
    ]
    names = []
    for name, fn in builders:
        res = fn(root)
        parts = res if isinstance(res, tuple) else (res,)
        for i, text in enumerate(parts):
            suffix = "abc"[i] if len(parts) > 1 else ""
            fname = f"table{name}{suffix}.tex"
            (out / fname).write_text(
                "% Generated by studies/ercot12cp/tables/si_tables.py from result files. Do not edit.\n"
                + _minus(text)
            )
            names.append(fname)
    return names
