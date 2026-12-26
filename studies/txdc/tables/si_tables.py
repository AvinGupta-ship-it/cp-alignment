"""Supplementary tables for the flagship manuscript (paper/m3/si.tex), from result files only.

Writes paper/generated/si_txdc_*.tex.

Usage: python studies/txdc/tables/si_tables.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "paper" / "generated"
MODEL = {"EASIUR": "EASIUR", "InMAP-ISRM": "InMAP", "EPA-BPT-ICE": "EPA BPT"}


def write(name: str, header: str, rows: list[str], colspec: str) -> None:
    body = "\n".join(rows)
    text = (
        f"\\begin{{tabular}}{{{colspec}}}\n\\toprule\n{header} \\\\\n\\midrule\n{body}\n"
        "\\bottomrule\n\\end{tabular}\n"
    )
    (OUT / f"si_txdc_{name}.tex").write_text(text)


def episodes() -> None:
    a = pd.read_csv(ROOT / "results/e25/annual_summary.csv")
    rows = [
        f"{int(r.year)} & {int(r.episodes)} & {r.hours_below_watch:,.1f} & "
        f"{r.hours_below_eea1:,.2f} & {int(r.episodes_reaching_eea)} & "
        f"{int(r.deepest_implied_eea)} \\\\"
        for r in a.itertuples()
    ]
    write(
        "episodes",
        "Year & Episodes & Hours PRC $<$ 3,000 MW & Hours below EEA1 trigger & "
        "Episodes at EEA1+ & Deepest implied EEA",
        rows,
        "rrrrrr",
    )
    v = pd.read_csv(ROOT / "results/e25/validation_declared.csv")
    rows = []
    for r in v.itertuples():
        cov = "yes" if r.prc_coverage else "no"
        mn = f"{r.min_prc_mw:,.0f}" if pd.notna(r.min_prc_mw) else "--"
        imp = f"{int(r.implied_level)}" if pd.notna(r.implied_level) else "--"
        rows.append(f"{r.first_local_date} & {int(r.declared_level)} & {cov} & {mn} & {imp} \\\\")
    write(
        "declared",
        "First day & Declared EEA & PRC series & Minimum PRC (MW) & Implied EEA",
        rows,
        "lrlrr",
    )


def damages() -> None:
    s = pd.read_csv(ROOT / "results/e27/damages_per_mwh_summary.csv")
    rows = []
    for val in ("native", "common_vsl"):
        a = pd.read_csv(ROOT / f"results/e27/h12a_{val}.csv").set_index("model")
        b = pd.read_csv(ROOT / f"results/e27/h12b_{val}.csv").set_index("model")
        for mo, label in MODEL.items():
            r = s[(s["model"] == mo) & (s["valuation"] == val)].iloc[0]
            rows.append(
                f"{label} & {'native' if val == 'native' else 'common VSL'} & "
                f"{r['5%']:,.0f} & {r['50%']:,.0f} & {r['95%']:,.0f} & "
                f"{a.loc[mo, 'max_ratio_to_voll']:.3f} & "
                f"{b.loc[mo, 'share_site_intervals_damage_gt_price']:.3f} \\\\"
            )
    write(
        "damages",
        "Model & Valuation & 5\\,\\% & Median & 95\\,\\% & Max D/VOLL & Share D $>$ price",
        rows,
        "llrrrrr",
    )


def aermod() -> None:
    s = pd.read_csv(ROOT / "results/e28/aermod_summary.csv")
    m = pd.read_csv(ROOT / "results/e28/aermod_share_modelable_hours.csv")
    labels = {
        "primary": "primary",
        "stack_6m": "6 m stacks",
        "half_load": "half load",
        "urban": "urban",
    }
    rows = []

    def share(frame: pd.DataFrame, col: str, cfg: str, site: str, fence: float) -> str:
        sel = frame[
            (frame["config"] == cfg) & (frame["site"] == site) & (frame["fence_m"] == fence)
        ]
        return f"{100 * float(sel[col].iloc[0]):.0f}"

    for cfg, label in labels.items():
        cells = []
        for site in ("DFW", "SAT"):
            cells += [share(s, "share_above", cfg, site, f) for f in (30.0, 75.0, 150.0)]
            cells.append(share(m, "share_above_modelable", cfg, site, 75.0))
        rows.append(f"{label} & " + " & ".join(cells) + " \\\\")
    write(
        "aermod",
        "& \\multicolumn{4}{c}{Dallas--Fort Worth} & \\multicolumn{4}{c}{San Antonio} \\\\\n"
        "\\cmidrule(lr){2-5}\\cmidrule(lr){6-9}\nConfiguration & 30 m & 75 m & 150 m & 75 m$^*$ "
        "& 30 m & 75 m & 150 m & 75 m$^*$",
        rows,
        "lrrrrrrrr",
    )
    q = pd.read_csv(ROOT / "results/e28/aermod_ring_quantiles.csv")
    q = q[q["config"] == "primary"]
    rows = []
    for ring in sorted(q["ring_m"].unique()):
        cells = []
        for site in ("DFW", "SAT"):
            r = q[(q["site"] == site) & (q["ring_m"] == ring)].iloc[0]
            cells += [f"{r.median_ug_m3:,.0f}", f"{r.p90_ug_m3:,.0f}", f"{100 * r.share_above:.0f}"]
        rows.append(f"{ring:,.0f} & " + " & ".join(cells) + " \\\\")
    write(
        "rings",
        "& \\multicolumn{3}{c}{Dallas--Fort Worth} & \\multicolumn{3}{c}{San Antonio} \\\\\n"
        "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\nRing (m) & Median & P90 & \\% $>$ 188 & Median "
        "& P90 & \\% $>$ 188",
        rows,
        "rrrrrrr",
    )


def ablations() -> None:
    d = pd.read_csv(ROOT / "results/e34/ablations.csv")
    labels = {
        "primary": "primary",
        "stack_height": "elevated release",
        "epa_low": "EPA low pairing",
        "epa_high": "EPA high pairing",
        "common_vsl": "common VSL",
        "all_ap42": "all engines uncontrolled",
        "all_tier2": "all engines Tier 2",
        "target_2500": "target 2,500 MW",
    }
    rows = []
    for alt, label in labels.items():
        g = d[d["alternative"] == alt].set_index("model")
        cells = []
        for mo in MODEL:
            cells.append(f"{g.loc[mo, 'h12b_share_damage_gt_price']:.2f}")
        for mo in MODEL:
            cells.append(f"{100 * g.loc[mo, 'h15_median_reduction']:.0f}")
        cells.append(f"{g['h12a_max_ratio_to_voll'].max():.3f}")
        rows.append(f"{label} & " + " & ".join(cells) + " \\\\")
    write(
        "ablations",
        "& \\multicolumn{3}{c}{H12b share D $>$ price} "
        "& \\multicolumn{3}{c}{H15 median reduction (\\%)} & \\\\\n"
        "\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\n"
        "Alternative & EASIUR & InMAP & EPA & EASIUR & InMAP & EPA & Max D/VOLL",
        rows,
        "lrrrrrrr",
    )


def battery() -> None:
    med = pd.read_csv(ROOT / "results/e33/median_sigma_by_battery.csv", index_col=0)
    cost = pd.read_csv(ROOT / "results/e33/battery_cost_per_avoided_engine_mwh.csv")
    rows = []
    for h, r in med.iterrows():
        c = cost[cost["battery_h"] == h].set_index("deployment_h_per_year")
        costs = (
            [
                f"{c.loc[x, 'gross_cost_usd_per_avoided_engine_mwh']:,.0f}"
                for x in (10.0, 50.0, 160.0)
            ]
            if len(c)
            else ["--", "--", "--"]
        )
        rows.append(
            f"{h:g} & "
            + " & ".join(f"{v:.2f}" for v in r.to_numpy())
            + " & "
            + " & ".join(costs)
            + " \\\\"
        )
    write(
        "battery",
        "& \\multicolumn{4}{c}{Median $\\sigma$ by duration} "
        "& \\multicolumn{3}{c}{USD per avoided engine MWh} \\\\\n"
        "\\cmidrule(lr){2-5}\\cmidrule(lr){6-8}\n"
        "Battery (h) & 0.5 h & 1 h & 2 h & 4 h & 10 h/yr & 50 h/yr & 160 h/yr",
        rows,
        "rrrrrrrr",
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    episodes()
    damages()
    aermod()
    ablations()
    battery()
    print(sorted(p.name for p in OUT.glob("si_txdc_*.tex")))


if __name__ == "__main__":
    main()
