"""E26 and E31: fleet deployment replay and deployment-rule comparison (H15).

Events. Every catalog episode (E25) with the pre-EEA target of restoring PRC to 3,000 MW: the
required reduction in each SCED interval is R_t = max(0, 3,000 MW - PRC_t). February 2021 is
replayed separately against the minute load-shed directive, with fuel limits (manual,
Component L: not pooled).

Fleet. The 203 located census facilities. In each Monte Carlo draw every site receives a backup
capacity resampled from public-record site capacities (CyrusOne published generator fleets and
IT capacities times an engine ratio of 1.0-1.5; TCEQ Title V data center generator counts times
a unit rating drawn above the permit's power-rating floor, E22), an engine class (Tier 2 with
probability q ~ U(0.7, 1.0), otherwise pre-Tier 2 AP-42 factors), availability (each site
available with probability p ~ U(0.90, 0.99)) and stored fuel of 12-48 hours (ERCOT survey
range, LL-37). These are envelopes, not facility data. Fleet totals are also rescaled to fixed
totals (2, 5, 10, 20 and 71 GW; 71 GW is the planned diesel backup in ERCOT's December 2026
report, LL-34) on the same sites.

Rules. Pro rata, damage-weighted (P14) and cleanest technology first, at equal served MW.
Damages per MWh by site from E27 (native valuation, 2024 dollars), by model and season.

Decision (H15). For each draw, the share of episodes in which damage-weighted deployment
reduces damages by at least 30 % relative to pro rata; supported if the 5th percentile of that
share across draws is at least 0.8, not supported if the 95th percentile is below 0.8, and
undetermined otherwise. Models are decided separately.

Usage: python studies/txdc/e26_e31_replay.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.emergency import catalog, curve_cost, replay_with_fuel, rule_curve
from cpflex.externality import models as m

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
OUT26 = ROOT / "results" / "e26"
OUT31 = ROOT / "results" / "e31"
DRAWS = 2000
URI_DRAWS = 500
SEED = 20261225
TOTALS_GW = (2.0, 5.0, 10.0, 20.0, 71.0)
RULES = ("pro_rata", "damage_weighted", "cleanest_technology_first")
MODELS = ("EASIUR", "InMAP-ISRM", "EPA-BPT-ICE")
POLLUTANTS = ("nox", "pm25", "so2", "voc")


def capacity_pool() -> list[tuple[str, float]]:
    """Public-record site entries: published generator MW, IT MW, or Title V generator counts.

    The CyrusOne SAT2-SAT4 campus appears in both sources; its Title V record is skipped.
    """
    cy = pd.read_parquet(INTERIM / "census/cyrusone_texas_facilities.parquet")
    cy = cy.drop_duplicates(["it_capacity_mw", "technical_space_sqft", "specifications"])
    pool: list[tuple[str, float]] = []
    for _, r in cy.iterrows():
        if pd.notna(r["generator_count"]) and pd.notna(r["generator_rating_kw"]):
            pool.append(
                ("mw", float(r["generator_count"]) * float(r["generator_rating_kw"]) / 1000)
            )
        elif pd.notna(r["it_capacity_mw"]):
            pool.append(("it_mw", float(r["it_capacity_mw"])))
    tv = pd.read_csv(ROOT / "results/e22/title_v_data_centers.csv")
    for _, r in tv.iterrows():
        if str(r["owner_stated"]) == "CyrusOne" or pd.isna(r["generators"]):
            continue
        pool.append((f"units@{float(r['rating_floor_kw'])}", float(r["generators"])))
    return pool


def draw_capacities(pool: list[tuple[str, float]], rng: np.random.Generator) -> np.ndarray:
    """One draw of the pool's backup capacities (MW) under the stated envelopes.

    Title V generator counts carry the permit's power-rating floor; each unit's rating is drawn
    between the floor and the next breakpoint (2,237 kW), or between 2,237 and 3,500 kW for
    units above the top breakpoint.
    """
    out = []
    for kind, v in pool:
        if kind == "mw":
            out.append(v)
        elif kind == "it_mw":
            out.append(v * rng.uniform(1.0, 1.5))
        else:
            floor = float(kind.split("@")[1]) / 1000.0
            top = 3.5 if floor >= 2.237 else 2.237
            out.append(v * rng.uniform(floor, top))
    return np.array(out)


def site_table() -> tuple[pd.DataFrame, dict[str, dict[str, np.ndarray]]]:
    """Per model and season, $/t by pollutant for each site (native valuation, 2024 USD)."""
    d = pd.read_parquet(INTERIM / "e27_site_damages.parquet")
    d = d[(d["valuation"] == "native") & (d["scenario"] == "tier2_ceiling")]
    keep = (
        ((d["model"] == "EASIUR") & (d["variant"] == "Area"))
        | ((d["model"] == "InMAP-ISRM") & (d["variant"] == "ground"))
        | ((d["model"] == "EPA-BPT-ICE") & (d["variant"] == "central"))
    )
    d = d[keep]
    sites = d[["facility"]].drop_duplicates().sort_values("facility").reset_index(drop=True)
    md: dict[str, dict[str, np.ndarray]] = {}
    for model in MODELS:
        g = d[d["model"] == model]
        md[model] = {}
        for season in m.SEASONS:
            s = (
                g[g["season"] == season]
                if season in set(g["season"])
                else g[g["season"] == "Annual"]
            )
            s = s.set_index("facility").reindex(sites["facility"])
            md[model][season] = s[[f"usd_per_t_{p}" for p in POLLUTANTS]].fillna(0.0).to_numpy()
    return sites, md


def event_intervals() -> pd.DataFrame:
    prc, _ = catalog.clean_prc(pd.read_parquet(INTERIM / "ercot/prc_sced.parquet"))
    prc = prc.sort_values("utc").reset_index(drop=True)
    dt = prc["utc"].diff().shift(-1).dt.total_seconds().div(3600).clip(upper=5 / 60).fillna(5 / 60)
    prc["dt_h"] = dt
    ep = pd.read_csv(ROOT / "results/e25/episodes.csv", parse_dates=["start_utc", "end_utc"])
    rows = []
    for _, e in ep.iterrows():
        w = prc[(prc["utc"] >= e["start_utc"]) & (prc["utc"] < e["end_utc"])]
        w = w[w["prc_mw"] < catalog.WATCH_MW]
        if w.empty:
            continue
        month = e["start_utc"].tz_convert("America/Chicago").month
        rows.append(
            pd.DataFrame(
                {
                    "episode": int(e["episode"]),
                    "season": m.season_of(month),
                    "required_mw": catalog.WATCH_MW - w["prc_mw"].to_numpy(),
                    "dt_h": w["dt_h"].to_numpy(),
                }
            )
        )
    return pd.concat(rows, ignore_index=True)


def uri_profile() -> tuple[np.ndarray, np.ndarray]:
    name = "Available_Generation_and_Estimated_Load_without_Load_Shed_Data.xlsx"
    path = ROOT / "data/raw/ercot/events" / name
    d = pd.read_excel(path, engine="calamine").iloc[:, [6, 7]].dropna()
    d.columns = ["t", "mw"]
    s = pd.Series(pd.to_numeric(d["mw"], errors="coerce").to_numpy(), index=pd.to_datetime(d["t"]))
    s = s.resample("5min").mean().fillna(0.0)
    s = s.loc[s[s > 0].index.min() : s[s > 0].index.max()]
    return s.to_numpy(), np.full(len(s), 5 / 60)


def main() -> None:
    OUT26.mkdir(parents=True, exist_ok=True)
    OUT31.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    pool = capacity_pool()
    pd.DataFrame(pool, columns=["kind", "value"]).to_csv(OUT26 / "capacity_pool.csv", index=False)
    sites, md = site_table()
    n = len(sites)
    ef = {
        0: np.array([m.tier2_ceiling().g_per_kwh[p] for p in POLLUTANTS]),
        1: np.array([m.ap42_uncontrolled().g_per_kwh[p] for p in POLLUTANTS]),
    }
    ev = event_intervals()
    episodes = ev["episode"].to_numpy()
    ep_ids, ep_index = np.unique(episodes, return_inverse=True)
    req = ev["required_mw"].to_numpy()
    dt = ev["dt_h"].to_numpy()
    season = ev["season"].to_numpy()
    energy_req = np.bincount(ep_index, weights=req * dt)
    peak_req = np.zeros(len(ep_ids))
    np.maximum.at(peak_req, ep_index, req)

    scen = ["census", *[f"{k:g}GW" for k in TOTALS_GW]]
    # damages[scenario][model][rule] -> draws x episodes
    dmg = {
        s: {mo: {r: np.zeros((DRAWS, len(ep_ids))) for r in RULES} for mo in MODELS} for s in scen
    }
    covered = {s: np.zeros((DRAWS, len(ep_ids))) for s in scen}
    fleet_total = np.zeros(DRAWS)
    params = []
    for k in range(DRAWS):
        cap = rng.choice(draw_capacities(pool, rng), size=n, replace=True)
        q = rng.uniform(0.7, 1.0)
        tech = (rng.random(n) > q).astype(int)
        p = rng.uniform(0.90, 0.99)
        avail = rng.random(n) < p
        cap = cap * avail
        fleet_total[k] = cap.sum()
        params.append({"draw": k, "tier2_share": q, "availability": p, "fleet_mw": cap.sum()})
        efs = np.vstack([ef[int(t)] for t in tech])  # sites x pollutants, kg/MWh
        for s in scen:
            scale = 1.0 if s == "census" else float(s[:-2]) * 1000.0 / cap.sum()
            c = cap * scale
            covered[s][k] = peak_req <= c.sum()
            for mo in MODELS:
                for se in m.SEASONS:
                    mask = season == se
                    if not mask.any():
                        continue
                    d_site = (efs * md[mo][se]).sum(axis=1) / 1000.0
                    for r in RULES:
                        cost, _ = curve_cost(req[mask], rule_curve(r, c, d_site, tech))
                        dmg[s][mo][r][k] += np.bincount(
                            ep_index[mask], weights=cost * dt[mask], minlength=len(ep_ids)
                        )
    pd.DataFrame(params).to_csv(OUT26 / "draw_parameters.csv", index=False)

    rows_e26, rows_dec, rows_ev = [], [], []
    for s in scen:
        rows_e26.append(
            {
                "fleet": s,
                "episodes": len(ep_ids),
                "median_fleet_mw": float(np.median(fleet_total))
                if s == "census"
                else float(s[:-2]) * 1000,
                "share_episodes_peak_covered_mean": float(covered[s].mean()),
                "required_mwh_total": float(energy_req.sum()),
            }
        )
        for mo in MODELS:
            pr = dmg[s][mo]["pro_rata"]
            dw = dmg[s][mo]["damage_weighted"]
            ct = dmg[s][mo]["cleanest_technology_first"]
            with np.errstate(invalid="ignore", divide="ignore"):
                red = np.where(pr > 0, 1.0 - dw / pr, np.nan)
                red_ct = np.where(pr > 0, 1.0 - ct / pr, np.nan)
            share = np.nanmean(red >= 0.30, axis=1)
            lo, hi = np.percentile(share, [5, 95])
            decision = (
                "supported" if lo >= 0.8 else ("not supported" if hi < 0.8 else "undetermined")
            )
            rows_dec.append(
                {
                    "fleet": s,
                    "model": mo,
                    "median_reduction": float(np.nanmedian(red)),
                    "median_reduction_cleanest_tech": float(np.nanmedian(red_ct)),
                    "share_events_ge_30pct_median": float(np.median(share)),
                    "share_p05": float(lo),
                    "share_p95": float(hi),
                    "total_damages_pro_rata_musd_median": float(np.median(pr.sum(axis=1)) / 1e6),
                    "total_damages_damage_weighted_musd_median": float(
                        np.median(dw.sum(axis=1)) / 1e6
                    ),
                    "decision": decision,
                }
            )
            if s == "census":
                rows_ev.append(
                    pd.DataFrame(
                        {
                            "episode": ep_ids,
                            "model": mo,
                            "required_mwh": energy_req,
                            "peak_required_mw": peak_req,
                            "damages_pro_rata_usd_mean": pr.mean(axis=0),
                            "damages_damage_weighted_usd_mean": dw.mean(axis=0),
                            "damages_cleanest_tech_usd_mean": ct.mean(axis=0),
                            "reduction_median": np.nanmedian(red, axis=0),
                        }
                    )
                )
    pd.DataFrame(rows_e26).to_csv(OUT26 / "episode_replay_summary.csv", index=False)
    pd.concat(rows_ev).to_csv(OUT31 / "episode_damages_census_fleet.csv", index=False)
    dec = pd.DataFrame(rows_dec)
    dec.to_csv(OUT31 / "h15_decision.csv", index=False)
    print(pd.DataFrame(rows_e26).to_string(index=False))
    print(dec.to_string(index=False))

    # February 2021: fuel-limited replay against the load-shed directive (Winter damages).
    shed, sdt = uri_profile()
    uri_rows = []
    for k in range(URI_DRAWS):
        cap = rng.choice(draw_capacities(pool, rng), size=n, replace=True)
        q = rng.uniform(0.7, 1.0)
        tech = (rng.random(n) > q).astype(int)
        cap = cap * (rng.random(n) < rng.uniform(0.90, 0.99))
        fuel = rng.uniform(12.0, 48.0, size=n)
        efs = np.vstack([ef[int(t)] for t in tech])
        for s in ("census", "20GW", "71GW"):
            c = cap if s == "census" else cap * float(s[:-2]) * 1000.0 / cap.sum()
            for mo in MODELS:
                d_site = (efs * md[mo]["Winter"]).sum(axis=1) / 1000.0
                for r in RULES:
                    rep = replay_with_fuel(shed, sdt, c, d_site, fuel, r, tech)
                    uri_rows.append(
                        {
                            "draw": k,
                            "fleet": s,
                            "model": mo,
                            "rule": r,
                            "fleet_mw": float(c.sum()),
                            "avoided_shed_mwh": rep.served_mwh,
                            "remaining_shed_mwh": rep.unserved_mwh,
                            "damages_usd": rep.damages_usd,
                        }
                    )
    uri = pd.DataFrame(uri_rows)
    uri.to_parquet(INTERIM / "e26_uri_draws.parquet", index=False)
    g = uri.groupby(["fleet", "model", "rule"])
    summ = g.agg(
        fleet_mw=("fleet_mw", "median"),
        avoided_shed_mwh_mean=("avoided_shed_mwh", "mean"),
        avoided_shed_mwh_se=("avoided_shed_mwh", lambda x: x.std(ddof=1) / np.sqrt(len(x))),
        damages_musd_mean=("damages_usd", lambda x: x.mean() / 1e6),
    ).reset_index()
    summ["damages_per_avoided_mwh"] = (
        summ["damages_musd_mean"] * 1e6 / summ["avoided_shed_mwh_mean"]
    )
    summ["shed_mwh_total"] = float((shed * sdt).sum())
    summ.to_csv(OUT26 / "uri_replay_summary.csv", index=False)
    print(summ.to_string(index=False))


if __name__ == "__main__":
    main()
