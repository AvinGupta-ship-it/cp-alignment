"""E02: counterfactual 12CP event catalog.

For every month with fuel-mix data, selects the 12CP window (rolling 30-minute mean, highest
per local month) from the 15-minute system demand series and records timing, magnitude,
identification probability under the proxy-error model, separation statistics, sensitivity
to the straddle interpretation (I-01), ties (I-02) and, for June-September, whether the
window contains the official and the proxy 4CP interval.

Outputs: data/processed/event_catalog_12cp.parquet, results/e02/event_catalog_12cp.csv
(Table S2) and results/e02/summary.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpalloc.rules import Sourced
from cpalloc.timeclock import STEP
from cpflex.data.official import official_calculations, official_intervals
from cpflex.events.catalog import month_statistics
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.events.uncertainty import fit_error_model, identification
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
BASE_SEED = 58000
N_DRAWS = 2000
IDENTIFIED = 0.9
MISSING_LIMIT = 0.005
FIRST_PERIOD, LAST_PERIOD = 2008, 2027
SUMMER = (6, 7, 8, 9)


def straddle_variant(rule: cpalloc.CoincidentPeakRule) -> cpalloc.CoincidentPeakRule:
    ps = rule.peak_selection.model_copy(
        update={"straddle_rule": Sourced(value="exclude", interpretation="I-01")}
    )
    return rule.model_copy(update={"peak_selection": ps, "rule_id": rule.rule_id + "_i01x"})


def hourly_residual(system: pd.DataFrame, native: pd.DataFrame) -> pd.Series:
    hourly = system["demand_mw"].groupby(system.index.floor("h")).agg(["mean", "count"])
    hourly = hourly[hourly["count"] == 4]["mean"]
    joined = pd.concat([hourly, native["ERCOT"]], axis=1, join="inner").dropna()
    joined = joined[joined.index.tz_convert(TZ).year >= 2016]
    return joined.iloc[:, 0] - joined.iloc[:, 1]


def proxy_4cp_starts(series: pd.Series, rule4: cpalloc.CoincidentPeakRule) -> dict:
    out = {}
    years = sorted(set(series.index.tz_convert(TZ).year))
    for y in years:
        try:
            ps = cpalloc.select_peaks(
                series, rule4, y, allow_missing=True, require_all_months=False
            )
        except cpalloc.DataCompletenessError:
            continue
        for w in ps.windows:
            out[(y, w.month)] = w.start_utc
    return out


def build_catalog(root: Path) -> tuple[pd.DataFrame, dict]:
    fm = pd.read_parquet(root / "data/interim/ercot/fuel_mix_15min.parquet")
    eia = pd.read_parquet(root / "data/interim/eia/eia930_ercot_hourly.parquet")
    native = pd.read_parquet(root / "data/interim/ercot/native_load_hourly.parquet")
    system = system_demand(fm, eia)
    series, months = composite_demand(system, missing_limit=MISSING_LIMIT)

    e01 = pd.read_csv(root / "results/validation/e01_match_table.csv")
    confirm = e01[(e01["proxy_series"] == "demand_mw") & e01["eligible"]]
    model = fit_error_model(
        confirm["pct_error_at_official"].to_numpy(), hourly_residual(system, native)
    )

    rule12 = cpalloc.load_cp(root / "specs/rules/ercot_12cp_2026.yaml")
    rule12x = straddle_variant(rule12)
    rule4 = cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml")
    k = rule12.interval.intervals_per_window
    calcs, _ = official_calculations(root)
    official = official_intervals(calcs).set_index(["year", "month"])["utc_start"].to_dict()
    proxy4 = proxy_4cp_starts(series, rule4)
    cands4 = {}
    for y in sorted(set(series.index.tz_convert(TZ).year)):
        c4 = cpalloc.candidate_windows(series, rule4, y, allow_missing=True)
        if not c4.empty:
            cands4[y] = c4

    rows = []
    for period in range(FIRST_PERIOD, LAST_PERIOD + 1):
        cands = cpalloc.candidate_windows(series, rule12, period, allow_missing=True)
        cands_x = cpalloc.candidate_windows(series, rule12x, period, allow_missing=True)
        for month in rule12.peak_selection.months:
            cm = cands[cands["month"] == month]
            if cm.empty:
                continue
            st = month_statistics(cm[["start_utc", "value"]], k=k, tz=TZ)
            start = st["start_utc"]
            local_start = start.tz_convert(TZ)
            cal_year = local_start.year
            mrow = months.loc[pd.Period(f"{cal_year}-{month:02d}", "M")]

            grid = pd.date_range(
                cm["start_utc"].min(), cm["start_utc"].max() + (k - 1) * STEP, freq=STEP
            )
            lhat = series.reindex(grid).to_numpy(dtype=float)
            pos = np.asarray((pd.DatetimeIndex(cm["start_utc"]) - grid[0]) // STEP, dtype=int)
            sel = int(np.flatnonzero((cm["start_utc"] == start).to_numpy())[0])
            days = pd.DatetimeIndex(cm["start_utc"]).tz_convert(TZ).normalize()
            rng = np.random.default_rng(np.random.SeedSequence([BASE_SEED, period, month]))
            ident = identification(
                lhat,
                pos,
                k,
                sel,
                model,
                n_draws=N_DRAWS,
                rng=rng,
                same_day=np.asarray(days == local_start.normalize()),
            )

            p4 = np.nan
            if month in SUMMER:
                c4 = cands4.get(cal_year)
                if c4 is not None:
                    c4m = c4[c4["month"] == month].reset_index(drop=True)
                    if not c4m.empty:
                        g4 = pd.date_range(
                            c4m["start_utc"].min(), c4m["start_utc"].max(), freq=STEP
                        )
                        l4 = series.reindex(g4).to_numpy(dtype=float)
                        pos4 = np.asarray(
                            (pd.DatetimeIndex(c4m["start_utc"]) - g4[0]) // STEP, dtype=int
                        )
                        sel4 = int(c4m["value"].to_numpy().argmax())
                        rng4 = np.random.default_rng(
                            np.random.SeedSequence([BASE_SEED, 4, cal_year, month])
                        )
                        p4 = identification(l4, pos4, 1, sel4, model, n_draws=N_DRAWS, rng=rng4)[
                            "p_selected"
                        ]
            cx = cands_x[cands_x["month"] == month]
            start_x = cx.loc[cx["value"].idxmax(), "start_utc"] if not cx.empty else pd.NaT
            interval_starts = {start, start + STEP}
            t_off = official.get((cal_year, month))
            t_px = proxy4.get((cal_year, month))
            rows.append(
                {
                    "period_end_year": period,
                    "calendar_year": cal_year,
                    "month": month,
                    "start_utc": start,
                    "local_start": f"{local_start:%Y-%m-%d %H:%M}",
                    "local_hour": local_start.hour + local_start.minute / 60,
                    "weekday": local_start.day_name(),
                    "weekend": local_start.day_of_week >= 5,
                    "series": mrow["series"],
                    "share_missing": float(mrow["share_missing"]),
                    "eligible": float(mrow["share_missing"]) <= MISSING_LIMIT,
                    **{key: v for key, v in st.items() if key != "start_utc"},
                    "p_identified": ident["p_selected"],
                    "p_identified_mc_se": ident["mc_se"],
                    "p_within_1": ident["p_within_1"],
                    "p_same_day": ident["p_same_day"],
                    "identified": ident["p_selected"] >= IDENTIFIED,
                    "i01_exclude_changes_window": bool(pd.notna(start_x) and start_x != start),
                    "official_4cp_in_window": (t_off in interval_starts)
                    if t_off is not None
                    else None,
                    "proxy_4cp_in_window": (t_px in interval_starts) if t_px is not None else None,
                    "p_4cp_identified": p4,
                }
            )
    return pd.DataFrame(rows), model.to_dict()


def summarize(cat: pd.DataFrame, e01_misses_path: Path) -> dict:
    conf = cat[
        (cat["series"] == "demand_mw")
        & cat["eligible"]
        & cat["period_end_year"].between(2016, 2026)
    ]
    summer = conf[conf["month"].isin(SUMMER)]
    winter = conf[conf["month"].isin((12, 1, 2))]

    def hours(df: pd.DataFrame) -> dict:
        return {
            str(int(h)): int(n)
            for h, n in df["local_hour"].astype(int).value_counts().sort_index().items()
        }

    above_summer = []
    for period, grp in conf.groupby("period_end_year"):
        s = grp[grp["month"].isin(SUMMER)]
        if len(s) == 4 and len(grp) == 12:
            floor = s["value_mw"].min()
            above_summer.append(
                {
                    "period_end_year": int(period),
                    "non_summer_windows_above_lowest_summer_peak": int(
                        (grp[~grp["month"].isin(SUMMER)]["value_mw"] > floor).sum()
                    ),
                }
            )
    summer_all = cat[cat["month"].isin(SUMMER)].set_index(["calendar_year", "month"])
    e01_misses = []
    if e01_misses_path.exists():
        for m in json.loads(e01_misses_path.read_text())["misses_confirmatory"]:
            key = (int(m["year"]), int(m["month"]))
            p4 = summer_all["p_4cp_identified"].get(key, np.nan)
            e01_misses.append({**m, "p_4cp_identified_proxy": float(p4)})
    first = cat[cat["period_end_year"] == 2027][
        ["month", "local_start", "value_mw", "p_identified", "g2_pct", "series"]
    ]
    return {
        "confirmatory_sample": (
            "12CP periods ending 2016-2026, interchange-adjusted, eligible months"
        ),
        "n_months": int(len(conf)),
        "share_identified_p_ge_0.9": float(conf["identified"].mean()),
        "median_p_identified": float(conf["p_identified"].median()),
        "share_identified_summer": float(summer["identified"].mean()),
        "share_identified_non_summer": float(
            conf[~conf["month"].isin(SUMMER)]["identified"].mean()
        ),
        "share_same_day_p_ge_0.9": float((conf["p_same_day"] >= 0.9).mean()),
        "median_g2_pct": {
            "summer": float(summer["g2_pct"].median()),
            "non_summer": float(conf[~conf["month"].isin(SUMMER)]["g2_pct"].median()),
        },
        "median_near_2pct_days": {
            "summer": float(summer["near_2pct_days"].median()),
            "non_summer": float(conf[~conf["month"].isin(SUMMER)]["near_2pct_days"].median()),
        },
        "window_start_hour_counts": {
            "summer": hours(summer),
            "winter": hours(winter),
            "all": hours(conf),
        },
        "share_weekend": float(conf["weekend"].mean()),
        "summer_official_4cp_in_12cp_window": float(
            summer["official_4cp_in_window"].dropna().astype(bool).mean()
        ),
        "n_summer_with_official_4cp": int(summer["official_4cp_in_window"].notna().sum()),
        "summer_proxy_4cp_in_12cp_window": float(
            summer["proxy_4cp_in_window"].dropna().astype(bool).mean()
        ),
        "non_summer_windows_above_lowest_summer_peak": above_summer,
        "i01_months_changed_by_exclude": int(cat["i01_exclude_changes_window"].sum()),
        "i02_months_with_exact_ties": int((cat["n_tied"] > 1).sum()),
        "first_12cp_period_months_observed": first.to_dict(orient="records"),
        "median_p_4cp_identified_summer": float(summer["p_4cp_identified"].median()),
        "e01_misses_with_proxy_probability": e01_misses,
        "deviations": [
            "Preregistered 'count of 12CP windows outside June-September' equals eight per "
            "period by construction; reported instead as the number of non-summer windows above "
            "the lowest summer 12CP window of the same period.",
        ],
        "not_yet_available": ["DS-10 monthly operations reports"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    cat, model = build_catalog(root)
    processed = root / "data/processed/event_catalog_12cp.parquet"
    processed.parent.mkdir(parents=True, exist_ok=True)
    cat.to_parquet(processed)
    out = root / "results/e02"
    out.mkdir(parents=True, exist_ok=True)
    table = out / "event_catalog_12cp.csv"
    cat.to_csv(table, index=False, float_format="%.6f")
    summary = summarize(cat, root / "results/validation/e01_summary.json")
    summary["proxy_error_model"] = model
    write_sidecar(
        root,
        out,
        experiment="E02",
        config={
            "rule": "ercot_12cp_2026",
            "i01_variant": "exclude",
            "n_draws": N_DRAWS,
            "base_seed": BASE_SEED,
            "identified_threshold": IDENTIFIED,
            "missing_limit": MISSING_LIMIT,
            "periods": [FIRST_PERIOD, LAST_PERIOD],
        },
        inputs=[
            root / "data/interim/ercot/fuel_mix_15min.parquet",
            root / "data/interim/eia/eia930_ercot_hourly.parquet",
            root / "data/interim/ercot/native_load_hourly.parquet",
            root / "results/validation/e01_match_table.csv",
        ],
        outputs=[table, processed],
        results=summary,
    )
    keys = (
        "n_months",
        "share_identified_p_ge_0.9",
        "median_p_identified",
        "share_identified_summer",
        "share_identified_non_summer",
        "share_same_day_p_ge_0.9",
        "median_g2_pct",
        "median_near_2pct_days",
        "share_weekend",
        "summer_official_4cp_in_12cp_window",
        "n_summer_with_official_4cp",
        "summer_proxy_4cp_in_12cp_window",
        "i01_months_changed_by_exclude",
        "i02_months_with_exact_ties",
    )
    for key in keys:
        print(key, summary[key])
    print("error model", model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
