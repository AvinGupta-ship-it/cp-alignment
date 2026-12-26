# Facility response and emergencies with cpflex

## Who supplies a curtailment

`cpflex.facility.respond` attributes an operator-only reduction to UPS and battery storage,
cooling shed (thermal coast) and engines, using non-combustion resources first. The substitution
share σ is the fraction of operator-supplied reduction that is combustion, and
`sigma_lower_bound` is the ride-through bound of Proposition P10.

```python
--8<-- "docs/site/examples/respond.py"
```

## Emergencies

`cpflex.emergency.catalog` builds reserve-shortage episodes from ERCOT's physical responsive
capability with the EEA trigger schedule in force on each date; `cpflex.emergency.replay` and
`cpflex.emergency.deploy` allocate a required reduction across sites pro rata, by damage per MWh
(Proposition P14) or by engine technology, with fuel limits.

## Damages and near-field concentrations

`cpflex.externality.models` reads the EASIUR, InMAP and EPA benefit-per-ton tables and returns
damages per MWh of engine output by site, season, emission scenario and valuation.
`cpflex.externality.aermod` writes AERMET, BPIP-PRIME and AERMOD control files and reads their
outputs.

## Co-located load

`cpflex.facility.netting` gives the determinant removed by netting a co-located load against a
host generator (Proposition P13) and the revenue-neutral rate factor.

```python
--8<-- "docs/site/examples/netting.py"
```

## Instruments

`cpflex.instruments` loads the machine-readable instrument specifications in
`specs/instruments/` and validates them against the large-load register.
