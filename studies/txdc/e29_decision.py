"""H14 decision from E29 results: annual and seasonal coverage of a 400 MW co-located load by host
output at 12CP windows, and the transmission cost that net metering at those windows would shift.

Usage: python studies/txdc/e29_decision.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "e29"
RATE_USD_PER_KW_YR = 75.53  # 2026 network transmission rate (parent register; Appendix C)
LOAD_MW = 400.0
SHOULDER = {3, 4, 5, 10, 11}
SUMMER = {6, 7, 8, 9}


def main() -> None:
    df = pd.read_csv(RESULTS / "host_output_12cp_windows.csv")
    annual = df.groupby("calendar_year")["coverage_400mw"].agg(["mean", "size"])
    shoulder = df[df["month"].isin(SHOULDER)]["coverage_400mw"].mean()
    summer = df[df["month"].isin(SUMMER)]["coverage_400mw"].mean()
    f = df["coverage_400mw"].mean()
    shifted_mw = f * LOAD_MW
    out = {
        "windows": len(df),
        "coverage_all_windows": f,
        "coverage_shoulder_months": shoulder,
        "coverage_summer_months": summer,
        "summer_minus_shoulder": summer - shoulder,
        "h14_part1_annual_coverage_ge_0p8": f >= 0.8,
        "h14_part2_shoulder_lower_by_ge_0p1": (summer - shoulder) >= 0.1,
        "netted_determinant_mw_at_400mw": shifted_mw,
        "transmission_cost_shift_usd_per_yr_at_2026_rate": shifted_mw * 1000 * RATE_USD_PER_KW_YR,
    }
    pd.Series(out).to_csv(RESULTS / "h14_decision.csv", header=["value"])
    annual.to_csv(RESULTS / "coverage_by_year.csv")
    print(pd.Series(out).to_string())
    print(annual.round(3).to_string())


if __name__ == "__main__":
    main()
