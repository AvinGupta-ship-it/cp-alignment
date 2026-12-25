"""Validation of the Thad Hill resource mapping (Component O, validation level 20).

Monthly net generation of EIA plant 55172 (EIA-923) is compared with energy integrated from the
60-day SCED telemetered net output of the BOSQUESW resources for full calendar months. Daily
energy is the mean output over the day's SCED runs times the hours in the day.

Usage: python studies/txdc/e29_reconcile.py YEAR MONTH [YEAR MONTH ...]
"""

from __future__ import annotations

import calendar
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from cpflex.data import sced60

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "e29"
PREFIX = "BOSQUESW"


def month_energy(listing: pd.DataFrame, year: int, month: int, s: requests.Session) -> pd.DataFrame:
    by_day = listing.drop_duplicates("operating_day", keep="last").set_index("operating_day")
    rows = []
    for day in range(1, calendar.monthrange(year, month)[1] + 1):
        d = date(year, month, day)
        out = sced60.resource_output(sced60.download(by_day.loc[d, "doc_id"], s), prefix=PREFIX)
        total = out.groupby("sced_time")["net_output_mw"].sum()
        hours = len(set(out["sced_time"].dt.floor("h"))) + int((out["repeated_hour"] == "Y").any())
        rows.append(
            {
                "day": d,
                "mean_mw": float(total.mean()),
                "hours": hours,
                "energy_mwh": float(total.mean()) * hours,
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    args = [int(a) for a in sys.argv[1:]]
    months = list(zip(args[0::2], args[1::2], strict=True))
    s = requests.Session()
    s.headers["User-Agent"] = (
        "cp-alignment research (https://github.com/AvinGupta-ship-it/cp-alignment)"
    )
    listing = sced60.parse_listing(s.get(sced60.LIST_URL, timeout=120).text)
    eia = pd.read_csv(RESULTS / "eia923_thad_hill_monthly.csv")
    rows = []
    for y, m in months:
        daily = month_energy(listing, y, m, s)
        daily.to_csv(RESULTS / f"sced_daily_energy_{y}_{m:02d}.csv", index=False)
        sced_mwh = float(daily["energy_mwh"].sum())
        eia_mwh = float(
            eia.loc[(eia["year"] == y) & (eia["month"] == m), "net_generation_mwh"].iloc[0]
        )
        rows.append(
            {
                "year": y,
                "month": m,
                "sced_mwh": sced_mwh,
                "eia923_mwh": eia_mwh,
                "relative_difference": (sced_mwh - eia_mwh) / eia_mwh,
            }
        )
        print(rows[-1])
    out = RESULTS / "eia923_reconciliation.csv"
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main()
