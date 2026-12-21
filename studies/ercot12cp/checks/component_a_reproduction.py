"""Component A validation: reproduce official 4CP determinants and wholesale rates.

Reads only acquired public files and writes results/validation/component_a*.{json,csv}.
Each check reports the published value, the reproduced value and the difference; nothing is
tuned to match.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

import cpalloc
from cpalloc.timeclock import local_ending_to_utc_start
from cpflex.data.parse import ParseError, parse_4cp_calculation, parse_rate_matrix

TZ = "America/Chicago"
EXCLUDE = re.compile(r"PRELIMINARY|Comparison|-0\dCP|\d{4}-0\dCP", re.IGNORECASE)
PREFER = [re.compile(p, re.IGNORECASE) for p in (r"revised|amendment", r"filing|filed", r".")]


def unpack(root: Path) -> Path:
    archive = root / "data/raw/ercot/4cp_archive/1996-2020_FourCoincidentPeakCalculations.zip"
    out = root / "data/interim/ercot/4cp_archive"
    if not out.exists():
        out.mkdir(parents=True)
        with zipfile.ZipFile(archive) as zf:
            zf.extractall(out)
    return out


def candidate_files(root: Path) -> list[Path]:
    arch = unpack(root)
    files = [p for p in arch.rglob("*") if p.suffix.lower() in (".xls", ".xlsx")]
    files += sorted((root / "data/raw/ercot/4cp_np9_83_m").glob("*.zip"))
    return [f for f in files if not EXCLUDE.search(f.name)]


def choose(calcs: list) -> dict[int, object]:
    by_year: dict[int, list] = {}
    for c in calcs:
        by_year.setdefault(c.year, []).append(c)
    chosen = {}
    for year, group in by_year.items():
        for pat in PREFER:
            hits = [c for c in group if pat.search(Path(c.path).name)]
            if hits:
                chosen[year] = sorted(hits, key=lambda c: c.path)[-1]
                break
    return chosen


def reproduce_calculation(calc, rule) -> dict:
    months = (6, 7, 8, 9)
    vals = calc.dsp[[f"m{m}" for m in months]].to_numpy()
    labels_ok = all(calc.interval_local_ending(m) is not None for m in months)
    if labels_ok:
        starts = [
            local_ending_to_utc_start(
                calc.interval_local_ending(m).date(),
                f"{calc.interval_local_ending(m):%H:%M}",
                TZ,
            )
            for m in months
        ]
        peaks = cpalloc.peakset_from_starts(rule, calc.year, starts)
        index = pd.DatetimeIndex(starts)
        reproduced = np.array(
            [cpalloc.coincident_demand(pd.Series(row, index=index), peaks) for row in vals]
        )
    else:
        reproduced = vals.mean(axis=1)
    published = calc.dsp["average_published"].to_numpy()
    dsp_err = np.abs(reproduced - published)
    totals_rep = {m: math.fsum(calc.dsp[f"m{m}"]) for m in months}
    tot_err = max(abs(totals_rep[m] - calc.ercot_totals_mw[m]) for m in months)
    avg_rep = math.fsum(calc.ercot_totals_mw.values()) / 4.0
    return {
        "year": calc.year,
        "file": Path(calc.path).name,
        "n_dsp": len(calc.dsp),
        "interval_labels": {str(m): calc.interval_labels[m] for m in months},
        "engine_peakset_used": labels_ok,
        "dsp_average_max_abs_err_mw": float(dsp_err.max()),
        "ercot_monthly_total_max_abs_err_mw": float(tot_err),
        "ercot_average_published_mw": calc.ercot_average_mw,
        "ercot_average_reproduced_mw": avg_rep,
        "ercot_average_abs_err_mw": abs(avg_rep - calc.ercot_average_mw),
    }


def rate_checks(matrix, official_4cp_kw: dict[str, float]) -> tuple[dict, pd.DataFrame]:
    t = matrix.tsp.dropna(subset=["tcos_usd", "access_fee_usd_per_kw_yr"])
    t = t[t["access_fee_usd_per_kw_yr"] > 0].copy()
    fee_sum = math.fsum(matrix.tsp["access_fee_usd_per_kw_yr"].fillna(0.0))
    ratio = matrix.total_tcos_usd / matrix.total_dsp_4cp_kw
    rows = []
    for _, r in t.iterrows():
        implied = r["tcos_usd"] / r["access_fee_usd_per_kw_yr"]
        match = [
            k
            for k, d in official_4cp_kw.items()
            if abs(r["tcos_usd"] / d - r["access_fee_usd_per_kw_yr"]) <= 5e-7 + 1e-12
        ]
        nearest = min(official_4cp_kw, key=lambda k: abs(official_4cp_kw[k] - implied))
        err = r["tcos_usd"] / official_4cp_kw[nearest] - r["access_fee_usd_per_kw_yr"]
        rows.append(
            {
                "nearest_official_4cp": nearest,
                "rate_error_at_nearest_usd_per_kw_yr": err,
                "matrix": Path(matrix.path).name,
                "entity": r["entity"],
                "source_docket": r["source_docket"],
                "tcos_usd": r["tcos_usd"],
                "access_fee_usd_per_kw_yr": r["access_fee_usd_per_kw_yr"],
                "implied_denominator_kw": implied,
                "matching_official_4cp": ";".join(match),
            }
        )
    vint = pd.DataFrame(rows)
    alloc = cpalloc.allocate(
        matrix.tsp.set_index("entity")["dsp_4cp_kw"].fillna(0.0),
        matrix.total_tcos_usd,
        rate_usd_per_kw_yr=matrix.postage_stamp_usd_per_kw_yr,
    )
    summary = {
        "matrix": Path(matrix.path).name,
        "measurement_year": matrix.measurement_year,
        "total_tcos_usd": matrix.total_tcos_usd,
        "total_dsp_4cp_kw": matrix.total_dsp_4cp_kw,
        "dsp_4cp_column_sum_kw": math.fsum(matrix.tsp["dsp_4cp_kw"].fillna(0.0)),
        "postage_stamp_published": matrix.postage_stamp_usd_per_kw_yr,
        "sum_of_tsp_access_fees": fee_sum,
        "sum_of_fees_minus_published": fee_sum - matrix.postage_stamp_usd_per_kw_yr,
        "tcos_over_current_4cp": ratio,
        "tcos_over_current_4cp_minus_published": ratio - matrix.postage_stamp_usd_per_kw_yr,
        "charges_at_published_rate_minus_tcos_usd": alloc.residual_usd,
        "n_tsp_with_rates": len(vint),
        "n_tsp_denominator_matched": int((vint["matching_official_4cp"] != "").sum()),
        "max_abs_rate_error_at_nearest_official_4cp": float(
            vint["rate_error_at_nearest_usd_per_kw_yr"].abs().max()
        ),
        "n_tsp_within_0p01_at_nearest": int(
            (vint["rate_error_at_nearest_usd_per_kw_yr"].abs() <= 0.01).sum()
        ),
    }
    return summary, vint


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)
    root = args.root.resolve()
    rule = cpalloc.load_cp(root / "specs/rules/ercot_4cp.yaml")

    parsed, failures = [], []
    for f in candidate_files(root):
        try:
            parsed.append(parse_4cp_calculation(f))
        except (ParseError, ValueError, KeyError) as exc:
            failures.append({"file": f.name, "reason": str(exc)[:200]})
    chosen = choose(parsed)
    repro = [reproduce_calculation(chosen[y], rule) for y in sorted(chosen)]

    official = {f"ercot_4cp_{r['year']}": r["ercot_average_published_mw"] * 1000.0 for r in repro}
    mats = sorted((root / "data/interim/puct/matrices").rglob("*.xlsx"))
    matrices = [parse_rate_matrix(m) for m in mats]
    for m in matrices:
        official[f"matrix_{Path(m.path).stem.replace(' ', '_')}"] = m.total_dsp_4cp_kw
    rate_summaries, vintages = [], []
    for m in matrices:
        s, v = rate_checks(m, official)
        rate_summaries.append(s)
        vintages.append(v)

    out = root / "results/validation"
    out.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(repro).drop(columns=["interval_labels"]).to_csv(
        out / "component_a_4cp_reproduction.csv", index=False
    )
    pd.concat(vintages).to_csv(out / "component_a_rate_vintages.csv", index=False)
    record = {
        "check": "component_a_reproduction",
        "acceptance": {
            "dsp_average_tolerance_mw": 5e-7,
            "rate_tolerance_usd_per_kw_yr": 0.01,
        },
        "four_cp": repro,
        "unparsed_files": failures,
        "rates": rate_summaries,
        "dsp_average_all_within_tolerance": all(
            r["dsp_average_max_abs_err_mw"] <= 5e-7 for r in repro
        ),
        "ercot_average_all_within_tolerance": all(
            r["ercot_average_abs_err_mw"] <= 5e-7 for r in repro
        ),
    }
    (out / "component_a.json").write_text(json.dumps(record, indent=2, default=float) + "\n")
    print(
        json.dumps(
            {
                k: record[k]
                for k in ("dsp_average_all_within_tolerance", "ercot_average_all_within_tolerance")
            }
        )
    )
    print(
        pd.DataFrame(repro)[
            [
                "year",
                "file",
                "n_dsp",
                "engine_peakset_used",
                "dsp_average_max_abs_err_mw",
                "ercot_monthly_total_max_abs_err_mw",
                "ercot_average_abs_err_mw",
            ]
        ].to_string(index=False)
    )
    print(pd.DataFrame(rate_summaries).T.to_string())
    print("unparsed:", len(failures))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
