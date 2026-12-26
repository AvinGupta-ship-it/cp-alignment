"""E25: emergency and near-emergency event catalog from ERCOT reserves (Component L).

Inputs: PRC by SCED run (DS-08, NP6-792-ER workbooks 2015 to 4 December 2025), real-time hub
prices (parent DS-07), conservation appeal days (parent DS-09), declared EEA events
(`specs/events/eea_declarations.csv`) and the minute load-shed series for February 2021 (DS-36).

Outputs (results/e25/): the episode catalog, its validation against declared events, an annual
summary, and the February 2021 load-shed series at hourly resolution.

Usage: python studies/txdc/e25_event_catalog.py
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd

from cpflex.emergency import catalog

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim" / "ercot"
OUT = ROOT / "results" / "e25"


def load_prc() -> pd.DataFrame:
    cache = INTERIM / "prc_sced.parquet"
    if cache.exists():
        return pd.read_parquet(cache)
    frames = []
    manifest = [json.loads(x) for x in (RAW / "MANIFEST.jsonl").read_text().splitlines()]
    paths = sorted(
        {r["path"] for r in manifest if "rt_reserves_np6_792/RTM_ORDC_REL_DPLY" in r["path"]}
    )
    for rel in paths:
        with zipfile.ZipFile(ROOT / rel) as zf:
            for name in zf.namelist():
                if name.lower().endswith(".xlsx"):
                    frames.append(catalog.read_prc_workbook(zf.read(name)))
        print(rel, sum(len(f) for f in frames))
    prc = pd.concat(frames, ignore_index=True).drop_duplicates("utc").sort_values("utc")
    INTERIM.mkdir(parents=True, exist_ok=True)
    prc.to_parquet(cache, index=False)
    return prc


def uri_load_shed() -> pd.DataFrame:
    path = RAW / "ercot/events/Available_Generation_and_Estimated_Load_without_Load_Shed_Data.xlsx"
    d = pd.read_excel(path, engine="calamine")
    shed = d.iloc[:, [6, 7]].dropna()
    shed.columns = ["local_time", "load_shed_mw"]
    shed["local_time"] = pd.to_datetime(shed["local_time"])
    shed["load_shed_mw"] = pd.to_numeric(shed["load_shed_mw"], errors="coerce")
    utc = shed["local_time"].dt.tz_localize("America/Chicago").dt.tz_convert("UTC")
    return pd.DataFrame({"utc": utc, "load_shed_mw": shed["load_shed_mw"].to_numpy()})


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    prc, removed = catalog.clean_prc(load_prc())
    ep = catalog.episodes(prc)
    prices = pd.read_parquet(INTERIM / "rt_hub_prices_15min.parquet")["HB_HUBAVG"]
    cons = pd.read_csv(ROOT / "specs/events/ercot_conservation_emergency.csv")
    cons_days = set(cons["date"])
    rows = []
    for _, e in ep.iterrows():
        w = prices[(prices.index >= e["start_utc"].floor("15min")) & (prices.index < e["end_utc"])]
        rows.append(
            {
                "hub_price_mean": float(w.mean()) if len(w) else float("nan"),
                "hub_price_max": float(w.max()) if len(w) else float("nan"),
                "conservation_or_eea_day": e["local_date"] in cons_days,
            }
        )
    ep = pd.concat([ep, pd.DataFrame(rows)], axis=1)
    ep.to_csv(OUT / "episodes.csv", index=False)

    decl = pd.read_csv(ROOT / "specs/events/eea_declarations.csv")
    val = []
    first, last = prc["utc"].min(), prc["utc"].max()
    for _, d in decl.iterrows():
        lo, hi = pd.Timestamp(d["first_local_date"]), pd.Timestamp(d["last_local_date"])
        covered = (
            lo.tz_localize("America/Chicago") >= first and hi.tz_localize("America/Chicago") <= last
        )
        lo_utc = lo.tz_localize("America/Chicago").tz_convert("UTC")
        hi_utc = (hi + pd.Timedelta(days=1)).tz_localize("America/Chicago").tz_convert("UTC")
        match = ep[(ep["end_utc"] > lo_utc) & (ep["start_utc"] < hi_utc)]
        val.append(
            {
                "first_local_date": d["first_local_date"],
                "declared_level": int(d["max_declared_level"]),
                "prc_coverage": covered,
                "episodes": len(match),
                "min_prc_mw": float(match["min_prc_mw"].min()) if len(match) else float("nan"),
                "implied_level": int(match["implied_level"].max()) if len(match) else None,
                "implied_ge_1": bool(len(match) and match["implied_level"].max() >= 1),
            }
        )
    pd.DataFrame(val).to_csv(OUT / "validation_declared.csv", index=False)

    ep["year"] = ep["local_date"].str[:4].astype(int)
    summary = ep.groupby("year").agg(
        episodes=("episode", "size"),
        hours_below_watch=("minutes_below_watch", lambda s: s.sum() / 60),
        hours_below_eea1=("minutes_below_eea1", lambda s: s.sum() / 60),
        episodes_reaching_eea=("implied_level", lambda s: int((s >= 1).sum())),
        deepest_implied_eea=("implied_level", "max"),
    )
    summary.to_csv(OUT / "annual_summary.csv")

    shed = uri_load_shed()
    hourly = shed.set_index("utc")["load_shed_mw"].resample("1h").mean()
    hourly = hourly[hourly.index <= hourly[hourly > 0].index.max()]
    hourly.to_frame("load_shed_mw_mean").to_csv(OUT / "uri_load_shed_hourly.csv")
    on = shed[shed["load_shed_mw"] > 0]
    print(
        f"removed PRC records {removed}; episodes {len(ep)}; "
        f"implied EEA {int((ep['implied_level'] >= 1).sum())}; "
        f"PRC {first} to {last}; Uri shed max {shed['load_shed_mw'].max():.0f} MW, "
        f"minutes with shed {len(on)}, energy {shed['load_shed_mw'].sum() / 60:,.0f} MWh"
    )
    print(pd.DataFrame(val).to_string(index=False))


if __name__ == "__main__":
    main()
