"""Table X3: outcomes of hypotheses H9-H16 from their decision files.

Writes ``paper/generated/tablex3.tex``. Each row states the prespecified criterion in short form,
the estimate that decides it and the decision as recorded by the experiment script.

Usage: python studies/txdc/tables/hypotheses.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]


def kv(rel: str) -> pd.Series:
    return pd.read_csv(ROOT / rel, index_col=0).iloc[:, 0]


def main() -> None:
    h9 = kv("results/e21/h9_decision.csv")
    h10 = kv("results/e22/h10_decision.csv")
    h11 = kv("results/e24/h11_decision.csv")
    h12 = pd.read_csv(ROOT / "results/e27/h12_decision.csv")
    h14 = kv("results/e29/h14_decision.csv")
    h15 = pd.read_csv(ROOT / "results/e31/h15_decision.csv")
    h16 = kv("results/e32/h16_decision.csv")
    h13p = ROOT / "results/e28/h13_decision_aermod.csv"
    h13 = kv("results/e28/h13_decision_aermod.csv") if h13p.exists() else None
    s9 = pd.read_csv(ROOT / "results/e24/share_sigma_ge_0p9_by_duration_and_share.csv")
    s9 = s9.set_index("duration_h")
    f15 = h15[h15["fleet"] == "10GW"].set_index("model")["median_reduction"]
    rows = [
        (
            "H9",
            "Union recall $\\ge$ 0.95; unseen fraction $\\le$ 0.10",
            f"recall {float(h9['union_recall']):.2f}; unseen {float(h9['unseen_fraction']):.2f} "
            f"(upper {float(h9['unseen_fraction_hi95']):.2f})",
            str(h9["decision"]),
        ),
        (
            "H10",
            "Existing permitted fleet meets the SB~6 threshold more often than planned",
            f"{int(float(h10['sites_with_both_quantities']))} site with both quantities public",
            str(h10["decision"]),
        ),
        (
            "H11",
            "$\\sigma \\ge 0.9$ for $d \\ge 0.5$~h in $\\ge$ 90\\,\\% of draws",
            f"share at 0.5 h, 50\\,\\% instruction: {float(s9.loc[0.5, '0.5']):.2f}",
            "not supported"
            if str(h11["h11_part1_all_campuses_ge_90pct"]) == "False"
            else "supported",
        ),
    ]
    for _, r in h12.iterrows():
        val = r["value"]
        try:
            val = f"{float(val):.3f}"
        except ValueError:
            val = str(val).replace("EPA-BPT-ICE", "EPA").replace("InMAP-ISRM", "InMAP")
            val = val.replace(";", "; ")
        rows.append(
            (
                f"H12{r['part']}",
                str(r["criterion"])
                .replace(">=", "$\\ge$")
                .replace("<", "$<$")
                .replace(" > ", " $>$ ")
                .replace("%", "\\,\\%")
                .replace(" x ", " $\\times$ "),
                val.replace("=", " "),
                str(r["decision"]),
            )
        )
    if h13 is not None:
        rows.append(
            (
                "H13",
                "Off-property 1-h NO$_2$ $>$ 188 $\\mu$g/m$^3$ in $\\ge$ 50\\,\\% of "
                "event hours (AERMOD)",
                "; ".join(
                    f"{part.split('=')[0].strip()} {float(part.split('=')[1]):.2f}"
                    for part in str(h13["primary_shares"]).split(";")
                )
                + " (75 m fence)",
                str(h13["decision"]),
            )
        )
    rows.append(
        (
            "H14",
            "Annual netting share $\\ge$ 0.8; shoulder lower by $\\ge$ 0.1",
            f"{float(h14['coverage_all_windows']):.2f}; {float(h14['summer_minus_shoulder']):.2f}",
            "supported"
            if str(h14["h14_part1_annual_coverage_ge_0p8"]) == "True"
            and str(h14["h14_part2_shoulder_lower_by_ge_0p1"]) == "True"
            else "not supported",
        )
    )
    dec15 = h15[h15["fleet"] == "10GW"].set_index("model")["decision"]
    rows.append(
        (
            "H15",
            "Damage-weighted cuts damages $\\ge$ 30\\,\\% vs pro rata in $\\ge$ 80\\,\\% of events",
            "; ".join(f"{m.split('-')[0]} {100 * v:.0f}\\,\\%" for m, v in f15.items()),
            "; ".join(f"{m.split('-')[0]}: {d}" for m, d in dec15.items()),
        )
    )
    rows.append(
        (
            "H16",
            "12CP/4CP value per self-generation hour $\\le$ 0.5 (upper bound)",
            str(h16["part2_bounds"]).replace("v=", "\\$").replace(";", "; "),
            str(h16["part2_decision"]),
        )
    )
    lines = [
        "\\begin{tabularx}{\\textwidth}{@{}l>{\\raggedright\\arraybackslash}X"
        ">{\\raggedright\\arraybackslash}p{4.2cm}>{\\raggedright\\arraybackslash}p{2.6cm}@{}}",
        "\\toprule",
        "Hyp. & Criterion (prespecified) & Estimate & Decision \\\\",
        "\\midrule",
    ]
    lines += [f"{a} & {b} & {c} & {d} \\\\" for a, b, c, d in rows]
    lines += ["\\bottomrule", "\\end{tabularx}"]
    out = ROOT / "paper/generated/tablex3.tex"
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
