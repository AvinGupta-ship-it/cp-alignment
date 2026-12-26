"""E21 (decision): H9 — known-population recall and coverage of the census, version 1.

Census version 1 adds TCEQ Title V data center permits (E22) to version 0 as a fourth source:
permits linked to a census facility within 400 m add the source to that facility; unlinked
permits are added as new facilities. Recall on the known population K (13 distinct CyrusOne
Texas pages, register PR-11) is place-level, as in `known_population.py`, with Clopper-Pearson
95 % intervals. The multiple-systems estimate uses log-linear models with up to one two-way
interaction; the model with the lowest AIC gives the unseen fraction and its bootstrap
interval.

Decision (EXTENSION_MANUAL.md, H9): supported if union recall >= 0.95, at least two sources
have recall >= 0.8, and the unseen fraction is <= 0.10 with an upper 95 % bound <= 0.20.
Refuted if union recall < 0.90 or the upper bound of the unseen fraction exceeds 0.30, in which
case the census is released as a documented partial inventory.

Usage: python studies/txdc/e21_h9.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from scipy.stats import beta

from dcatlas import estimate

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim" / "census"
OUT = ROOT / "results" / "e21"
SOURCES = ("tabs", "tceq_psei", "icis_air", "tceq_title_v")
SAT2_4 = {"san-antonio-sat2-sat3", "san-antonio-sat2-sat4", "san-antonio-tx-sat4"}


def clopper_pearson(k: int, n: int) -> tuple[float, float]:
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return lo, hi


def census_v1() -> pd.DataFrame:
    fac = pd.read_parquet(INTERIM / "facilities_v0.parquet").copy()
    tv = pd.read_csv(ROOT / "results/e22/title_v_data_centers.csv")
    fac["sources"] = fac["sources"].astype(str)
    new = []
    for r in tv.itertuples():
        if pd.notna(r.census_facility):
            i = int(r.census_facility)
            fac.loc[i, "sources"] = fac.loc[i, "sources"] + "+tceq_title_v"
        else:
            new.append(
                {
                    "records": 1,
                    "sources": "tceq_title_v",
                    "company": False,
                    "county_geoid": None,
                    "ozone_area": None,
                    "lat": r.lat,
                    "lon": r.lon,
                    "name": r.site_name,
                }
            )
    out = pd.concat([fac, pd.DataFrame(new)], ignore_index=True)
    out.to_parquet(INTERIM / "facilities_v1.parquet", index=False)
    return out


def main() -> None:
    fac = census_v1()
    cap = pd.DataFrame(
        {s: fac["sources"].str.split("+").apply(lambda v, s=s: s in v) for s in SOURCES}
    )
    counts = estimate.history_counts(cap)
    models = estimate.select(counts, SOURCES, n_boot=2000)
    rows = [
        {
            "interactions": ";".join("x".join(p) for p in mdl.interactions) or "none",
            "observed": mdl.observed,
            "total": mdl.total,
            "unseen_fraction": mdl.unseen / mdl.total,
            "unseen_fraction_hi95": 1.0 - mdl.observed / mdl.interval[1],
            "aic": mdl.aic,
            "interval_low": mdl.interval[0],
            "interval_high": mdl.interval[1],
        }
        for mdl in models
    ]
    mse = pd.DataFrame(rows).sort_values("aic")
    mse.to_csv(OUT / "mse_v1.csv", index=False)

    kp = pd.read_csv(OUT / "known_population_place_level.csv")
    tv = pd.read_csv(ROOT / "results/e22/title_v_data_centers.csv")
    # Title V statements of basis name CyrusOne as owner of SAT1 and SAT2-SAT4 (E22).
    named = set(tv.loc[tv["owner_stated"] == "CyrusOne", "site_name"])
    kp["tceq_title_v"] = False
    if "SAT1" in named:
        kp.loc[kp["slug"] == "san-antonio-texas-sat1", "tceq_title_v"] = True
    if "SAT2 SAT3 SAT4" in named:
        kp.loc[kp["slug"].isin(SAT2_4), "tceq_title_v"] = True
    kp["any_source"] = kp[list(SOURCES)].any(axis=1)
    n = len(kp)
    rec = []
    for s in (*SOURCES, "any_source"):
        k = int(kp[s].sum())
        lo, hi = clopper_pearson(k, n)
        rec.append({"source": s, "found": k, "known": n, "recall": k / n, "lo95": lo, "hi95": hi})
    recall = pd.DataFrame(rec)
    recall.to_csv(OUT / "recall_v1.csv", index=False)
    kp.to_csv(OUT / "known_population_place_level_v1.csv", index=False)

    best = mse.iloc[0]
    union = float(recall.loc[recall["source"] == "any_source", "recall"].iloc[0])
    strong = int((recall[recall["source"].isin(SOURCES)]["recall"] >= 0.8).sum())
    supported = (
        union >= 0.95
        and strong >= 2
        and best["unseen_fraction"] <= 0.10
        and best["unseen_fraction_hi95"] <= 0.20
    )
    refuted = union < 0.90 or best["unseen_fraction_hi95"] > 0.30
    decision = "supported" if supported else ("refuted" if refuted else "not supported")
    pd.Series(
        {
            "union_recall": union,
            "sources_with_recall_ge_0p8": strong,
            "best_model": best["interactions"],
            "unseen_fraction": best["unseen_fraction"],
            "unseen_fraction_hi95": best["unseen_fraction_hi95"],
            "facilities_v1": len(fac),
            "decision": decision,
            "consequence": "documented partial inventory" if refuted else "census",
        }
    ).to_csv(OUT / "h9_decision.csv", header=["value"])
    print(recall.to_string(index=False))
    print(mse.head(5).to_string(index=False))
    print(decision)


if __name__ == "__main__":
    main()
