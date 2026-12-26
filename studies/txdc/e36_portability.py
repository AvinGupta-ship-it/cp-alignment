"""E36: portability of `cpalloc` to a non-ERCOT coincident-peak rule (PJM summer 5CP).

The bundled rule `pjm_5cp_summer` (register R-19 to R-21) selects the five highest non-holiday
weekday daily peaks of PJM RTO unrestricted load from 1 June to 30 September. PJM's metered
load feed is account-gated, so the public proxy is the EIA-930 hourly demand of the PJM
balancing authority (I-10), which excludes load drop estimates and so is restricted load.

For each summer with a published 5CP table (2022-2026) the selection is computed from the proxy
and compared with PJM's published dates and hours; MW are compared to show the size of the
proxy difference. Criterion (EXTENSION_EXPERIMENTS.md, E36): the reproduced days and hours match
the published ones in every year, under the prespecified holiday calendar (NERC holidays, I-09).
The alternative calendar (observed federal holidays, the bundled rule's calendar since E36) is
reported alongside,
with two diagnostics: the selection without any day filter, and the rank in the proxy of each
published peak among all summer daily peaks.

Usage: python studies/txdc/e36_portability.py
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from cpalloc import rules
from cpalloc.peaks import select_peaks

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "results" / "e36"
YEARS = (2022, 2023, 2024, 2025, 2026)
ROW = re.compile(r"^\s*([A-Z][a-z]+day)\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\d{1,2}):00\s+([\d,]+)\s*$")


def published(year: int) -> pd.DataFrame:
    text = subprocess.run(
        ["pdftotext", "-layout", str(RAW / f"pjm/summer_{year}_peaks_and_5cps.pdf"), "-"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    block = text[text.index("RTO Coincident Peaks (5CP)") :]
    rows = []
    for line in block.splitlines():
        m = ROW.match(line)
        if m:
            rows.append(
                {
                    "date": pd.Timestamp(m.group(2)).date(),
                    "hour_ending": int(m.group(3)),
                    "published_mw": float(m.group(4).replace(",", "")),
                }
            )
        if len(rows) == 5:
            break
    if len(rows) != 5:
        raise ValueError(f"could not read five peaks for {year}")
    return pd.DataFrame(rows)


def proxy(year: int) -> pd.Series:
    """EIA-930 PJM hourly demand as 15-minute values indexed by UTC interval start."""
    parts = []
    for half in ("Jan_Jun", "Jul_Dec"):
        path = RAW / f"eia/eia930_balance/EIA930_BALANCE_{year}_{half}.csv"
        cols = ["Balancing Authority", "UTC Time at End of Hour", "Demand (MW)"]
        df = pd.read_csv(path, usecols=cols, thousands=",", low_memory=False)
        df = df[df["Balancing Authority"] == "PJM"]
        end = pd.to_datetime(df["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p", utc=True)
        parts.append(
            pd.Series(pd.to_numeric(df["Demand (MW)"], errors="coerce").to_numpy(), index=end)
        )
    hourly = pd.concat(parts).sort_index()
    hourly = hourly[~hourly.index.duplicated()]
    hourly.index = hourly.index - pd.Timedelta(hours=1)
    grid = pd.date_range(
        hourly.index.min(), hourly.index.max() + pd.Timedelta(minutes=45), freq="15min", tz="UTC"
    )
    return hourly.reindex(grid, method="ffill", limit=3)


def label(ps_window_start: pd.Timestamp) -> tuple[object, int]:
    local = ps_window_start.tz_convert("America/New_York")
    return local.date(), local.hour + 1


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rule = rules.load_cp(rules.bundled("pjm_5cp_summer.yaml"))

    def variant(day_filter: object) -> rules.CoincidentPeakRule:
        ps = rule.peak_selection.model_copy(update={"day_filter": day_filter})
        return rule.model_copy(update={"peak_selection": ps})

    bundled_filter = rule.peak_selection.day_filter
    assert bundled_filter is not None
    federal = variant(bundled_filter.model_copy(update={"value": "federal_non_holiday_weekdays"}))
    nerc = variant(bundled_filter.model_copy(update={"value": "nerc_non_holiday_weekdays"}))
    unfiltered = variant(None)
    rule = nerc  # prespecified calendar for the decision (I-09)
    rows, summary = [], []
    for year in YEARS:
        pub = published(year)
        series = proxy(year)
        ps = select_peaks(series, rule, year, allow_missing=True)
        ps_nf = select_peaks(series, unfiltered, year, allow_missing=True)
        ps_fed = select_peaks(series, federal, year, allow_missing=True)
        got = {label(w.start_utc): w.value for w in ps.windows}
        got_nf = {label(w.start_utc) for w in ps_nf.windows}
        got_fed = {label(w.start_utc) for w in ps_fed.windows}
        # rank of each published hour among daily peaks of eligible days in the proxy
        local = series.tz_convert("America/New_York")
        hourly = local[local.index.minute == 0]
        summer = hourly[(hourly.index.month >= 6) & (hourly.index.month <= 9)]
        daily = summer.groupby(summer.index.date).max().sort_values(ascending=False)
        for r in pub.itertuples():
            key = (r.date, r.hour_ending)
            at = pd.Timestamp(r.date).tz_localize("America/New_York") + pd.Timedelta(
                hours=r.hour_ending - 1
            )
            proxy_mw = float(local.get(at, np.nan))
            rows.append(
                {
                    "year": year,
                    "date": r.date,
                    "hour_ending_ept": r.hour_ending,
                    "published_mw": r.published_mw,
                    "proxy_mw_same_hour": proxy_mw,
                    "difference_pct": 100 * (proxy_mw / r.published_mw - 1),
                    "selected_by_rule": key in got,
                    "selected_federal_calendar": key in got_fed,
                    "selected_without_day_filter": key in got_nf,
                    "proxy_daily_peak_rank": int(list(daily.index).index(r.date) + 1)
                    if r.date in set(daily.index)
                    else -1,
                }
            )
        pub_keys = {(r.date, r.hour_ending) for r in pub.itertuples()}
        pub_days = {r.date for r in pub.itertuples()}
        matched = len(pub_keys & set(got))
        days = len(pub_days & {k[0] for k in got})
        summary.append(
            {
                "year": year,
                "published_peaks": 5,
                "matched_day_and_hour": matched,
                "matched_day": days,
                "selected_not_published": "; ".join(
                    f"{d} HE{h}" for (d, h) in sorted(got) if (d, h) not in pub_keys
                ),
                "matched_day_and_hour_federal": len(pub_keys & got_fed),
                "matched_day_federal": len(pub_days & {k[0] for k in got_fed}),
                "dropped_incomplete_windows": ps.dropped_incomplete_windows,
            }
        )
    detail = pd.DataFrame(rows)
    summ = pd.DataFrame(summary)
    all_match = bool((summ["matched_day_and_hour"] == 5).all())
    summ.attrs["criterion"] = all_match
    detail.to_csv(OUT / "pjm_5cp_comparison.csv", index=False)
    summ.to_csv(OUT / "pjm_5cp_summary.csv", index=False)
    pd.Series(
        {
            "criterion": "reproduced days and hours match the published 5CP in every year",
            "years": len(YEARS),
            "peaks_matched": int(summ["matched_day_and_hour"].sum()),
            "peaks_published": 5 * len(YEARS),
            "days_matched": int(summ["matched_day"].sum()),
            "peaks_matched_federal_calendar": int(summ["matched_day_and_hour_federal"].sum()),
            "days_matched_federal_calendar": int(summ["matched_day_federal"].sum()),
            "median_abs_mw_difference_pct": float(detail["difference_pct"].abs().median()),
            "decision": "met" if all_match else "not met",
        }
    ).to_csv(OUT / "e36_decision.csv", header=["value"])
    print(detail.to_string(index=False))
    print(summ.to_string(index=False))


if __name__ == "__main__":
    main()
