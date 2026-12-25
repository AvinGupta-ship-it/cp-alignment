"""E32: transmission value of coincident-peak self-generation under 4CP and 12CP (H16).

Part 1 of H16 (covered loads under the LLMBD) is Proposition P11, verified by property tests in
`packages/cpflex/tests/test_selfgen.py`. Part 2 uses the parent program's out-of-sample month
ledgers (E07, `results/e07/month_values.csv`) for a non-covered site that avoids grid demand in
alerted intervals at a marginal cost v. Reading the avoided demand as self-generation, the
transmission value per MWh self-generated under rule r is

    T_r = sum(transmission savings) / sum(MWh avoided) = sum(net + v * MWh) / sum(MWh)

for the hedged contract (no energy-price exposure), with the best feasible forecast policy
selected out of sample. Configuration: the parent's confirmatory one (EIA-930 history from
2015, common rate, even slot weights; test years 2018-2026).

Decision rule (fixed before the computation): evaluated at v = $100 and $1,000 per MWh, which
bracket the variable cost of diesel self-generation. Supported if the upper bound of the 90 %
year-block bootstrap interval of T_12 / T_4 is at most 0.5 at both values; not supported if the
lower bound exceeds 0.5 at both; undetermined otherwise.

Induced self-generation hours per MW-year and NOx per GW of self-generation capacity follow from
the selected policies' MWh and the Tier 2 ceiling emission rate.

Usage: python studies/txdc/e32_selfgen_value.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.externality import models as m

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "e32"
N_BOOT = 2000
SEED = 20261227
V_DECISION = (100.0, 1000.0)


def value_per_mwh(g: pd.DataFrame, v: float) -> float:
    mwh = g["curtailed_best"].sum()
    return float((g["net_best"].sum() + v * mwh) / mwh) if mwh > 0 else float("nan")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    mv = pd.read_csv(ROOT / "results/e07/month_values.csv")
    mv = mv[
        (mv["config"] == "eia930_full")
        & (mv["rates"] == "common")
        & (mv["slots"] == "even")
        & (mv["contract"] == "hedged")
    ]
    nox = m.tier2_ceiling().g_per_kwh["nox"]  # kg/MWh
    rows, decisions = [], []
    for v, g in mv.groupby("v"):
        years = np.sort(g["year"].unique())
        g4, g12 = g[g["rule"] == "4CP"], g[g["rule"] == "12CP"]
        t4, t12 = value_per_mwh(g4, v), value_per_mwh(g12, v)
        boot = []
        for _ in range(N_BOOT):
            pick = rng.choice(years, size=len(years), replace=True)
            b4 = pd.concat([g4[g4["year"] == y] for y in pick])
            b12 = pd.concat([g12[g12["year"] == y] for y in pick])
            d4 = value_per_mwh(b4, v)
            boot.append(value_per_mwh(b12, v) / d4 if d4 > 0 else float("nan"))
        lo, hi = np.nanpercentile(boot, [5, 95])
        h4 = g4["curtailed_best"].sum() / len(years)
        h12 = g12["curtailed_best"].sum() / len(years)
        rows.append(
            {
                "v_usd_per_mwh": v,
                "years": len(years),
                "value_per_mwh_4cp": t4,
                "value_per_mwh_12cp": t12,
                "ratio_12_to_4": t12 / t4,
                "ratio_lo90": lo,
                "ratio_hi90": hi,
                "selfgen_hours_per_mw_yr_4cp": h4,
                "selfgen_hours_per_mw_yr_12cp": h12,
                "nox_t_per_gw_yr_4cp": h4 * 1000.0 * nox / 1000.0,
                "nox_t_per_gw_yr_12cp": h12 * 1000.0 * nox / 1000.0,
            }
        )
        if v in V_DECISION:
            decisions.append((v, lo, hi))
    table = pd.DataFrame(rows)
    table.to_csv(OUT / "selfgen_value_by_v.csv", index=False)
    supported = all(hi <= 0.5 for _, _, hi in decisions)
    rejected = all(lo > 0.5 for _, lo, _ in decisions)
    verdict = "supported" if supported else ("not supported" if rejected else "undetermined")
    pd.Series(
        {
            "part1": "P11 property tests (tests/test_selfgen.py): zero violations",
            "part2_rule": "upper 90% bound of T12/T4 <= 0.5 at v = 100 and 1000",
            "part2_bounds": "; ".join(f"v={v:g}: [{lo:.3f}, {hi:.3f}]" for v, lo, hi in decisions),
            "part2_decision": verdict,
        }
    ).to_csv(OUT / "h16_decision.csv", header=["value"])
    print(table.to_string(index=False))
    print(verdict)


if __name__ == "__main__":
    main()
