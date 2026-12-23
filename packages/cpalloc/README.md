# cpalloc

Rule-specified coincident-peak (CP) and non-coincident-peak (NCP) billing determinants, large
load minimum billing demands, and allocation of a transmission revenue requirement.

`cpalloc` reads a machine-readable rule specification (YAML) in which every field cites the
clause that sets it, selects the measured peak intervals or windows from a system demand series,
computes each customer's determinant, applies minimum billing demands, and allocates a revenue
requirement so that charges reconcile exactly to it. It does not depend on any data source or on
the type of load.

## Installation

```bash
pip install ./packages/cpalloc          # from a clone of the repository
```

Requires Python 3.11 or later, NumPy, pandas, PyArrow, pydantic and PyYAML.

## Rule specifications

Three specifications ship with the repository in `specs/rules/` and inside the package, where
`cpalloc.bundled(name)` returns their path:

| File | Rule | Source |
|---|---|---|
| `ercot_4cp.yaml` | ERCOT four coincident peaks, 15-minute intervals, June to September | 16 TAC §25.192 as in force from 2022; ERCOT Nodal Protocols §9.17.1 |
| `ercot_12cp_2026.yaml` | ERCOT twelve monthly 30-minute windows starting every 15 minutes, October to September | 16 TAC §25.192(b)(3)–(6), (d), (f), PUCT Project No. 58000 |
| `ercot_llmbd_2026.yaml` | Large load minimum billing demand, new and expanded interconnections | 16 TAC §25.193(f)(2)–(3) |

Each field carries its citation, and `cpalloc.load` validates the document against the
package's typed rule models before any computation.

## Example

```python
import numpy as np
import pandas as pd

import cpalloc

rule12 = cpalloc.load_cp(cpalloc.bundled("ercot_12cp_2026"))
floor = cpalloc.load_floor(cpalloc.bundled("ercot_llmbd_2026"))

# A synthetic year of 15-minute ERCOT demand (MW), October 2025 to September 2026.
idx = pd.date_range(
    "2025-10-01 05:00", "2026-10-01 06:00", freq="15min", tz="UTC", inclusive="left"
)
local = idx.tz_convert("America/Chicago")
hour = np.asarray(local.hour + local.minute / 60)
daily = np.clip(np.sin(np.pi * (hour - 6) / 12), 0, None)
season = 1 + 0.25 * np.cos(2 * np.pi * (np.asarray(idx.day_of_year) - 210) / 365)
system = pd.Series(60_000 * season * (1 + 0.15 * daily), index=idx)

peaks = cpalloc.select_peaks(system, rule12, period_end_year=2026)
site = pd.Series(90.0 + 5.0 * daily, index=idx)  # a 100 MW contracted site (MW)

d12 = cpalloc.coincident_demand(site, peaks)  # 12CP demand
own_peak = cpalloc.ncp(site, "15")  # 15-minute NCP
bill = cpalloc.llmbd_new_interconnection(
    floor, contracted_peak_demand=100.0, ncp=own_peak, cp12=d12
)
print(f"12CP demand {d12:.2f} MW, NCP {own_peak:.2f} MW")
print(bill)
```

The output shows the NCP term binding: a load's 12CP demand cannot exceed its own 15-minute
peak.

## Main functions

| Function | Purpose |
|---|---|
| `load`, `load_cp`, `load_floor`, `bundled` | Read and validate a rule specification; locate a bundled one |
| `candidate_windows`, `select_peaks`, `peakset_from_starts` | Measured windows of a period, with ties recorded |
| `coincident_demand`, `coincident_demand_range`, `ncp` | Determinants; NCP at 15-minute, rolling 30-minute, clock-aligned 30-minute or hourly metering |
| `llmbd_new_interconnection`, `llmbd_expansion` | Minimum billing demand with the binding term reported |
| `dsp_billing_demand`, `allocate`, `postage_stamp_rate` | Billing demands, revenue allocation with a reconciliation check, postage-stamp rate |
| `cp_charge`, `perfect_foresight_density`, `expected_density`, `llmbd_ncp_density` | Charges and temporal incentive densities |

Errors are typed (`RuleSpecError`, `DataCompletenessError`, `ReconciliationError`): an
incomplete period or an allocation that does not reconcile raises instead of returning a value.

## Validation

- ERCOT's published 4CP calculations for 2002–2026 are reproduced to rounding precision
  (`results/validation/component_a_4cp_reproduction.csv`).
- The analytical propositions (dilution invariance, the non-binding 12CP term of the minimum
  bill under 15-minute and rolling 30-minute metering, incentive mass, revenue-neutral rates,
  floors in the denominator) are property tests over randomized inputs:

```bash
pytest packages/cpalloc/tests
HYPOTHESIS_PROFILE=full pytest packages/cpalloc/tests
```

## Limitations

- Retail pass-through is represented at the level of class allocators; individual DSP tariffs
  are not encoded.
- Interpretations that the rule text leaves open (for example the NCP metering resolution of
  §25.193(f)(2)(A)(ii)) are parameters with a documented default; see
  `docs/specs/REGULATORY_REGISTER.md`.

## License

BSD 3-Clause.
