# ruff: noqa: E501
"""Main-paper Tables 1-3 as LaTeX, from result files and the rule specifications.

Writes ``paper/generated/table1.tex``, ``table2.tex`` and ``table3.tex``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

RATE_2026 = 75_527.27


def _results(root: Path, exp: str) -> dict:
    path = {
        "e01": "results/validation/e01_summary.json",
        "e18": "results/validation/e18_report.json",
    }.get(exp, f"results/{exp}/summary.json")
    doc = json.loads((root / path).read_text())
    return doc.get("results", doc)


def table1(root: Path) -> str:
    e04 = _results(root, "e04")
    oa = e04["overview_arithmetic"]["rate_2026"]
    t1 = pd.read_csv(root / "results/e04/table1.csv")
    t1 = t1[t1["year"] >= 2019]
    rows = "\n".join(
        f"{int(r.year)} & {r.proxy_4cp_mw / 1000:.1f} & {r.proxy_12cp_mw / 1000:.1f} & "
        f"{r.rho_R:.3f} [{r.rho_R_lo95:.3f}, {r.rho_R_hi95:.3f}] & {r.rho_R_addback_4652:.3f} & "
        f"{r.rho_R_llmbd_10gw:.3f} \\\\"
        for r in t1.itertuples()
    )
    return rf"""\begin{{table}}[!htbp]
\centering
\caption{{Rules compared and revenue-neutral rate ratios. Panel A lists the features of the
two coincident-peak rules and the minimum bill with the clause that sets each. Panel B gives the
arithmetic for a constant 100 MW load at the 2026 postage-stamp rate. Panel C gives the
revenue-neutral rate ratio $\rho_R$ (4CP denominator over 12CP denominator) for matched years,
with 95\,\% proxy-uncertainty intervals, an add-back of 4,652 MW of historical peak-day response
to the 4CP denominator, and 10 GW of new covered load under the minimum bill.}}
\label{{tab:rules}}
\small
\begin{{tabular}}{{>{{\raggedright\arraybackslash}}p{{0.24\linewidth}}>{{\raggedright\arraybackslash}}p{{0.33\linewidth}}>{{\raggedright\arraybackslash}}p{{0.33\linewidth}}}}
\toprule
\multicolumn{{3}}{{l}}{{\textit{{A. Rule features}}}}\\
 & 4CP (before 2027) & 12CP (adopted, Project No.~58000) \\
\midrule
Intervals measured & four: the highest 15-minute settlement interval in each of June--September & twelve: the highest 30-minute period in each month, starting every 15 minutes \\
Determinant & DSP demand averaged over the four intervals & DSP demand averaged over the twelve periods, plus the LLMBD excess of covered loads \\
Measurement year & summer of the year before billing & 1 October to 30 September before billing \\
Rate & TCOS / ERCOT average 4CP & TCOS / sum of DSP billing demands (\S25.192(d)(1)) \\
Minimum bill & none & covered loads ($\geq$ 75 MW, new or expanded): greatest of 0.85 CPD, highest annual NCP and 12CP demand, for at least 15 years (\S25.193(f)) \\
Sources & \S25.192(b)(1), (d) in force from 2022; ERCOT Protocols \S9.17.1 & \S25.192(b)(3)--(6), (d), (f); \S25.193(f)(2)--(3) \\
\midrule
\multicolumn{{3}}{{l}}{{\textit{{B. Constant 100 MW load at {oa["usd_per_kw_yr"]:.2f} USD/kW-yr (fixed rate)}}}}\\
Annual charge (USD) & {oa["annual_charge_usd_4cp"]:,.0f} & {oa["annual_charge_usd_12cp"]:,.0f} \\
Value of 1 kW less at one measured interval (USD) & {oa["per_peak_usd_per_kw_4cp"]:.2f} & {oa["per_peak_usd_per_kw_12cp"]:.2f} \\
Incentive density at a measured interval (USD/MWh) & {oa["interval_value_usd_per_mwh_4cp"]:,.0f} & {oa["interval_value_usd_per_mwh_12cp"]:,.0f} \\
\bottomrule
\end{{tabular}}

