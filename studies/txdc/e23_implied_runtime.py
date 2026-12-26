"""E23: engine output implied by reported emissions at inventoried data center sites.

For each TCEQ point-source emissions inventory record at a data center candidate site
(2010-2023), the NOx reported is converted to the engine output that would emit it at the
Tier 2 ceiling (6.23 kg NOx per MWh) and at AP-42 uncontrolled rates (14.6 kg/MWh), which
bracket the output; where the site holds a Title V permit with a generator count and rating
floor (E22; matched within 400 m or by site name), the bracket is also expressed as
full-load hours of the permitted fleet. This is a plausibility check on run hours against the
100-hour limit on non-emergency operation
(40 CFR 63.6640(f)); it does not establish how any engine was operated.

Usage: python studies/txdc/e23_implied_runtime.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cpflex.externality import models as m
from dcatlas import link

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "e23"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ps = pd.read_parquet(ROOT / "data/interim/census/tceq_psei_candidates.parquet")
    tv_all = pd.read_csv(ROOT / "results/e22/title_v_data_centers.csv")
    tv = tv_all.dropna(subset=["lat", "lon"])
    by_name = {
        str(n).strip().upper(): c
        for n, c in zip(tv_all["site_name"], tv_all["backup_mw_floor"], strict=True)
    }
    hi = m.tier2_ceiling().g_per_kwh["nox"]
    lo = m.ap42_uncontrolled().g_per_kwh["nox"]
    rows = []
    for r in ps.itertuples():
        if not np.isfinite(r.nox_tpy):
            continue
        nox_t = float(r.nox_tpy) * 0.90718474  # short tons per year to metric tons
        mwh_hi, mwh_lo = nox_t * 1000 / hi, nox_t * 1000 / lo
        cap = np.nan
        if len(tv):
            d = link.haversine_m(
                tv["lat"].to_numpy(), tv["lon"].to_numpy(), float(r.latitude), float(r.longitude)
            )
            i = int(np.argmin(d))
            if d[i] <= 400 and np.isfinite(tv["backup_mw_floor"].iloc[i]):
                cap = float(tv["backup_mw_floor"].iloc[i])
        if not np.isfinite(cap):
            cap = float(by_name.get(str(r.site).strip().upper(), np.nan))
        rows.append(
            {
                "site": r.site,
                "county": r.county,
                "year": int(r.year),
                "nox_t": nox_t,
                "mwh_at_tier2": mwh_hi,
                "mwh_at_ap42": mwh_lo,
                "title_v_capacity_floor_mw": cap,
                "full_load_hours_upper": mwh_hi / cap if np.isfinite(cap) else np.nan,
                "full_load_hours_lower": mwh_lo / cap if np.isfinite(cap) else np.nan,
            }
        )
    out = pd.DataFrame(rows).sort_values(["site", "year"])
    out.to_csv(OUT / "implied_runtime.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
