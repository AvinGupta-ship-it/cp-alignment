"""E01: official 4CP reproduction and proxy characterization.

Builds the 15-minute system demand series (cpflex.events.proxy), selects each June-September
monthly maximum with cpalloc under the 4CP rule, and compares the selected interval and MW
with ERCOT's official 4CP calculations. The proxy has no fitted parameters, so the
preregistered odd/even calibration split reduces to reporting both halves out of sample.
Hourly means are cross-checked against the settlement-based native-load archive.

Writes results/validation/e01_match_table.csv, e01_native_load_check.csv and e01_summary.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpflex.data.official import official_calculations, official_intervals
from cpflex.events.proxy import PROXY_VERSION, system_demand

TZ = "America/Chicago"
MISSING_LIMIT = 0.005


def monthly_series(system: pd.DataFrame, year: int) -> tuple[pd.Series, dict[int, str]]:
    """Composite series for a year: interchange-adjusted demand in months where it is
    complete to within the missing-data limit, otherwise demand without interchange."""
    local = system.index.tz_convert(TZ)
    series = system["demand_mw"].copy()
    used: dict[int, str] = {}
    for month in (6, 7, 8, 9):
        sel = (local.year == year) & (local.month == month)
        if not sel.any():
            continue
        share = float(system.loc[sel, "demand_mw"].isna().mean())
        if share <= MISSING_LIMIT:
            used[month] = "demand_mw"
        else:
            series[sel] = system.loc[sel, "demand_no_interchange_mw"]
            used[month] = "demand_no_interchange_mw"
    return series, used


def match_table(system: pd.DataFrame, official: pd.DataFrame, rule) -> pd.DataFrame:
    rows = []
    for year, grp in official.groupby("year"):
        series, used = monthly_series(system, int(year))
        try:
            peaks = cpalloc.select_peaks(series, rule, int(year), allow_missing=True)
        except cpalloc.DataCompletenessError:
            continue
        local = series.index.tz_convert(TZ)
        by_month = {w.month: w for w in peaks.windows}
        for _, r in grp.iterrows():
            month = int(r["month"])
            w = by_month.get(month)
            if w is None:
                continue
            sel = (local.year == year) & (local.month == month)
            share_missing = float(series[sel].isna().mean())
            offset = int((w.start_utc - r["utc_start"]) / pd.Timedelta(minutes=15))
            at_official = float(series.get(r["utc_start"], np.nan))
            selected_end = (w.start_utc + pd.Timedelta(minutes=15)).tz_convert(TZ)
            rows.append(
                {
                    "year": int(year),
                    "month": month,
                    "official_label": r["label"],
                    "official_mw": r["official_mw"],
                    "proxy_series": used[month],
                    "proxy_selected_local_end": f"{selected_end:%Y-%m-%d %H:%M}",
                    "offset_intervals": offset,
                    "exact": offset == 0,
                    "within_1": abs(offset) <= 1,
                    "same_local_day": (
                        w.start_utc.tz_convert(TZ).date() == r["utc_start"].tz_convert(TZ).date()
                    ),
                    "proxy_mw_at_official": at_official,
                    "mw_error_at_official": at_official - r["official_mw"],
                    "pct_error_at_official": (at_official - r["official_mw"])
                    / r["official_mw"]
                    * 100,
                    "proxy_max_mw": w.value,
                    "gap_max_minus_official_interval_pct": (w.value - at_official) / w.value * 100,
                    "n_tied": len(w.tie_starts_utc),
                    "share_missing_month": share_missing,
                    "eligible": share_missing <= MISSING_LIMIT,
                }
            )
    return pd.DataFrame(rows)


def native_load_check(system: pd.DataFrame, native: pd.DataFrame) -> pd.DataFrame:
    hourly = system["demand_mw"].groupby(system.index.floor("h")).agg(["mean", "count"])
    hourly = hourly[hourly["count"] == 4]["mean"]
    joined = pd.concat(
        [hourly.rename("proxy_mw"), native["ERCOT"].rename("native_mw")], axis=1, join="inner"
    ).dropna()
    local = joined.index.tz_convert(TZ)
    joined["year"] = local.year
    joined["half"] = np.where(local.month % 2 == 1, "odd_months", "even_months")
    diff = joined["proxy_mw"] - joined["native_mw"]
    joined["diff"] = diff
    out = joined.groupby(["year", "half"]).agg(
        n_hours=("diff", "size"),
        mean_diff_mw=("diff", "mean"),
        rmse_mw=("diff", lambda d: float(np.sqrt(np.mean(d**2)))),
        mean_native_mw=("native_mw", "mean"),
    )
    out["mean_diff_pct"] = out["mean_diff_mw"] / out["mean_native_mw"] * 100
    return out.reset_index()


def summarize(table: pd.DataFrame, native: pd.DataFrame) -> dict:
    def block(t: pd.DataFrame) -> dict:
        if t.empty:
            return {"n": 0}
        return {
            "n": int(len(t)),
            "exact_rate": float(t["exact"].mean()),
            "within_1_rate": float(t["within_1"].mean()),
            "same_day_rate": float(t["same_local_day"].mean()),
            "median_abs_pct_error_at_official": float(t["pct_error_at_official"].abs().median()),
            "mean_pct_error_at_official": float(t["pct_error_at_official"].mean()),
            "sd_mw_error_at_official": float(t["mw_error_at_official"].std(ddof=1)),
            "years": sorted({int(y) for y in t["year"]}),
        }

    confirm = table[(table["proxy_series"] == "demand_mw") & table["eligible"]]
    early = table[table["proxy_series"] == "demand_no_interchange_mw"]
    crit = {
        "within_1_at_least_0.90": bool(confirm["within_1"].mean() >= 0.90)
        if len(confirm)
        else None,
        "exact_at_least_0.75": bool(confirm["exact"].mean() >= 0.75) if len(confirm) else None,
        "median_abs_pct_error_at_most_0.5": bool(
            confirm["pct_error_at_official"].abs().median() <= 0.5
        )
        if len(confirm)
        else None,
    }
    # Proxy error scale: SD of the percentage error at official intervals (confirmatory).
    sd_pct = float(confirm["pct_error_at_official"].std(ddof=1)) if len(confirm) > 1 else np.nan
    misses = confirm[~confirm["exact"]][
        [
            "year",
            "month",
            "official_label",
            "proxy_selected_local_end",
            "offset_intervals",
            "gap_max_minus_official_interval_pct",
        ]
    ].copy()
    gap = misses["gap_max_minus_official_interval_pct"]
    misses["candidate_explanation"] = np.where(
        gap <= 2 * sd_pct,
        "within twice the proxy error SD at official intervals",
        "unexplained by proxy error",
    )
    nl = native[native["year"] >= 2016]
    return {
        "experiment": "E01",
        "proxy_version": PROXY_VERSION,
        "confirmatory_sample": block(confirm),
        "pre_interchange_sample": block(early),
        "acceptance": crit,
        "proxy_error_sd_pct_at_official": sd_pct,
        "misses_confirmatory": misses.to_dict(orient="records"),
        "native_load_cross_check_2016_on": {
            "mean_diff_pct_by_half": nl.groupby("half")["mean_diff_pct"].mean().to_dict(),
            "rmse_mw_median_by_half": nl.groupby("half")["rmse_mw"].median().to_dict(),
        },
        "not_yet_available": [
            "DS-10 monthly operations reports (monthly-maximum timing)",
            "official 4CP calculations for 2021 and 2022",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    fm = pd.read_parquet(root / "data/interim/ercot/fuel_mix_15min.parquet")
    eia = pd.read_parquet(root / "data/interim/eia/eia930_ercot_hourly.parquet")
    native = pd.read_parquet(root / "data/interim/ercot/native_load_hourly.parquet")
    system = system_demand(fm, eia)
    rule = cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml")
    calcs, _ = official_calculations(root)
    official = official_intervals(calcs)
    table = match_table(system, official, rule)
    nl = native_load_check(system, native)
    out = root / "results/validation"
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "e01_match_table.csv", index=False, float_format="%.6f")
    nl.to_csv(out / "e01_native_load_check.csv", index=False, float_format="%.6f")
    summary = summarize(table, nl)
    (out / "e01_summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    print(
        json.dumps(
            {
                k: summary[k]
                for k in ("confirmatory_sample", "pre_interchange_sample", "acceptance")
            },
            indent=1,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