\vspace{{0.6em}}
\begin{{tabular}}{{rrrlrr}}
\multicolumn{{6}}{{l}}{{\textit{{C. Revenue-neutral rate ratio, matched years (proxy demand)}}}}\\
\toprule
Year $p$ & 4CP (GW) & 12CP (GW) & $\rho_R$ [95\,\% interval] & with add-back & with 10 GW LLMBD \\
\midrule
{rows}
\bottomrule
\end{{tabular}}
\end{{table}}
"""


def table2(root: Path) -> str:
    e01 = _results(root, "e01")["confirmatory_sample"]
    comp = json.loads((root / "results/validation/component_a.json").read_text())
    comp = comp.get("results", comp)
    rows = [
        (
            "DS-01, DS-02",
            "ERCOT official 4CP intervals and DSP 4CP demands",
            "2002--2026",
            "observed",
            "DSP averages reproduced (Component A)",
        ),
        (
            "DS-03",
            "PUCT wholesale transmission charge matrices (TCOS, rate)",
            "2023--2026",
            "observed",
            "rate formula reproduced within published rounding",
        ),
        (
            "DS-05, DS-06, DS-12",
            "ERCOT fuel mix (15 min), wind and solar; EIA-930 hourly demand, "
            "interchange and day-ahead forecast",
            "2007--2026; EIA-930 from July 2015",
            "derived (system demand proxy)",
            f"official 4CP interval matched exactly in {e01['exact_rate'] * 100:.0f}\\,\\%, within one "
            f"interval in {e01['within_1_rate'] * 100:.0f}\\,\\% of {e01['n']} months; median absolute "
            f"error {e01['median_abs_pct_error_at_official']:.3f}\\,\\%",
        ),
        (
            "DS-04",
            "ERCOT hourly native load by weather zone",
            "2018--2026",
            "observed",
            "proxy cross-check; weather-zone load shapes (E17)",
        ),
        (
            "DS-07, DS-08, DS-14",
            "Real-time and day-ahead hub prices; reserve and reliability price adders",
            "2010--2026 (adders from June 2014)",
            "observed",
            "complete series",
        ),
        (
            "DS-09",
            "ERCOT conservation appeals and emergency operations",
            "2018--2026",
            "compiled from ERCOT documents",
            "32 event days; default hours where none stated",
        ),
        (
            "DS-11",
            "NOAA hourly station temperatures (ten first-order stations)",
            "2007--2026",
            "observed",
            "load-weighted by weather zone",
        ),
        (
            "DS-13",
            "ERCOT seven-day load forecast, as issued",
            "2020--2026",
            "observed",
            "2,214 postings, digests verified",
        ),
    ]
    body = "\n".join(" & ".join(r) + r" \\" for r in rows)
    return rf"""\begin{{table}}[!htbp]
