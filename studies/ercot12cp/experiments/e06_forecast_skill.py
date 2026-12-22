"""E06: forecast skill, calibration and alert trade-offs from public information.

Rolling origin by calendar year: models are fitted on days before 1 January of the test year
and evaluated on that year, for both rules (4CP, 12CP) and both decision times (09:00 on the
operating day; 15:00 on the previous day). The truth is the 15-minute system demand series of
Component B and the rule's month-peak windows selected from it.

Three configurations:
  eia930_full     EIA-930 forecast, scenario model trained from 2015, test years 2018-2026.
  eia930_matched  EIA-930 forecast, scenario model trained from 12 December 2023, test years
                  2025-2026.
  ercot_matched   ERCOT seven-day load forecast (in-use model, posting at or before 08:45 for
                  the day-of decision and 14:45 on the previous day for the day-ahead
                  decision), same training window and test years.
Climatology (M0) is always trained on the full history, since it uses no forecast. The two
matched configurations differ only in the forecast and are compared on common test days.

Outputs: results/e06/table_s6.csv (probability scores), table_s7.csv and table_s7_by_class.csv
(alert trade-offs), table_s6_paired.csv (ERCOT against EIA-930 forecasts) and summary.json.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpalloc.timeclock import STEP
from cpflex.events.proxy import composite_demand, system_demand
from cpflex.forecast.daily import DAY_AHEAD, DAY_OF, assert_no_leakage, daily_table, windows_table
from cpflex.forecast.metrics import (
    brier,
    calibration_slope,
    crps_from_quantiles,
    isotonic_apply,
    isotonic_fit,
    log_score,
    mape,
    pinball,
)
from cpflex.forecast.models import Climatology, ScenarioModel, ThresholdRule
from cpflex.provenance import write_sidecar

TZ = "America/Chicago"
YEARS = range(2015, 2027)
TEST_YEARS = range(2018, 2027)
ARCHIVE_START = pd.Timestamp("2023-12-12")
CONFIGS = {
    "eia930_full": ("eia930", pd.Timestamp("2015-01-01"), TEST_YEARS),
    "eia930_matched": ("eia930", ARCHIVE_START, range(2025, 2027)),
    "ercot_matched": ("ercot", ARCHIVE_START, range(2025, 2027)),
}
ERCOT_CUT = {"day_of_0900": "08:45", "day_ahead_1500": "14:45"}
BUDGETS = (5, 10, 20, 40)
QS = np.round(np.arange(0.05, 0.96, 0.05), 2)
QS_DENSE = np.round(np.arange(0.01, 1.0, 0.01), 2)
N_BOOT = 1000
SEED = 58006


def window_hours(start: pd.Timestamp, k: int) -> set[tuple[pd.Timestamp, int]]:
    out = set()
    for j in range(k):
        t = (start + j * STEP).tz_convert(TZ)
        out.add((t.tz_localize(None).normalize(), t.hour))
    return out


def scores_matrix(model, rows: pd.DataFrame) -> np.ndarray:
    return (
        np.vstack([model.hour_scores(r) for _, r in rows.iterrows()])
        if len(rows)
        else (np.zeros((0, 24)))
    )


def alert_eval(train_scores, test_scores, test, k, budget) -> list[dict]:
    """Alert every hour whose score reaches the threshold that gives ``budget`` alerted hours
    per month on average in the training years. The realized alert rate in the test year is
    reported, since a fixed threshold does not enforce the budget month by month (an online
    cap would spend the budget early in the month and make recall depend on the cap rule).
    A capture is a month whose whole peak window lies in alerted hours."""
    flat = np.sort(train_scores["scores"].ravel())[::-1]
    n_alert = int(round(budget * train_scores["n_months"]))
    tau = flat[min(n_alert, len(flat) - 1)] if n_alert > 0 else np.inf
    out = []
    for (year, month), g in test.groupby(["year", "month"]):
        alerted = {
            (d, int(h))
            for i, d in zip(g.index, g["day"], strict=True)
            for h in np.flatnonzero((test_scores[i] > tau) & (test_scores[i] > 0))
        }
        need = window_hours(g["peak_start"].iloc[0], k)
        out.append(
            {
                "budget": budget,
                "year": int(year),
                "month": int(month),
                "month_class": g["month_class"].iloc[0],
                "captured": need <= alerted,
                "alerts": len(alerted),
                "false_alarms": len([x for x in alerted if x not in need]),
            }
        )
    return out


def block_bootstrap_bss(test: pd.DataFrame, p_model: str, p_ref: str, rng) -> tuple:
    sse = test.assign(e_m=(test[p_model] - test["y"]) ** 2, e_r=(test[p_ref] - test["y"]) ** 2)
    blocks = sse.groupby(["year", "month"])[["e_m", "e_r"]].sum().reset_index()
    by_year = {y: g[["e_m", "e_r"]].to_numpy() for y, g in blocks.groupby("year")}
    stats = []
    for _ in range(N_BOOT):
        tot = np.zeros(2)
        for arr in by_year.values():
            tot += arr[rng.integers(0, len(arr), len(arr))].sum(axis=0)
        stats.append(1 - tot[0] / tot[1] if tot[1] > 0 else np.nan)
    point = 1 - blocks["e_m"].sum() / blocks["e_r"].sum()
    lo, hi = np.nanquantile(stats, [0.05, 0.95])
    return float(point), float(lo), float(hi)


def ercot_issued(forecast: pd.DataFrame, decision) -> pd.DataFrame:
    f = forecast[forecast["cut_local"].str[11:] == ERCOT_CUT[decision.name]]
    return pd.DataFrame(
        {
            "issue_day": pd.to_datetime(f["cut_local"].str[:10]),
            "target_utc_start": f["target_utc_start"],
            "forecast_mw": f["forecast_mw"],
            "available_at": f["post_utc"],
        }
    )


def run(rule_name, rule, k, decision, demand, eia, issued, train_start, test_years):
    w = windows_table(demand, rule, YEARS)
    table = daily_table(w, eia, k, decision, issued=issued)
    assert_no_leakage(table)
    table["y"] = table["outcome"].astype(float)
    targets_day = issued is not None or decision.offset_days == 0
    records, alerts = [], []
    for ty in test_years:
        cutoff = pd.Timestamp(f"{ty}-01-01")
        train = table[table["day"] < cutoff].copy()
        train_f = train[train["day"] >= train_start]
        test = table[table["year"] == ty].copy()
        if test.empty or train["outcome"].sum() == 0:
            continue
        m0 = Climatology().fit(train, decision.hour, decision.offset_days)
        m2 = ScenarioModel().fit(
            train_f, decision.hour, decision.offset_days, cutoff, relative_hours=targets_day
        )
        test["p_m0"] = [m0.prob(r) for _, r in test.iterrows()]
        test["p_m2"] = [m2.prob(r) for _, r in test.iterrows()]
        if records:  # recalibrate with out-of-sample predictions of earlier test years only
            pr = pd.concat(records).dropna(subset=["p_m2"])
            knots = isotonic_fit(pr["p_m2"].to_numpy(), pr["y"].to_numpy())
            test["p_m2_iso"] = isotonic_apply(knots, test["p_m2"].to_numpy())
        else:
            test["p_m2_iso"] = np.nan
        q = np.vstack([m2.quantiles(r, QS_DENSE) for _, r in test.iterrows()])
        test["crps_m2"] = [
            crps_from_quantiles(q[i : i + 1], test["t_act"].to_numpy()[i : i + 1], QS_DENSE)
            for i in range(len(test))
        ]
        test["pinball_m2"] = [
            pinball(q[i : i + 1][:, np.isin(QS_DENSE, QS)], test["t_act"].to_numpy()[i : i + 1], QS)
            for i in range(len(test))
        ]
        test["f_for_mape"] = test["f_day_max"] if decision.offset_days == 0 else test["f_ref"]
        records.append(test)
        models = {"M0": m0, "M2": m2}
        if decision.offset_days == 0:  # the overview's alert rule is a day-of rule
            models["M1"] = ThresholdRule()
        for name, model in models.items():
            tr_rows = train if name == "M0" else train_f[train_f["f_ref"].notna()]
            tr = {
                "scores": scores_matrix(model, tr_rows),
                "n_months": tr_rows.groupby(["year", "month"]).ngroups,
            }
            te = scores_matrix(model, test.reset_index(drop=True))
            for b in BUDGETS:
                for rec in alert_eval(tr, te, test.reset_index(drop=True), k, b):
                    alerts.append(
                        {"rule": rule_name, "decision": decision.name, "model": name, **rec}
                    )
    return pd.concat(records), pd.DataFrame(alerts)


def paired(res_a: pd.DataFrame, res_b: pd.DataFrame, rng) -> list[dict]:
    """Brier skill of forecast source A against B for the scenario model on common days."""
    cols = ["day", "year", "month", "month_class", "y"]
    m = res_a[[*cols, "p_m2"]].merge(
        res_b[["day", "p_m2"]], on="day", suffixes=("_a", "_b"), validate="one_to_one"
    )
    m = m.dropna(subset=["p_m2_a", "p_m2_b"])
    rows = []
    for label, g in [("all", m), *m.groupby("month_class")]:
        if g.empty:
            continue
        point, lo, hi = block_bootstrap_bss(g, "p_m2_a", "p_m2_b", rng)
        rows.append(
            {
                "class": label,
                "n_days": int(len(g)),
                "n_months": int(g.groupby(["year", "month"]).ngroups),
                "brier_a": brier(g["p_m2_a"].to_numpy(), g["y"].to_numpy()),
                "brier_b": brier(g["p_m2_b"].to_numpy(), g["y"].to_numpy()),
                "bss_a_vs_b": point,
                "bss_lo90": lo,
                "bss_hi90": hi,
            }
        )
    return rows


def summarize_probs(res: pd.DataFrame, rng) -> list[dict]:
    rows = []
    record_months = set()
    peaks = res.drop_duplicates(["year", "month"])[["year", "month", "peak_value"]]
    for m, g in peaks.sort_values("year").groupby("month"):
        best = -np.inf
        for _, r in g.iterrows():
            if r["peak_value"] > best:
                if np.isfinite(best):
                    record_months.add((int(r["year"]), int(m)))
                best = r["peak_value"]
    res = res.assign(
        record=[(y, m) in record_months for y, m in zip(res["year"], res["month"], strict=True)]
    )
    groups = (
        [("all", res)]
        + [(c, g) for c, g in res.groupby("month_class")]
        + [("record_months", res[res["record"]])]
    )
    for label, g in groups:
        g = g.dropna(subset=["p_m2"])
        if g.empty:
            continue
        rec = {
            "class": label,
            "n_days": int(len(g)),
            "n_months": int(g.groupby(["year", "month"]).ngroups),
            "share_months_actionable": float(g.groupby(["year", "month"])["outcome"].any().mean()),
        }
        for mdl in ("m0", "m2"):
            p, y = g[f"p_{mdl}"].to_numpy(), g["y"].to_numpy()
            rec[f"brier_{mdl}"] = brier(p, y)
            rec[f"log_{mdl}"] = log_score(p, y)
            rec[f"cal_intercept_{mdl}"], rec[f"cal_slope_{mdl}"] = calibration_slope(p, y)
        rec["bss_m2_vs_m0"], rec["bss_lo90"], rec["bss_hi90"] = block_bootstrap_bss(
            g, "p_m2", "p_m0", rng
        )
        gi = g.dropna(subset=["p_m2_iso"])
        if len(gi) and gi["y"].sum() > 0:
            pi, yi = gi["p_m2_iso"].to_numpy(), gi["y"].to_numpy()
            rec["brier_m2_iso"] = brier(pi, yi)
            rec["cal_intercept_m2_iso"], rec["cal_slope_m2_iso"] = calibration_slope(
                np.clip(pi, 1e-4, 1 - 1e-4), yi
            )
            rec["bss_m2_iso_vs_m0"], rec["bss_iso_lo90"], rec["bss_iso_hi90"] = block_bootstrap_bss(
                gi, "p_m2_iso", "p_m0", rng
            )
        rec["daily_peak_mape"] = mape(g["f_for_mape"].to_numpy(), g["t_day"].to_numpy())
        rec["crps_m2_mw"] = float(g["crps_m2"].mean())
        rec["pinball_m2_mw"] = float(g["pinball_m2"].mean())
        rows.append(rec)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    root = ap.parse_args(argv).root.resolve()
    fm_path = root / "data/interim/ercot/fuel_mix_15min.parquet"
    eia_path = root / "data/interim/eia/eia930_ercot_hourly.parquet"
    fc_path = root / "data/interim/ercot/seven_day_forecast_in_use.parquet"
    eia = pd.read_parquet(eia_path)
    ercot_fc = pd.read_parquet(fc_path)
    demand, _ = composite_demand(system_demand(pd.read_parquet(fm_path), eia))
    rules = {
        "4CP": (cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml"), 1),
        "12CP": (cpalloc.load_cp(root / "specs/rules/ercot_12cp_2026.yaml"), 2),
    }
    rng = np.random.default_rng(SEED)
    prob_rows, alert_tables, paired_rows = [], [], []
    for rname, (rule, k) in rules.items():
        for decision in (DAY_OF, DAY_AHEAD):
            results = {}
            for cname, (source, train_start, test_years) in CONFIGS.items():
                issued = ercot_issued(ercot_fc, decision) if source == "ercot" else None
                res, al = run(
                    rname, rule, k, decision, demand, eia, issued, train_start, test_years
                )
                results[cname] = res
                alert_tables.append(al.assign(config=cname))
                for rec in summarize_probs(res, rng):
                    prob_rows.append(
                        {"config": cname, "rule": rname, "decision": decision.name, **rec}
                    )
            for rec in paired(results["ercot_matched"], results["eia930_matched"], rng):
                paired_rows.append({"rule": rname, "decision": decision.name, **rec})
    probs = pd.DataFrame(prob_rows)
    alerts = pd.concat(alert_tables)
    pairs = pd.DataFrame(paired_rows)

    def agg(g: pd.DataFrame) -> pd.Series:
        caps = int(g["captured"].sum())
        return pd.Series(
            {
                "months": len(g),
                "recall": g["captured"].mean(),
                "alerts_per_month": g["alerts"].mean(),
                "false_alarms_per_capture": g["false_alarms"].sum() / caps if caps else np.nan,
            }
        )

    keys = ["config", "rule", "decision", "model", "budget"]
    alert_summary = alerts.groupby(keys).apply(agg, include_groups=False).reset_index()
    alert_by_class = (
        alerts.groupby([*keys, "month_class"]).apply(agg, include_groups=False).reset_index()
    )
    out = root / "results/e06"
    out.mkdir(parents=True, exist_ok=True)
    p6, p7 = out / "table_s6.csv", out / "table_s7.csv"
    probs.to_csv(p6, index=False, float_format="%.6f")
    alert_summary.to_csv(p7, index=False, float_format="%.6f")
    p7c = out / "table_s7_by_class.csv"
    alert_by_class.to_csv(p7c, index=False, float_format="%.6f")
    p6p = out / "table_s6_paired.csv"
    pairs.to_csv(p6p, index=False, float_format="%.6f")
    allrows = probs[probs["class"] == "all"]
    calib = {
        f"{r.config}/{r.rule}/{r.decision}": {
            "cal_slope_m2": r.cal_slope_m2,
            "cal_slope_m2_iso": r.cal_slope_m2_iso,
            "bss": r.bss_m2_vs_m0,
            "bss_90": [r.bss_lo90, r.bss_hi90],
            "bss_iso": r.bss_m2_iso_vs_m0,
            "bss_iso_90": [r.bss_iso_lo90, r.bss_iso_hi90],
        }
        for r in allrows.itertuples()
    }
    summary = {
        "test_years": [min(TEST_YEARS), max(TEST_YEARS)],
        "pooled": calib,
        "acceptance_cal_slope_in_0.8_1.2": {
            key: {
                "raw": bool(0.8 <= v["cal_slope_m2"] <= 1.2),
                "isotonic": bool(0.8 <= v["cal_slope_m2_iso"] <= 1.2),
            }
            for key, v in calib.items()
        },
        "recall_by_class": alert_by_class.to_dict(orient="records"),
        "share_months_actionable": {
            f"{r.rule}/{r.decision}/{r._4}": r.share_months_actionable
            for r in probs[probs["config"] == "eia930_full"].itertuples()
        },
        "ercot_vs_eia930_matched": pairs.to_dict(orient="records"),
        "daily_peak_mape": {
            f"{r.config}/{r.rule}/{r.decision}": r.daily_peak_mape for r in allrows.itertuples()
        },
        "notes": [
            "M3 (gradient-boosted quantiles) is not yet fitted; model choice in E07 is among "
            "M0-M2.",
            "With the EIA-930 source the day-ahead decision sees only the forecast for the "
            "previous operating day; with the ERCOT source it sees ERCOT's forecast of the "
            "operating day as posted at or before 14:45 on the previous day.",
            "EIA-930 forecast values are taken from the current six-month files; possible "
            "revisions after first publication are not reconstructed. ERCOT forecasts are "
            "archived postings and are real-time as posted.",
            "The ERCOT archive starts on 11 December 2023, so the matched configurations train "
            "the scenario model on at most two years and are tested on 2025-2026 only.",
        ],
    }
    write_sidecar(
        root,
        out,
        experiment="E06",
        config={
            "test_years": list(TEST_YEARS),
            "budgets": list(BUDGETS),
            "n_boot": N_BOOT,
            "seed": SEED,
            "decision_times": ["09:00 D", "15:00 D-1"],
            "configs": {
                c: {"source": src, "train_start": str(ts.date()), "test_years": list(ty)}
                for c, (src, ts, ty) in CONFIGS.items()
            },
            "ercot_cuts": ERCOT_CUT,
        },
        inputs=[fm_path, eia_path, fc_path],
        outputs=[p6, p6p, p7, p7c],
        results=summary,
    )
    cols = [
        "config",
        "rule",
        "decision",
        "class",
        "n_months",
        "share_months_actionable",
        "brier_m0",
        "brier_m2",
        "bss_m2_vs_m0",
        "bss_lo90",
        "bss_hi90",
        "cal_slope_m2",
        "cal_slope_m2_iso",
        "bss_m2_iso_vs_m0",
        "daily_peak_mape",
    ]
    print(probs[cols].round(3).to_string(index=False))
    print(pairs.round(3).to_string(index=False))
    print(alert_summary.round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
