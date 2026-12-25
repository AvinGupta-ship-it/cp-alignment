"""E29: host-generator output at reconstructed 12CP windows (Component O, H14).

For every monthly 12CP window in the parent catalog whose operating day is covered by the public
60-day SCED disclosures, the mean telemetered net output of the Bosque County combined-cycle
resources (ERCOT names beginning ``BOSQUESW``, QSE ``QCALP``) is computed over the 30-minute
window. Coverage of a co-located load L is min(L, G)/L for L of 190 MW (first phase) and 400 MW
(both phases) as announced (register PR-01, PR-02). Each file's SCED time stamps are checked
against the implied operating day.

Usage: python studies/txdc/e29_host_output.py
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from cpflex.data import sced60

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "e29"
RAW_MANIFEST = ROOT / "data" / "raw" / "MANIFEST.jsonl"
PREFIX = "BOSQUESW"
LOADS_MW = (190.0, 400.0)


def main() -> None:
    s = requests.Session()
    s.headers["User-Agent"] = (
        "cp-alignment research (https://github.com/AvinGupta-ship-it/cp-alignment)"
    )
    listing = sced60.parse_listing(s.get(sced60.LIST_URL, timeout=120).text)
    by_day = listing.drop_duplicates("operating_day", keep="last").set_index("operating_day")
    cat = pd.read_csv(ROOT / "results" / "e02" / "event_catalog_12cp.csv")
    cat["local_start"] = pd.to_datetime(cat["local_start"])
    cat = cat[cat["local_start"].dt.date.isin(by_day.index)]
    rows, hsl_rows = [], []
    for _, w in cat.iterrows():
        day = w["local_start"].date()
        doc = by_day.loc[day]
        out = sced60.resource_output(sced60.download(doc["doc_id"], s), prefix=PREFIX)
        stamp_days = set(out["sced_time"].dt.date)
        if stamp_days != {day}:
            raise RuntimeError(f"operating day mismatch for {day}: {sorted(stamp_days)}")
        start = datetime.fromisoformat(str(w["local_start"]))
        g = sced60.window_mean(out, start)
        hsl = out.groupby("sced_time")["hsl_mw"].sum()
        row = {
            "calendar_year": int(w["calendar_year"]),
            "month": int(w["month"]),
            "window_start_local": start.isoformat(sep=" "),
            "system_demand_mw": float(w["value_mw"]),
            "resources": "+".join(sorted(g.index)),
            "host_output_mw": float(g.sum()),
            "day_max_hsl_mw": float(hsl.max()),
            "doc_id": doc["doc_id"],
        }
        for load in LOADS_MW:
            row[f"coverage_{int(load)}mw"] = min(load, max(row["host_output_mw"], 0.0)) / load
        rows.append(row)
        hsl_rows.append(float(hsl.max()))
        print(f"{day}: G = {row['host_output_mw']:.1f} MW")
    df = pd.DataFrame(rows)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(RESULTS / "host_output_12cp_windows.csv", index=False)
    summary = {
        "windows": len(df),
        "first_window": df["window_start_local"].min(),
        "last_window": df["window_start_local"].max(),
        "mean_host_output_mw": df["host_output_mw"].mean(),
        "min_host_output_mw": df["host_output_mw"].min(),
        "max_day_hsl_mw": max(hsl_rows),
        "annualized_coverage_190mw": df["coverage_190mw"].mean(),
        "annualized_coverage_400mw": df["coverage_400mw"].mean(),
        "windows_host_below_400mw": int((df["host_output_mw"] < 400).sum()),
    }
    pd.Series(summary).to_csv(RESULTS / "summary.csv", header=["value"])
    print(pd.Series(summary).to_string())


if __name__ == "__main__":
    main()
