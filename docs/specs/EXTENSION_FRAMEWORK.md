# Extension Framework

Notation, response attribution, the instrument–resource map, the damage-adjusted reliability value, the netting algebra for co-located load, and Propositions P10–P14 with proofs. Section numbers (EF §x) are cited by `EXTENSION_MANUAL.md` §3, by docstrings and by the manuscripts. Numerical verification of each proposition is listed in §7 with the test that performs it.

---

## 1. Notation

| Symbol | Meaning | Units |
|---|---|---|
| L_t | Grid-visible demand of a site in interval t | MW |
| L⁰_t | Baseline demand absent an instruction | MW |
| P_IT,t, P_cool,t, P_loss,t | IT, cooling and electrical-loss components of facility demand | MW |
| G_b,t | Output of on-site backup generation | MW |
| G_c,t | Output of a co-located host generator attributable to the site under a netting arrangement | MW |
| D_s,t ≥ 0 | Discharge of storage s (UPS, battery, thermal coast), electric equivalent | MW |
| ΔL_t = L⁰_t − L_t | Grid-visible reduction | MW |
| d | Duration of an instruction | h |
| Δ | Interval length (0.25 h) | h |
| E_r, P_r | Usable energy and power limit of non-combustion resource r | MWh, MW |
| σ(d) | Substitution share of combustion in operator-supplied reduction over duration d | – |
| EF_p,k | Emission factor of pollutant p for engine class k | g/kWh |
| MD_p,c,s | Marginal damage of pollutant p emitted in county c, season s | USD/t |
| D̄_j | Damage per MWh of engine output at site j, Σ_p EF_p,k · MD_p,c,s / 10⁶ | USD/MWh |
| VOLL | Value of lost load | USD/MWh |
| λ_t | Real-time hub price | USD/MWh |
| R | Network transmission rate | USD/MW-yr |
| W | Set of coincident-peak windows in a billing year; |W| = n windows of k intervals | – |
| D_W(x) | Determinant of x: (1/n) Σ_{w∈W} (1/k) Σ_{t∈w} x_t | MW |

All quantities are non-negative unless stated.

---

## 2. Response attribution

For any instruction and baseline, the grid-visible reduction decomposes as

ΔL_t = ΔP_IT,t + ΔP_cool,t + ΔP_loss,t + Σ_s D_s,t + G_b,t + G_c,t.

The identity is the site's power balance at the grid interface: demand equals IT, cooling and loss consumption less on-site supply (storage discharge, backup output and attributed host output). Subtracting the instructed state from the baseline state gives the identity term by term.

The terms are grouped by the party that controls them:

| Party | Terms |
|---|---|
| Tenant | ΔP_IT |
| Operator | ΔP_cool, ΔP_loss, D_s, G_b |
| Host generator | G_c (only under a netting arrangement) |

In the operator-only scenario ΔP_IT = 0. Loss reduction follows from the other terms and is folded into them at the operating point. The substitution share over an instruction of duration d is

σ(d) = ∫₀^d G_b,t dt / ∫₀^d (ΔL_t − ΔP_IT,t − G_c,t) dt,

the fraction of operator-supplied reduction that is combustion. It is undefined when the operator supplies nothing. Thermal coast (letting the hall and chilled-water loop warm within limits) is a storage resource: shedding cooling power P for time t absorbs P · COP · t of heat, so a thermal capacity Q_th (MWh thermal) is worth Q_th / COP of electric energy, at a shed power no greater than a fraction of cooling demand.

**Attribution rule.** `cpflex.facility.respond` assigns the instruction to non-combustion resources first and engines last, so the attribution minimizes combustion. With each non-combustion resource limited to power P_r and energy E_r and the aggregate limited to ΔP at every instant, the largest deliverable non-combustion energy is

E_nc* = min(ΔP · d, Σ_r min(E_r, P_r · d)).

Both terms bound any feasible schedule: the first because the operator cannot reduce more than instructed, the second because resource r delivers at most min(E_r, P_r · d). Running each resource at the constant rate min(E_r/d, P_r), scaled down uniformly when the sum exceeds ΔP, attains the minimum. The engine term is the remainder, limited by engine power and fuel.

---

## 3. Instrument–resource map

