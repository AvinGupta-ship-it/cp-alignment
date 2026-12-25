"""E27 (part 2): H12 — damages per MWh of backup generation against VOLL and real-time prices.

(a) Load-shed hours: every minute of the February 2021 load-shed directive, where any backup
    deployment reduces firm load shed one for one because the directive exceeded any plausible
    fleet; D/VOLL with the PUCT's VOLL of $35,000/MWh (Project No. 55837).
(b) Pre-EEA2 conditions: SCED intervals from 2015 to 4 December 2025 with PRC below 3,000 MW and
    at or above the EEA2 trigger in force; share of site-intervals in which D exceeds the
    real-time hub average price (deflated to 2024 dollars).
(c) Seasonality: summer to winter ratio of EASIUR damages for sites in the three ozone
    nonattainment areas (the only model in the ensemble resolving season).

Damages are per MWh of engine output under the Tier 2 ceiling, in 2024 dollars, by model with
native valuation (primary) and a common VSL (sensitivity).

Usage: python studies/txdc/e27_h12.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.emergency import catalog
from cpflex.externality import models as m

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "results" / "e27"
VOLL = 35000.0
DOLLAR_YEAR = 2024


def site_damages(valuation: str) -> pd.DataFrame:
    d = pd.read_parquet(INTERIM / "e27_site_damages.parquet")
    d = d[(d["scenario"] == "tier2_ceiling") & (d["valuation"] == valuation)]
    keep = (
        ((d["model"] == "EASIUR") & (d["variant"] == "Area"))
        | ((d["model"] == "InMAP-ISRM") & (d["variant"] == "ground"))
        | ((d["model"] == "EPA-BPT-ICE") & (d["variant"] == "central"))
    )
    return d[keep][["facility", "ozone_area", "model", "season", "usd_per_mwh"]]


def damages_by_season(dmg: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """For each model, a facility x season table (annual models repeat the annual value)."""
    out = {}
    for model, g in dmg.groupby("model"):
        t = g.pivot_table(index="facility", columns="season", values="usd_per_mwh")
        for s in m.SEASONS:
            if s not in t.columns:
                t[s] = t["Annual"]
        out[str(model)] = t
    return out


def part_a(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for model, t in tables.items():
        winter = t["Winter"]
        rows.append(
            {
                "model": model,
                "season_used": "Winter",
                "max_usd_per_mwh": float(winter.max()),
                "max_ratio_to_voll": float(winter.max() / VOLL),
                "share_sites_ratio_lt_0p1": float((winter / VOLL < 0.1).mean()),
                "break_even_voll_for_0p1": float(winter.max() / 0.1),
            }
        )
    return pd.DataFrame(rows)


def part_b(tables: dict[str, pd.DataFrame], cpi: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame]:
    prc, _ = catalog.clean_prc(pd.read_parquet(INTERIM / "ercot/prc_sced.parquet"))
    local = prc["utc"].dt.tz_convert("America/Chicago")
    eea2 = np.array([catalog.thresholds_on(d).eea2 for d in local.dt.date])
    pre = prc[(prc["prc_mw"] < catalog.WATCH_MW) & (prc["prc_mw"] >= eea2)].copy()
    pre["local"] = local[pre.index]
    prices = pd.read_parquet(INTERIM / "ercot/rt_hub_prices_15min.parquet")["HB_HUBAVG"]
    pre["price"] = prices.reindex(pre["utc"].dt.floor("15min")).to_numpy()
    pre = pre.dropna(subset=["price"])
    years = pre["local"].dt.year
    pre["price_2024"] = pre["price"] * years.map(lambda y: cpi.loc[DOLLAR_YEAR] / cpi.loc[y])
    pre["season"] = pre["local"].dt.month.map(m.season_of)
    rows, by_year = [], []
    for model, t in tables.items():
        exceed = 0.0
        total = 0.0
        for season, g in pre.groupby("season"):
            d = t[season].to_numpy()
            # Count site-intervals with damage above price.
            p = np.sort(g["price_2024"].to_numpy())
            exceed += float(np.searchsorted(p, d, side="left").sum())
            total += float(len(p) * len(d))
        share = exceed / total
        rows.append(
            {
                "model": model,
                "intervals": len(pre),
                "sites": t.shape[0],
                "share_site_intervals_damage_gt_price": share,
                "median_price_2024": float(pre["price_2024"].median()),
                "median_damage": float(np.median(t[list(m.SEASONS)].to_numpy())),
            }
        )
        for y, g in pre.groupby(pre["local"].dt.year):
            d_all = []
            for season, gs in g.groupby("season"):
                d = t[season].to_numpy()
                p = gs["price_2024"].to_numpy()
                d_all.append((d[None, :] > p[:, None]).mean() * len(p))
            by_year.append(
                {
                    "model": model,
                    "year": int(y),
                    "intervals": len(g),
                    "share_damage_gt_price": float(sum(d_all) / len(g)),
                }
            )
    return pd.DataFrame(rows), pd.DataFrame(by_year)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    cpi = m.read_cpi(RAW / "macro/fred_cpiaucns.csv")
    results = {}
    for valuation in ("native", "common_vsl"):
        tables = damages_by_season(site_damages(valuation))
        a = part_a(tables)
        b, by_year = part_b(tables, cpi)
        a.to_csv(OUT / f"h12a_{valuation}.csv", index=False)
        b.to_csv(OUT / f"h12b_{valuation}.csv", index=False)
        by_year.to_csv(OUT / f"h12b_by_year_{valuation}.csv", index=False)
        results[valuation] = (a, b)
        print(valuation)
        print(a.to_string(index=False))
        print(b.to_string(index=False))
    seasonal = pd.read_csv(OUT / "easiur_seasonal_by_site.csv")
    na = seasonal[seasonal["ozone_area"].notna()]
    c = {
        "sites_in_nonattainment_areas": len(na),
        "median_summer_to_winter": float(na["summer_to_winter"].median()),
        "max_summer_to_winter": float(na["summer_to_winter"].max()),
        "share_ge_1p5": float((na["summer_to_winter"] >= 1.5).mean()),
    }
    a, b = results["native"]
    decision = pd.DataFrame(
        [
            {
                "part": "a",
                "criterion": "D/VOLL < 0.1 for every model and site in load-shed hours",
                "value": float(a["max_ratio_to_voll"].max()),
                "decision": "supported"
                if (a["max_ratio_to_voll"] < 0.1).all()
                else "not supported",
            },
            {
                "part": "b",
                "criterion": "D > real-time price in >= 50% of pre-EEA2 site-intervals",
                "value": ";".join(
                    f"{r.model}={r.share_site_intervals_damage_gt_price:.3f}"
                    for r in b.itertuples()
                ),
                "decision": "supported"
                if (b["share_site_intervals_damage_gt_price"] >= 0.5).all()
                else (
                    "not supported"
                    if (b["share_site_intervals_damage_gt_price"] < 0.5).all()
                    else "models disagree"
                ),
            },
            {
                "part": "c",
                "criterion": "summer D >= 1.5 x winter D in nonattainment areas (EASIUR only)",
                "value": c["median_summer_to_winter"],
                "decision": "supported" if c["share_ge_1p5"] == 1.0 else "not supported",
            },
        ]
    )
    decision.to_csv(OUT / "h12_decision.csv", index=False)
    print(pd.Series(c).to_string())
    print(decision.to_string(index=False))


if __name__ == "__main__":
    main()
