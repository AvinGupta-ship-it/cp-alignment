"""E21: multiple-systems estimate of census coverage from census version 0 capture histories.

The three sources differ sharply in which facilities they can capture (the emissions inventory
and ICIS-Air reach mainly large or major sources), so independence and single-interaction models
are reported side by side as a diagnostic; H9 is decided only on the size class where the sources
overlap enough to identify the models.

Usage: python studies/txdc/e21_mse.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from dcatlas import estimate

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ("tabs", "tceq_psei", "icis_air")


def main() -> None:
    fac = pd.read_parquet(ROOT / "data" / "interim" / "census" / "facilities_v0.parquet")
    cap = pd.DataFrame(
        {s: fac["sources"].str.split("+").apply(lambda v, s=s: s in v) for s in SOURCES}
    )
    counts = estimate.history_counts(cap)
    models = estimate.select(counts, SOURCES, n_boot=1000)
    rows = [
        {
            "interactions": ";".join("x".join(p) for p in m.interactions) or "none",
            "observed": m.observed,
            "unseen": m.unseen,
            "total": m.total,
            "aic": m.aic,
            "interval_low": m.interval[0],
            "interval_high": m.interval[1],
        }
        for m in models
    ]
    out = ROOT / "results" / "e21"
    out.mkdir(parents=True, exist_ok=True)
    counts.to_csv(out / "capture_histories_v0.csv", header=["facilities"])
    pd.DataFrame(rows).to_csv(out / "mse_v0.csv", index=False)
    print(counts.to_string())
    print(pd.DataFrame(rows).round(1).to_string(index=False))


if __name__ == "__main__":
    main()
