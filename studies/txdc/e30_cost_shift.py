"""E30: transmission cost shift and rate effect of net-metered co-located load (H14, P13).

From E29, the share f of a co-located load's 12CP determinant removed by netting against the
host generator's output is taken by month and overall (Thad Hill case, 33 windows). The shifted
determinant for a co-located load L is S = f L (P13). Under revenue neutrality the transmission
cost recovered from other customers rises by R S and the postage-stamp rate by the factor
D / (D - S), where D is the ERCOT-wide determinant.

Two rate bases are reported: the 2026 postage-stamp rate ($75.52727/kW-yr, Docket 59080, set on
4CP determinants) and the revenue-neutral 12CP rate obtained by holding the 2026 cost of
service fixed and dividing by the 2026 12CP determinant reconstructed in the parent program
(E04). Pipeline sizes are scenarios; the public record identifies individual arrangements but
no complete pipeline total.

Usage: python studies/txdc/e30_cost_shift.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "e30"
RATE_2026 = 75.52727  # $/kW-yr, R-13
PIPELINE_GW = (0.4, 1.0, 2.0, 5.0, 10.0)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    e04 = pd.read_csv(ROOT / "results/e04/table1.csv").set_index("year")
    d4 = float(e04.loc[2026, "official_4cp_mw"])
    d12 = float(e04.loc[2026, "proxy_12cp_mw"])
    rate12 = RATE_2026 * d4 / d12
    windows = pd.read_csv(ROOT / "results/e29/host_output_12cp_windows.csv")
    summary = pd.read_csv(ROOT / "results/e29/h14_decision.csv", index_col=0)["value"]
    f_all = float(summary["coverage_all_windows"])
    rows = []
    for gw in PIPELINE_GW:
        s_mw = f_all * gw * 1000.0
        for basis, rate, denom in (
            ("posted_2026", RATE_2026, d4),
            ("revenue_neutral_12cp", rate12, d12),
        ):
            rows.append(
                {
                    "pipeline_gw": gw,
                    "rate_basis": basis,
                    "rate_usd_per_kw_yr": rate,
                    "ercot_determinant_mw": denom,
                    "shifted_determinant_mw": s_mw,
                    "cost_shift_musd_per_yr": rate * s_mw / 1000.0,
                    "rate_increase_pct": 100.0 * (denom / (denom - s_mw) - 1.0),
                }
            )
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "cost_shift_by_pipeline.csv", index=False)
    monthly = windows.groupby("month")["coverage_400mw"].agg(["mean", "count"])
    monthly.columns = ["f_m_400mw", "windows"]
    monthly.to_csv(OUT / "netting_share_by_month.csv")
    meta = pd.Series(
        {
            "ercot_4cp_2026_mw": d4,
            "ercot_12cp_2026_mw": d12,
            "rate_posted_2026": RATE_2026,
            "rate_revenue_neutral_12cp_2026": rate12,
            "netting_share_all_windows": f_all,
        }
    )
    meta.to_csv(OUT / "inputs.csv", header=["value"])
    print(meta.to_string())
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