Each instrument i is the tuple

(trigger, notice τ_i, duration d_i, metered quantity, counterparty, compensation, eligible resources, emission constraints),

encoded as a machine-readable specification in `specs/instruments/*.yaml` and validated by `cpflex.instruments`. Every field cites one or more entries of `LARGE_LOAD_REGISTER.md` (LL-xx) and the loader rejects a file whose identifier differs from its file name or whose register citations do not exist in the LL namespace.

| Instrument | Trigger | Counterparty | Compensation | Eligible resources |
|---|---|---|---|---|
| `sb6_backup_or_curtail` | ERCOT threshold before or during an EEA, after market services other than frequency-responsive services | Large load, through its utility, at ERCOT's direction | None | Tenant IT, cooling, storage, backup engines |
| `doe_202c_2026` | After market services other than frequency-responsive services, before or during EEA3 (order period 24–27 January 2026) | Enrolled customers with backup generation | Not specified in the register | Backup engines, beyond permit limits where necessary to follow a directive |
| `firm_load_shed_curtailment` | Firm load shed (EEA3) | Transmission-voltage load interconnected after 31 December 2025, through its utility | None | Tenant IT, cooling, storage, backup engines |
| `colocation_curtailment` | Conditions in the approved co-location arrangement | Co-located load and host generator | None (paid ERCOT demand response barred in the Ensign order) | Tenant IT, cooling, storage, backup engines, host generator |
| `lldms_proposed` | ERCOT deployment of procured reductions (at least 24 h notice as proposed) | Large loads of at least 75 MW at a single site | Competitive procurement | Tenant IT, cooling, storage (engines excluded by 40 CFR 63.6640(f)) |
| `ercot_12cp_charge` | Price on demand in the twelve monthly 30-minute peaks | Transmission customer | Avoided charge | Tenant IT, cooling, storage, host generator |
| `llmbd` | Annual floor on billing demand | New interconnections of 75 MW or more | None; acts on coincident-peak value through P11 | Tenant IT, cooling, storage, host generator |
| `wholesale_price` | Real-time settlement point price | Price-exposed load | Avoided energy cost | Tenant IT, cooling, storage, host generator |

The map defines the instrument–resource incidence matrix drawn in Fig. X1. The central structural fact it records is that no instrument able to reach backup engines carries compensation in the register, and every compensated instrument excludes them.

---

## 4. Damage-adjusted reliability value

For a deployment schedule G_b over event e,

V_e = VOLL · ΔEUE_e + Σ_t λ_t · ΔL_t · Δ · 1[market-settled] − Σ_t Σ_j D̄_j · G_b,j,t · Δ − C_fuel − C_wear.

ΔEUE_e is the reduction in expected unserved energy attributable to the deployment, computed from the reconstructed shortfall (Component L, E26). The price term enters only where the reduction is market-settled; SB6 and DOE 202(c) deployments are not. The VOLL term is reported with alternative values and is never added to damages into a single number without the components shown.

Two ratios summarize the trade-off without combining components:

- **Shed ratio** D̄_j / VOLL, relevant where deployment avoids firm load shed (H12a). The break-even VOLL is the largest D̄_j in the fleet.
- **Price ratio** D̄_j / λ_t, relevant where deployment would precede EEA2 (H12b). D̄_j > λ_t means the health cost of an engine MWh exceeds the market value of the energy it displaces.

Damages D̄_j are computed from three reduced-complexity models (EASIUR, InMAP marginal values, EPA benefit-per-ton) in their native valuation and in a common-VSL harmonization; they are reported side by side, not averaged (`cpflex.externality.models`).

---

## 5. Netting algebra for co-located load

A load L co-located with a host generator is metered either gross (its own consumption) or net of the host's output G_c. Its determinant is D_W(L) gross and D_W(max(0, L − G_c)) net. For L, G ≥ 0,

L − max(0, L − G) = min(L, G)

pointwise (if G ≥ L both sides equal L; otherwise both equal G). Because D_W is linear, the determinant removed by netting is

S = D_W(L) − D_W(max(0, L − G_c)) = D_W(min(L, G_c)).

