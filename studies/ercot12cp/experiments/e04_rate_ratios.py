"""E04: overview arithmetic and revenue-neutral rate ratios.

(a) A constant 100 MW load has the same determinant under 4CP and 12CP (H1a), so under a
fixed rate its charge is unchanged; the per-interval values R/N per kW-year and R/(N k Delta)
per MWh are computed at the 2024 rate used in the overview and at the 2026 rate.
(b) rho_R(y) = ERCOT 4CP(y) / ERCOT 12CP(period ending 30 September y), no response and no
LLMBD, with 95 % intervals from the proxy-error model; sensitivity to a response add-back
applied to the 4CP intervals and to the four summer 12CP windows.
(c) The same with an LLMBD adjustment A added to the 12CP denominator.

Outputs: results/e04/table1.csv and results/e04/summary.json.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpalloc.timeclock import STEP
from cpalloc.units import peak_interval_value_usd_per_mwh
from cpflex.data.official import official_calculations
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.events.uncertainty import ProxyErrorModel
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
RATE_2024 = 66.756998  # USD/kW-yr, PUCT Docket 56050 (the overview's $66.76)
RATE_2026 = 75.52727  # USD/kW-yr, PUCT Docket 59080
N_DRAWS = 2000
BASE_SEED = 58004
REPLAY_YEARS = list(range(2019, 2027))
ALL_YEARS = list(range(2016, 2027))
ADD_BACK_MW = (0.0, 1501.0, 4652.0)  # 2025 published 4CP reduction; plus crypto reduction
LLMBD_GW = (0.0, 1.0, 5.0, 10.0)


def overview_arithmetic(demand: pd.Series, rule4, rule12) -> dict:
    p4 = cpalloc.select_peaks(demand, rule4, 2025)
    p12 = cpalloc.select_peaks(demand, rule12, 2026)
    flat = pd.Series(100.0, index=demand.index)
    d4 = cpalloc.coincident_demand(flat, p4)
    d12 = cpalloc.coincident_demand(flat, p12)
    out = {
        "constant_load_mw": 100.0,
        "d4_mw": d4,
        "d12_mw": d12,
        "h1a_relative_difference": abs(d4 - d12) / 100.0,
    }
    for label, rate in (("rate_2024", RATE_2024), ("rate_2026", RATE_2026)):
        out[label] = {
            "usd_per_kw_yr": rate,
            "annual_charge_usd_4cp": rate * d4 * 1000.0,
            "annual_charge_usd_12cp": rate * d12 * 1000.0,
            "per_peak_usd_per_kw_4cp": rate / 4,
            "per_peak_usd_per_kw_12cp": rate / 12,
            "interval_value_usd_per_mwh_4cp": peak_interval_value_usd_per_mwh(rate, 4, 1),
            "interval_value_usd_per_mwh_12cp": peak_interval_value_usd_per_mwh(rate, 12, 2),
        }
    return out


def month_draws(
    series: pd.Series, cands: pd.DataFrame, k: int, model: ProxyErrorModel, rng: np.random.Generator
) -> np.ndarray:
    """Monte Carlo draws of a month's maximum window value."""
    grid = pd.date_range(
        cands["start_utc"].min(), cands["start_utc"].max() + (k - 1) * STEP, freq=STEP
    )
    lhat = series.reindex(grid).to_numpy(dtype=float)
    pos = np.asarray((pd.DatetimeIndex(cands["start_utc"]) - grid[0]) // STEP, dtype=int)
    draws = lhat[None, :] + model.simulate(lhat, N_DRAWS, rng)
    win = sum(draws[:, pos + j] for j in range(k)) / k
    return win.max(axis=1)


def rate_ratio_year(series, year, rule4, rule12, model, model_pre, used) -> dict:
    c4 = cpalloc.candidate_windows(series, rule4, year, allow_missing=True)
    c12 = cpalloc.candidate_windows(series, rule12, year, allow_missing=True)
    p4 = cpalloc.select_peaks(series, rule4, year, allow_missing=True)
    p12 = cpalloc.select_peaks(series, rule12, year, allow_missing=True)
    four = np.mean([w.value for w in p4.windows])
    twelve = np.mean([w.value for w in p12.windows])
    d4 = np.zeros(N_DRAWS)
    d12 = np.zeros(N_DRAWS)
    for m in rule12.peak_selection.months:
        cal_year = year - 1 if m >= 10 else year
        mdl = model if used.loc[pd.Period(f"{cal_year}-{m:02d}", "M")] == "demand_mw" else model_pre
        rng = np.random.default_rng(np.random.SeedSequence([BASE_SEED, year, m]))
        d12 += month_draws(series, c12[c12["month"] == m], 2, mdl, rng) / 12
        if m in rule4.peak_selection.months:
            rng4 = np.random.default_rng(np.random.SeedSequence([BASE_SEED, 4, year, m]))
            d4 += month_draws(series, c4[c4["month"] == m], 1, mdl, rng4) / 4
    rec = {"year": year, "proxy_4cp_mw": four, "proxy_12cp_mw": twelve, "rho_R": four / twelve}
    ratio = d4 / d12
    rec["rho_R_lo95"], rec["rho_R_hi95"] = (float(x) for x in np.quantile(ratio, [0.025, 0.975]))
    for a in ADD_BACK_MW[1:]:
        rec[f"rho_R_addback_{int(a)}"] = (four + a) / (twelve + a * 4 / 12)
        r = (d4 + a) / (d12 + a * 4 / 12)
        rec[f"rho_R_addback_{int(a)}_lo95"] = float(np.quantile(r, 0.025))
    for g in LLMBD_GW[1:]:
        rec[f"rho_R_llmbd_{int(g)}gw"] = four / (twelve + g * 1000.0)
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    fm_path = root / "data/interim/ercot/fuel_mix_15min.parquet"
    eia_path = root / "data/interim/eia/eia930_ercot_hourly.parquet"
    e02_path = root / "results/e02/summary.json"
    e01_path = root / "results/validation/e01_match_table.csv"
    system = system_demand(pd.read_parquet(fm_path), pd.read_parquet(eia_path))
    demand, months = composite_demand(system)
    model = ProxyErrorModel(**json.loads(e02_path.read_text())["results"]["proxy_error_model"])
    # Months without interchange use the error scale observed for that series in E01.
    e01 = pd.read_csv(e01_path)
    pre = e01[e01["proxy_series"] == "demand_no_interchange_mw"]["pct_error_at_official"]
    model_pre = replace(model, rel_sd=float(pre.std(ddof=1)) / 100.0)
    rule4 = cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml")
    rule12 = cpalloc.load_cp(root / "specs/rules/ercot_12cp_2026.yaml")

    arithmetic = overview_arithmetic(demand, rule4, rule12)
    calcs, _ = official_calculations(root)
    rows = []
    for y in ALL_YEARS:
        rec = rate_ratio_year(demand, y, rule4, rule12, model, model_pre, months["series"])
        rec["official_4cp_mw"] = calcs[y].ercot_average_mw if y in calcs else np.nan
        period_months = pd.period_range(f"{y - 1}-10", f"{y}-09", freq="M")
        used = months.reindex(period_months)
        rec["months_without_interchange"] = int((used["series"] != "demand_mw").sum())
        rec["max_share_missing"] = float(used["share_missing"].max())
        rows.append(rec)
    table = pd.DataFrame(rows)
    replay = table[table["year"].isin(REPLAY_YEARS)]
    n_support = int((replay["rho_R_lo95"] > 1.05).sum())
    n_contra = int((replay["rho_R_hi95"] < 1.00).sum())
    verdict = "supported" if n_support >= 6 else "contradicted" if n_contra >= 5 else "inconclusive"
    summary = {
        "overview_arithmetic": arithmetic,
        "h1a_holds": arithmetic["h1a_relative_difference"] <= 1e-12,
        "h1b": {
            "replay_years": REPLAY_YEARS,
            "years_lo95_above_1.05": n_support,
            "years_hi95_below_1.00": n_contra,
            "verdict": verdict,
            "median_rho_R": float(replay["rho_R"].median()),
            "range_rho_R": [float(replay["rho_R"].min()), float(replay["rho_R"].max())],
        },
        "proxy_vs_official_4cp_pct": float(
            ((table["proxy_4cp_mw"] - table["official_4cp_mw"]) / table["official_4cp_mw"] * 100)
            .dropna()
            .abs()
            .max()
        ),
        "add_back_mw": list(ADD_BACK_MW),
        "llmbd_gw": list(LLMBD_GW),
        "error_scale": {
            "interchange_months_rel_sd": model.rel_sd,
            "other_months_rel_sd": model_pre.rel_sd,
        },
        "notes": [
            "Add-back values are the published 2025 peak-day estimates (4CP reduction; 4CP plus "
            "crypto-mining reduction) applied to every year as a sensitivity, not year-specific "
            "estimates.",
        ],
    }
    out = root / "results/e04"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "table1.csv"
    table.to_csv(path, index=False, float_format="%.6f")
    write_sidecar(
        root,
        out,
        experiment="E04",
        config={
            "rate_2024": RATE_2024,
            "rate_2026": RATE_2026,
            "n_draws": N_DRAWS,
            "base_seed": BASE_SEED,
        },
        inputs=[fm_path, eia_path, e02_path],
        outputs=[path],
        results=summary,
    )
    cols = [
        "year",
        "official_4cp_mw",
        "proxy_4cp_mw",
        "proxy_12cp_mw",
        "rho_R",
        "rho_R_lo95",
        "rho_R_hi95",
        "rho_R_addback_1501",
        "rho_R_llmbd_5gw",
        "months_without_interchange",
    ]
    print(table[cols].round(4).to_string(index=False))
    print(
        json.dumps(
            {k: summary[k] for k in ("h1a_holds", "h1b", "proxy_vs_official_4cp_pct")}, indent=1
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
