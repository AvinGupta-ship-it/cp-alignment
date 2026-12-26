"""E34: robustness of the H12 and H15 decisions to the modeling choices they rest on.

Each alternative changes one choice relative to the primary specification (EASIUR area release,
InMAP ground layer, EPA central pairing; Tier 2 ceiling emissions with a Tier 2 share drawn
from U(0.7, 1.0); native valuation; replay target PRC = 3,000 MW):

  stack_height   EASIUR 150 m stack and InMAP low-stack layer
  epa_low        EPA low pairing (PM low, ozone short-term)
  epa_high       EPA high pairing (PM high, ozone long-term)
  common_vsl     common VSL ($11.3 million, 2019 dollars) for every model
  all_ap42       every engine at AP-42 uncontrolled rates
  all_tier2      every engine at the Tier 2 ceiling
  target_2500    replay target PRC = 2,500 MW (the EEA1 trigger since November 2023)

H12a and H12b are recomputed exactly as in E27 (`e27_h12.py`); H15 with the E31 rule and
decision on the census-resample fleet with 400 Monte Carlo draws (E31 uses 2,000). H12c depends
only on EASIUR's seasonal ratios and is unchanged except under stack_height, where it is
recomputed. A decision is robust if it is unchanged under every alternative.

Usage: python studies/txdc/e34_ablations.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from cpflex.emergency import curve_cost, rule_curve
from cpflex.externality import models as m

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
OUT = ROOT / "results" / "e34"
DRAWS = 400
SEED = 20261226
MODELS = ("EASIUR", "InMAP-ISRM", "EPA-BPT-ICE")
POLLUTANTS = ("nox", "pm25", "so2", "voc")
PRIMARY = {"EASIUR": "Area", "InMAP-ISRM": "ground", "EPA-BPT-ICE": "central"}
ALTERNATIVES: dict[str, dict[str, Any]] = {
    "primary": {},
    "stack_height": {"variants": {"EASIUR": "P150", "InMAP-ISRM": "low"}},
    "epa_low": {"variants": {"EPA-BPT-ICE": "low"}},
    "epa_high": {"variants": {"EPA-BPT-ICE": "high"}},
    "common_vsl": {"valuation": "common_vsl"},
    "all_ap42": {"tech": 1},
    "all_tier2": {"tech": 0},
    "target_2500": {"target_cut_mw": 500.0},
}


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def damages(variants: dict[str, str], valuation: str) -> pd.DataFrame:
    d = pd.read_parquet(INTERIM / "e27_site_damages.parquet")
    d = d[d["valuation"] == valuation]
    keep = np.zeros(len(d), dtype=bool)
    for model, var in variants.items():
        keep |= ((d["model"] == model) & (d["variant"] == var)).to_numpy()
    return d[keep]


def per_ton(d: pd.DataFrame, sites: pd.Index) -> dict[str, dict[str, np.ndarray]]:
    d = d[d["scenario"] == "tier2_ceiling"]
    out: dict[str, dict[str, np.ndarray]] = {}
    for model in MODELS:
        g = d[d["model"] == model]
        out[model] = {}
        for season in m.SEASONS:
            s = (
                g[g["season"] == season]
                if season in set(g["season"])
                else g[g["season"] == "Annual"]
            )
            s = s.set_index("facility").reindex(sites)
            out[model][season] = s[[f"usd_per_t_{p}" for p in POLLUTANTS]].fillna(0.0).to_numpy()
    return out


def h15(
    rep: Any, md: dict[str, dict[str, np.ndarray]], n: int, opts: dict[str, Any]
) -> list[dict[str, Any]]:
    rng = np.random.default_rng(SEED)
    pool = rep.capacity_pool()
    ev = rep.event_intervals()
    req = np.maximum(ev["required_mw"].to_numpy() - opts.get("target_cut_mw", 0.0), 0.0)
    keep = req > 0
    ev, req = ev[keep], req[keep]
    ep_ids, ep_index = np.unique(ev["episode"].to_numpy(), return_inverse=True)
    dt, season = ev["dt_h"].to_numpy(), ev["season"].to_numpy()
    ef = {
        0: np.array([m.tier2_ceiling().g_per_kwh[p] for p in POLLUTANTS]),
        1: np.array([m.ap42_uncontrolled().g_per_kwh[p] for p in POLLUTANTS]),
    }
    rules = ("pro_rata", "damage_weighted")
    dmg = {mo: {r: np.zeros((DRAWS, len(ep_ids))) for r in rules} for mo in MODELS}
    for k in range(DRAWS):
        cap = rng.choice(rep.draw_capacities(pool, rng), size=n, replace=True)
        q = rng.uniform(0.7, 1.0)
        tech = (rng.random(n) > q).astype(int)
        if "tech" in opts:
            tech[:] = opts["tech"]
        cap = cap * (rng.random(n) < rng.uniform(0.90, 0.99))
        efs = np.vstack([ef[int(t)] for t in tech])
        for mo in MODELS:
            for se in m.SEASONS:
                mask = season == se
                if not mask.any():
                    continue
                d_site = (efs * md[mo][se]).sum(axis=1) / 1000.0
                for r in rules:
                    cost, _ = curve_cost(req[mask], rule_curve(r, cap, d_site, tech))
                    dmg[mo][r][k] += np.bincount(
                        ep_index[mask], weights=cost * dt[mask], minlength=len(ep_ids)
                    )
    rows = []
    for mo in MODELS:
        pr, dw = dmg[mo]["pro_rata"], dmg[mo]["damage_weighted"]
        with np.errstate(invalid="ignore", divide="ignore"):
            red = np.where(pr > 0, 1.0 - dw / pr, np.nan)
        share = np.nanmean(red >= 0.30, axis=1)
        lo, hi = np.percentile(share, [5, 95])
        rows.append(
            {
                "model": mo,
                "episodes": len(ep_ids),
                "h15_median_reduction": float(np.nanmedian(red)),
                "h15_share_p05": float(lo),
                "h15_share_p95": float(hi),
                "h15_decision": "supported"
                if lo >= 0.8
                else ("not supported" if hi < 0.8 else "undetermined"),
            }
        )
    return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rep, h12 = _load("e26_e31_replay"), _load("e27_h12")
    cpi = m.read_cpi(ROOT / "data/raw/macro/fred_cpiaucns.csv")
    sites = pd.read_parquet(INTERIM / "e27_site_damages.parquet")[["facility"]].drop_duplicates()
    site_index = pd.Index(sorted(sites["facility"]))
    rows = []
    for name, opts in ALTERNATIVES.items():
        variants = {**PRIMARY, **opts.get("variants", {})}
        d = damages(variants, opts.get("valuation", "native"))
        scenario = "ap42_uncontrolled" if opts.get("tech") == 1 else "tier2_ceiling"
        per_mwh = d[d["scenario"] == scenario][
            ["facility", "ozone_area", "model", "season", "usd_per_mwh"]
        ]
        tables = h12.damages_by_season(per_mwh)
        a = h12.part_a(tables).set_index("model")
        b, _ = h12.part_b(tables, cpi)
        b = b.set_index("model")
        out = h15(rep, per_ton(d, site_index), len(site_index), opts)
        for r in out:
            mo = r["model"]
            rows.append(
                {
                    "alternative": name,
                    **r,
                    "h12a_max_ratio_to_voll": float(a.loc[mo, "max_ratio_to_voll"]),
                    "h12b_share_damage_gt_price": float(
                        b.loc[mo, "share_site_intervals_damage_gt_price"]
                    ),
                    "median_damage_usd_per_mwh": float(b.loc[mo, "median_damage"]),
                }
            )
        print(name, "done")
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "ablations.csv", index=False)
    # decisions per alternative, aggregated across models as in E27 and E31
    dec = []
    for name, g in df.groupby("alternative", sort=False):
        b = g["h12b_share_damage_gt_price"]
        dec.append(
            {
                "alternative": name,
                "H12a": "supported"
                if (g["h12a_max_ratio_to_voll"] < 0.1).all()
                else "not supported",
                "H12b": "supported"
                if (b >= 0.5).all()
                else ("not supported" if (b < 0.5).all() else "models disagree"),
                **{f"H15 {mo}": d for mo, d in zip(g["model"], g["h15_decision"], strict=True)},
            }
        )
    dec_df = pd.DataFrame(dec)
    robust = {
        c: bool((dec_df[c] == dec_df[c].iloc[0]).all())
        for c in dec_df.columns
        if c != "alternative"
    }
    dec_df.to_csv(OUT / "decisions_by_alternative.csv", index=False)
    pd.Series(robust).to_csv(OUT / "robustness.csv", header=["robust"])
    print(df.round(3).to_string(index=False))
    print(dec_df.to_string(index=False))
    print(pd.Series(robust).to_string())


if __name__ == "__main__":
    main()