Under revenue neutrality the transmission cost base is recovered from the remaining determinants. If R is set so that R · ΣD equals the cost base, removing S from the sum raises the rate to R' with R' (ΣD − S) = R ΣD, so

R'/R = ΣD / (ΣD − S),

and the cost shifted to other customers is R · S to first order (exactly R' · S − (R' − R) · S_own, where S_own is the shifted customer's remaining determinant, which is second order for a single load). `cpflex.facility.netting` implements these quantities; E30 applies them by month with f_m = D_W,m(min(L, G_c)) / D_W,m(L).

---

## 6. Propositions

### P10 — Ride-through bound

**Statement.** If the operator reduces grid demand by a constant ΔP > 0 for duration d without tenant curtailment and without host output, then

σ(d) ≥ 1 − Σ_r E_r / (ΔP · d),

where the sum runs over all non-combustion resources (UPS, battery, thermal coast in electric equivalent), with equality when no power limit binds and engines cover the remainder. Hence σ(d) → 1 as d → ∞, at a rate set by stored energy.

**Proof.** Operator-supplied reduction over [0, d] is ΔP · d = E_nc + E_b, where E_nc = ∫ Σ_s D_s,t dt + ∫ ΔP_cool,t dt is the non-combustion part and E_b = ∫ G_b,t dt. Each storage resource delivers at most its usable energy, and cooling shed beyond the thermal capacity would violate the temperature limit that defines that capacity, so E_nc ≤ Σ_r E_r. Then σ = E_b / (ΔP · d) = 1 − E_nc / (ΔP · d) ≥ 1 − Σ_r E_r / (ΔP · d). Under the attribution rule of §2, E_nc = min(ΔP · d, Σ_r min(E_r, P_r d)); when no power limit binds this is min(ΔP · d, Σ_r E_r), which gives equality whenever the bound is positive. The bound is nondecreasing in d and tends to one because Σ_r E_r is finite. ∎

**Corollary (ride-through time).** σ(d) = 0 is possible only if d ≤ Σ_r E_r / ΔP. For a campus whose usable storage covers ΔP for τ hours, any instruction longer than τ is at least a fraction 1 − τ/d combustion.

### P11 — LLMBD and self-generation

**Statement.** For a covered new interconnection with billing demand B = max(0.85 · CPD, NCP, 12CP):

(a) Under gross metering, self-generation has no transmission value.

(b) Under net metering at 15-minute or rolling 30-minute NCP resolution, the 12CP term never binds, and self-generation g lowers B only by lowering NCP. It has positive value only if g_t > 0 in every interval t that attains the annual NCP and NCP > 0.85 · CPD. The saving in billing demand is then NCP − max(0.85 · CPD, NCP(L − g)).

**Proof.** (a) Gross metering measures NCP and 12CP on consumption, which self-generation does not change, so B is unchanged. (b) Each monthly window mean is an average of interval demands within the year, so it cannot exceed the annual maximum interval demand at the same resolution; hence 12CP ≤ NCP (parent Proposition P2) and B = max(0.85 · CPD, NCP). NCP(L − g) = max_t (L_t − g_t) < max_t L_t only if every maximizer t* of L has g_{t*} > 0, since otherwise L_{t*} − g_{t*} = NCP(L). If NCP ≤ 0.85 · CPD, B = 0.85 · CPD before and after. Otherwise B falls from NCP to max(0.85 · CPD, NCP(L − g)). ∎

### P12 — Dilution of coincident-peak self-generation value

**Statement.** For a non-covered site billed on D_W, the expected transmission value of reducing load by x MW in interval t (by self-generation or otherwise) is π_t · x · Δ, with

π_t = R · p_t / (n · k · Δ),

where p_t is the probability that t is a window interval. Moving from 4CP (n = 4) to 12CP (n = 12) changes π_t by the factor (p_t^12 · 4 · k_4) / (p_t^4 · 12 · k_12) · (R_12 / R_4). Emissions per dollar of transmission avoided equal EF / π_t and rise as π_t falls.

**Proof.** D_W(L) = (1/n) Σ_w (1/k) Σ_{s∈w} L_s, so lowering L_t by x lowers D_W by x/(nk) when t ∈ ∪W and by zero otherwise. The charge is R · D_W, so the saving is R x 1[t ∈ ∪W]/(nk), with expectation R x p_t/(nk) = π_t x Δ. The ratio follows by substituting each rule's (n, k, p, R). An hour of self-generation at x MW emits EF · x and avoids π_t · x in expectation, so the ratio is EF/π_t. ∎

