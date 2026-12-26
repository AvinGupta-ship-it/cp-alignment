# Methods and validation

The full specifications are in the repository:

- `EXTENSION_MANUAL.md`: components, hypotheses H9 to H16 and the 1.0.0 contract
- `docs/specs/EXTENSION_FRAMEWORK.md`: notation, attribution, the instrument map, the
  damage-adjusted value, the netting algebra and Propositions P10 to P14 with proofs
- `docs/specs/EXTENSION_EXPERIMENTS.md`: experiments E19 to E36 with criteria and outputs
- `docs/specs/DATA_CONTRACTS.md`, `LARGE_LOAD_REGISTER.md`, `PUBLIC_RECORD_REGISTER.md` and
  `REGULATORY_REGISTER.md`: sources, provenance and the clauses each computation relies on

## Validation

| Check | Result |
|---|---|
| AERMOD 26135 compiled from EPA's source against EPA's test cases | testgas, testprt2, hrdow and pvmrm exact; no2_1yrAK_arm2 within a relative 7.9e-7 |
| BPIP-PRIME against EPA's sample outputs | a1p, a1st, a5p and a5lt exact |
| Event catalog against declared emergencies | every PRC-era declared EEA coincides with an episode at EEA1 or deeper |
| Host-generator SCED output against EIA-923 | within 1 % in the two months tested |
| Propositions P10 to P14 | property tests (10,000 cases for each randomized property) and negative controls |
| PJM 5CP portability | 25 of 25 published days from public load data (federal holiday calendar) |
| Test coverage | cpalloc 97 %, dcatlas 98 %, cpflex 86 % |

## Hypothesis outcomes

| Hypothesis | Decision |
|---|---|
| H9 census coverage | refuted (documented partial inventory) |
| H10 backup ratios | undetermined |
| H11 combustion share | not supported as stated |
| H12a damages against VOLL | supported |
| H12b damages against prices | models disagree |
| H12c seasonality | not supported |
| H13 fence-line NO₂ (AERMOD) | supported |
| H14 netting share | supported |
| H15 damage-weighted deployment | supported (EASIUR, InMAP); not supported (EPA) |
| H16 self-generation value | undetermined |

Every H12 and H15 decision is unchanged under seven one-at-a-time alternatives (E34).