\centering
\caption{{Data sources and validation. All inputs are public; identifiers refer to the data
contracts in the repository. Provenance: observed (published values), derived (constructed from
published values with a stated method), compiled (assembled from published documents).}}
\label{{tab:data}}
\small
\begin{{tabular}}{{>{{\raggedright\arraybackslash}}p{{0.12\linewidth}}>{{\raggedright\arraybackslash}}p{{0.28\linewidth}}>{{\raggedright\arraybackslash}}p{{0.14\linewidth}}>{{\raggedright\arraybackslash}}p{{0.11\linewidth}}>{{\raggedright\arraybackslash}}p{{0.21\linewidth}}}}
\toprule
ID & Content & Coverage & Provenance & Validation \\
\midrule
{body}
\bottomrule
\end{{tabular}}
\end{{table}}
"""


def table3(root: Path) -> str:
    e04, e05 = _results(root, "e04"), _results(root, "e05")
    e07 = pd.read_csv(root / "results/e07/table_s8.csv")
    e13, e14, e17, e16 = (_results(root, e) for e in ("e13", "e14", "e17", "e16"))
    conf = e07[
        (e07["config"] == "eia930_full")
        & (e07["rates"] == "common")
        & (e07["slots"] == "even")
        & (e07["contract"] == "hedged")
    ]
    d = {v: conf[conf["v"] == v].iloc[0] for v in (100.0, 1000.0, 5000.0)}
    n_below = sum(d[v]["delta_hi90"] < -0.05 for v in d)
    h5 = e13["h5"]
    h4 = e13["h4"]
    h6 = e14["h6a"]
    fr = e17["h7b"]["flat_share_ratio_12cp_over_4cp_base"]
    rows = [
        (
            "H1a",
            "proposition",
            "constant-load charge ratio under a fixed rate",
            f"{1 + e04['overview_arithmetic']['h1a_relative_difference']:.0f} (exact)",
            "holds",
        ),
        (
            "H1b",
            "descriptive",
            r"revenue-neutral rate ratio $\rho_R$, 2019--2026",
            f"median {e04['h1b']['median_rho_R']:.3f}; range {e04['h1b']['range_rho_R'][0]:.3f}--"
            f"{e04['h1b']['range_rho_R'][1]:.3f}; lower bound above 1.05 in "
            f"{e04['h1b']['years_lo95_above_1.05']} of 8 years",
            e04["h1b"]["verdict"],
        ),
        (
            "H2a",
            "proposition",
            "12CP conduct changes a covered load's LLMBD",
            f"{e05['h2a']['violations_15_and_30r']} violations in {e05['n_profile_years']:,} "
            "profile-years",
            e05["h2a"]["verdict"],
        ),
        (
            "H2b",
            "counterfactual",
            r"capturable slice $W_{250}$, load factor $\geq$ 0.8",
            f"maximum {e05['h2b']['worst_15_30r'] * 100:.1f}\\,\\% of CPD (15-minute NCP)",
            e05["h2b"]["verdict"],
        ),
        (
            "H3",
            "predictive",
            r"$\Delta\alpha = \alpha_{12} - \alpha_4$ (fixed-price contract)",
            "; ".join(
                f"$v$ = {v:,.0f}: {d[v]['delta']:.2f} [{d[v]['delta_lo90']:.2f}, "
                f"{d[v]['delta_hi90']:.2f}]"
                for v in d
            ),
            "supported" if n_below >= 2 else "inconclusive",
        ),
        (
            "H4",
            "counterfactual",
            r"share outside summer; $\psi$",
            f"{h4['median_share_outside_summer'] * 100:.0f}\\,\\%; {h4['median_psi']:.2f}",
            h4["verdict"],
        ),
        (
            "H5",
            "counterfactual",
            r"$\gamma_{\mathrm{shoulder}} - \gamma_{\mathrm{summer}}$ at 5 GW",
            f"{h5['difference']:.2f} [{h5['difference_lo90']:.2f}, {h5['difference_hi90']:.2f}]",
            h5["verdict"],
        ),
        (
            "H6a",
            "counterfactual",
            "gross-load alignment exceeds scarcity alignment",
            f"{h6['4CP']['positive_count']} of 4 (4CP), {h6['12CP']['positive_count']} of 4 (12CP) "
            "indicators",
            h6["verdict"],
        ),
        (
            "H6b",
            "counterfactual",
            r"$A_{12} - A_4$, scarcity indicators",
            "two of four intervals exclude zero",
            e14["h6b"]["direction"],
        ),
        (
            "H7a",
            "proposition",
            "allocations reconcile to TCOS",
            f"maximum residual {_sci(e17['h7a']['max_residual_usd'])} USD over "
            f"{e17['h7a']['allocations']} allocations",
            e17["h7a"]["verdict"],
        ),
        (
            "H7b",
            "descriptive",
            "flat-load share change, 4CP to 12CP",
            f"+{fr['median'] * 100:.1f}\\,\\% (range {fr['min'] * 100:.1f} to {fr['max'] * 100:.1f})",
            "rises in every year",
        ),
        (
            "H8",
            "exploratory",
            "robust dominance among eight designs",
            f"{len(e16['robust_dominance_public'])} dominance relations",
            "none",
        ),
    ]
    body = "\n".join(" & ".join(r) + r" \\" for r in rows)
    return rf"""\begin{{table}}[!htbp]
\centering
\caption{{Hypothesis outcomes against the prespecified decision rules. Intervals are 90\,\%
bootstrap intervals unless stated; H1b uses 95\,\% proxy-uncertainty intervals.}}
\label{{tab:hypotheses}}
\small
\begin{{tabular}}{{>{{\raggedright\arraybackslash}}p{{0.05\linewidth}}>{{\raggedright\arraybackslash}}p{{0.14\linewidth}}>{{\raggedright\arraybackslash}}p{{0.22\linewidth}}>{{\raggedright\arraybackslash}}p{{0.30\linewidth}}>{{\raggedright\arraybackslash}}p{{0.13\linewidth}}}}
\toprule
& Type & Estimand & Estimate & Decision \\
\midrule
{body}
\bottomrule
\end{{tabular}}
\end{{table}}
"""


def _sci(v: float) -> str:
    mant, expo = f"{v:.1e}".split("e")
    return f"${mant}\\times 10^{{{int(expo)}}}$"


def _minus(text: str) -> str:
    """Typeset a hyphen that starts a number as a minus sign."""
    return re.sub(r"(?<![\w\-{])-(?=\d)", r"\\textminus{}", text)


def write(root: Path) -> None:
    out = root / "paper" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in (("table1", table1), ("table2", table2), ("table3", table3)):
        (out / f"{name}.tex").write_text(
            "% Generated by studies/ercot12cp/tables/tables.py from result files. Do not edit.\n"
            + _minus(fn(root))
        )