The parent program estimates p_t from forecasts (its attainability results); E32 uses them.

### P13 — Netting cost shift

**Statement.** Under net metering the shifted determinant is S = D_W(min(L, G_c)). It satisfies 0 ≤ S ≤ min(D_W(L), D_W(G_c)), equals D_W(L) when G_c,t ≥ L_t in every window interval, and equals zero when G_c,t = 0 in every window interval.

**Proof.** The identity is §5. D_W is a mean of non-negative values and is monotone, so min(L, G) ≤ L and min(L, G) ≤ G pointwise give the upper bound. If G ≥ L at every window interval, min(L, G) = L there and S = D_W(L). If G = 0 at every window interval, min(L, G) = 0 there and S = 0. ∎

### P14 — Damage-weighted deployment

**Statement.** Let sites j have capacities u_j ≥ 0 (after any near-field cap) and damages c_j = D̄_j per MWh, and let a reduction Q ≤ Σ_j u_j be required. With linear damages and no coupling between sites, filling sites in increasing order of c_j minimizes total damages Σ_j c_j x_j subject to Σ_j x_j = Q, 0 ≤ x_j ≤ u_j. The pro rata allocation x_j = Q u_j / Σ u is never better, and equals the optimum when all c_j are equal.

**Proof.** The problem is a fractional knapsack in minimization form. Suppose an optimal x has x_a < u_a and x_b > 0 with c_a < c_b. Moving ε = min(u_a − x_a, x_b) from b to a keeps feasibility and changes cost by ε(c_a − c_b) < 0, a contradiction. Hence an optimum fills sites in increasing c, which is the greedy rule; ties do not affect cost. Pro rata is feasible, so it cannot cost less than the optimum; with equal c_j every feasible x has cost cQ. ∎

**Scope.** A near-field constraint expressed as a cap on simultaneous engine output at a site (the form used in E28 and E31) enters as u_j, so the ordering remains optimal. Constraints that couple sites, such as overlapping plumes from adjacent campuses, would make the problem nonlinear; this release models no such coupling and the ordering would then be a heuristic.

---

## 7. Numerical verification

| Proposition | Test | Cases |
|---|---|---|
| §2 attribution (energy conservation; closed form equals a time-indexed LP) | `packages/cpflex/tests/test_facility.py::test_energy_conservation`, `::test_closed_form_matches_time_indexed_lp` | 2,000 random campuses; LP cross-check |
| P10 bound holds | `test_facility.py::test_p10_bound_holds_when_operator_covers_the_instruction` | 10,000 |
| P10 equality without binding power limits | `test_facility.py::test_p10_bound_is_attained_without_binding_power_limits` | 2,000 |
| P10 limits (no storage → σ = 1; unlimited storage → σ = 0; bound → 1 in d) | `test_facility.py::test_limiting_cases`, `test_limits.py::test_p10_bound_rises_to_one_with_duration` | deterministic |
| P11 | `test_selfgen.py::test_p11_window_generation_acts_only_through_ncp`, `::test_peak_inside_window_gives_ncp_value` | 10,000 |
| P12 identity | `test_limits.py::test_p12_expected_value_per_hour_equals_incentive_density` | 10,000 |
| P12 dilution | `test_limits.py::test_p12_dilution_from_four_to_twelve_windows` | deterministic |
| P13 identity and bound | `test_limits.py::test_p13_shift_identity_and_bound` | 10,000 |
| P13 attainment and negative controls (no host output; output only outside windows) | `test_limits.py::test_p13_bound_attained_and_negative_controls` | deterministic |
| P14 greedy equals LP and never loses to pro rata | `test_deploy.py::test_greedy_matches_lp_and_beats_pro_rata` | 2,000 (HiGHS) |
| P14 negative control (equal damages) | `test_limits.py::test_p14_negative_control_equal_damages_gives_no_gain` | deterministic |
| Rule curves and fuel-limited replay | `test_replay.py` | 700 |
