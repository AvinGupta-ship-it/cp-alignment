"""E03: stress coincidence of billing peaks.

For each 12CP window of the E02 catalog and each 4CP interval (official where published,
proxy otherwise), reports whether each stress indicator is active in the window, the window's
position in the month's distribution of each continuous quantity, and the hours between the
gross-load peak and the month's net-load peak.

Outputs: results/e03/stress_coincidence.csv (Table S3) and results/e03/summary.json.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

import cpalloc
from cpalloc.timeclock import STEP
from cpflex.data.official import official_calculations, official_intervals
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.events.stress import indicator_table, load_weighted_temperature, window_percentile
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
FLAGS = ("s_gross", "s_net", "s_adder", "s_price", "s_temp")
QUANTITIES = {
    "demand_mw": "s_gross",
    "net_load_mw": "s_net",
    "price": "s_price",
    "adder_max": "s_adder",
    "temp_abs_anomaly": "s_temp",
}
SEASON = {
    12: "winter",
    1: "winter",
    2: "winter",
    3: "spring",
    4: "spring",
    5: "spring",
    6: "summer",
    7: "summer",
    8: "summer",
    9: "summer",
    10: "fall",
    11: "fall",
}


def window_record(ind: pd.DataFrame, start: pd.Timestamp, k: int) -> dict:
    intervals = pd.date_range(start, periods=k, freq=STEP)
    local = start.tz_convert(TZ)
    in_month = ind.index.tz_convert(TZ)
    month_mask = (in_month.year == local.year) & (in_month.month == local.month)
    month = ind[month_mask]
    win = ind.reindex(intervals)
    rec: dict = {}
    for flag in FLAGS:
        rec[flag] = bool(win[flag].any())
    for q in QUANTITIES:
        value = float(win[q].mean()) if win[q].notna().all() else float("nan")
        rec[f"{q}_top_pct"] = window_percentile(month[q], value)
    rec["price_available"] = bool(win["has_price"].all())
    rec["adder_available"] = bool(win["has_adder"].all())
    rec["temp_available"] = bool(win["has_temp"].all())
    net_peak = month["net_load_mw"].idxmax() if month["net_load_mw"].notna().any() else pd.NaT
    rec["hours_gross_to_net_peak"] = (
        (net_peak - start) / pd.Timedelta(hours=1) if pd.notna(net_peak) else float("nan")
    )
    rec["net_peak_same_day"] = (
        bool(net_peak.tz_convert(TZ).date() == local.date()) if pd.notna(net_peak) else None
    )
    return rec


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    inputs = {
        "fuel_mix": root / "data/interim/ercot/fuel_mix_15min.parquet",
        "eia930": root / "data/interim/eia/eia930_ercot_hourly.parquet",
        "native": root / "data/interim/ercot/native_load_hourly.parquet",
        "prices": root / "data/interim/ercot/rt_hub_prices_15min.parquet",
        "adders": root / "data/interim/ercot/rt_price_adders_15min.parquet",
        "weather": root / "data/interim/noaa/zone_temperature_hourly.parquet",
        "catalog": root / "data/processed/event_catalog_12cp.parquet",
    }
    t = {k: pd.read_parquet(v) for k, v in inputs.items()}
    system = system_demand(t["fuel_mix"], t["eia930"])
    demand, _ = composite_demand(system)
    temp_lw = load_weighted_temperature(t["weather"], t["native"])
    ind = indicator_table(demand, t["fuel_mix"], t["prices"], t["adders"], temp_lw)

    cat = t["catalog"]
    cat = cat[
        (cat["series"] == "demand_mw")
        & cat["eligible"]
        & cat["period_end_year"].between(2016, 2026)
    ]
    rows = []
    for _, r in cat.iterrows():
        rows.append(
            {
                "rule": "12CP",
                "calendar_year": int(r["calendar_year"]),
                "month": int(r["month"]),
                "season": SEASON[int(r["month"])],
                "start_utc": r["start_utc"],
                "p_identified": r["p_identified"],
                **window_record(ind, r["start_utc"], 2),
            }
        )

    calcs, _ = official_calculations(root)
    official = official_intervals(calcs).set_index(["year", "month"])["utc_start"].to_dict()
    rule4 = cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml")
    for year in range(2016, 2027):
        try:
            ps = cpalloc.select_peaks(demand, rule4, year, allow_missing=True)
        except cpalloc.DataCompletenessError:
            continue
        for w in ps.windows:
            start = official.get((year, w.month), w.start_utc)
            rows.append(
                {
                    "rule": "4CP",
                    "calendar_year": year,
                    "month": w.month,
                    "season": "summer",
                    "start_utc": start,
                    "interval_source": "official" if (year, w.month) in official else "proxy",
                    **window_record(ind, start, 1),
                }
            )
    table = pd.DataFrame(rows)

    def block(df: pd.DataFrame) -> dict:
        out: dict = {"n": int(len(df))}
        for flag in FLAGS:
            avail = {
                "s_price": "price_available",
                "s_adder": "adder_available",
                "s_temp": "temp_available",
            }.get(flag)
            d = df[df[avail]] if avail else df
            out[f"share_{flag}"] = float(d[flag].mean()) if len(d) else None
        for q in QUANTITIES:
            out[f"median_{q}_top_pct"] = float(df[f"{q}_top_pct"].median())
        out["median_hours_gross_to_net_peak"] = float(df["hours_gross_to_net_peak"].median())
        out["share_net_peak_same_day"] = float(df["net_peak_same_day"].dropna().astype(bool).mean())
        return out

    twelve = table[table["rule"] == "12CP"]
    four = table[table["rule"] == "4CP"]
    summary = {
        "sample": "12CP periods ending 2016-2026 (eligible, interchange-adjusted); 4CP 2016-2026",
        "4CP_summer": block(four),
        "12CP_summer": block(twelve[twelve["season"] == "summer"]),
        **{f"12CP_{s}": block(twelve[twelve["season"] == s]) for s in ("fall", "winter", "spring")},
        "indicator_base_rates": {
            f: float(ind.loc[ind.index.tz_convert(TZ).year >= 2016, f].mean()) for f in FLAGS
        },
        "notes": [
            "Emergency-notice indicator (DS-09) not built.",
            "From the real-time co-optimization launch in December 2025 the ORDC reserve adder "
            "is no longer published; s_adder then reflects the reliability deployment adder only.",
            "Temperature is weighted by annual native-load shares of the eight weather zones "
            "(preregistered: population weights, which require county population data not in "
            "the acquired set).",
        ],
    }
    out = root / "results/e03"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "stress_coincidence.csv"
    table.to_csv(path, index=False, float_format="%.6f")
    write_sidecar(
        root,
        out,
        experiment="E03",
        config={"top_share": 0.01, "price_threshold": 1000.0, "temp_tails": [0.02, 0.98]},
        inputs=list(inputs.values()),
        outputs=[path],
        results=summary,
    )
    for key in ("4CP_summer", "12CP_summer", "12CP_fall", "12CP_winter", "12CP_spring"):
        print(
            key, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in summary[key].items()}
        )
    print("base rates", {k: round(v, 4) for k, v in summary["indicator_base_rates"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
