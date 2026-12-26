# Coincident-peak rules with cpalloc

A rule specification is a YAML document in which every computational field either cites a
clause of a source in the regulatory register or names an interpretation. The bundled rules are
ERCOT's 4CP (superseded), ERCOT's adopted 12CP and large-load minimum billing demand, and PJM's
summer five coincident peaks.

```python
from cpalloc import load_cp, rules, select_peaks, coincident_demand

rule = load_cp(rules.bundled("ercot_12cp_2026.yaml"))
peaks = select_peaks(system_demand, rule, 2026)   # 15-minute series indexed by UTC start
d = coincident_demand(customer_load, peaks)
```

Series are average demand per 15-minute interval indexed by UTC interval start; local time,
daylight-saving transitions and interval alignment are handled by the rule's billing period.

## Peak selection

`peak_selection.scope: month` selects `peaks_per_month` windows in each listed month (the ERCOT
form). `scope: period` selects the `peaks_per_period` highest windows over the season, and
`one_per_local_day` keeps at most one window per local day. `day_filter` restricts candidates to
weekdays, or to weekdays that are not NERC or federal holidays.

PJM's summer 5CP, from an hourly RTO load series:

```python
--8<-- "docs/site/examples/pjm_5cp.py"
```

Applied to EIA-930 demand for 2022 to 2026, the bundled rule reproduces all 25 published
peak days with federal holidays excluded (the remaining difference is one hour on one day,
where the public series differs from PJM's unrestricted load by 21 MW).

## Determinants and allocation

`coincident_demand`, `coincident_demand_range` (over tie-consistent selections), `ncp` at the
metering resolutions of the minimum bill, `llmbd_new_interconnection`, `llmbd_expansion` and
`allocate` (revenue-reconciled shares of a transmission cost of service) complete the billing
chain.
