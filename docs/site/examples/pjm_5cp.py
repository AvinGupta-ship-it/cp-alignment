"""Select PJM's summer five coincident peaks from an hourly load series with cpalloc."""

import numpy as np
import pandas as pd

from cpalloc import load_cp, rules, select_peaks

rule = load_cp(rules.bundled("pjm_5cp_summer.yaml"))

# Hourly RTO load for summer 2025 (synthetic here), as 15-minute values indexed by UTC start.
hours = pd.date_range("2025-05-31", "2025-10-02", freq="h", tz="UTC")
local = hours.tz_convert("America/New_York")
rng = np.random.default_rng(1)
load = (
    120_000
    + 25_000 * np.sin(np.pi * np.clip(local.hour.to_numpy() - 7, 0, 14) / 14)
    + np.repeat(rng.normal(0, 6_000, len(hours) // 24 + 1), 24)[: len(hours)]
)
series = pd.Series(
    np.repeat(load, 4), index=pd.date_range(hours[0], periods=4 * len(hours), freq="15min")
)

peaks = select_peaks(series, rule, 2025)
for w in peaks.windows:
    t = w.start_utc.tz_convert("America/New_York")
    print(f"{t:%a %Y-%m-%d} HE{t.hour + 1:02d}  {w.value:,.0f} MW")
assert peaks.n_peaks == 5
