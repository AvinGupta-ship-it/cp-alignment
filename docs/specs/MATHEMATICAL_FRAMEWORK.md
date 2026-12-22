# Mathematical Framework

Companion to `RESEARCH_MANUAL.md`. Section numbers are referenced from the manual as MF §x. Rule clauses are cited to PUCT Project No. 58000, Item 89 (order adopted 17 December 2026); see `REGULATORY_REGISTER.md`.

## 1. Notation and conventions

- Billing year $y$: for 12CP, 1 October of year $y-1$ through 30 September of year $y$; for 4CP, the months June–September of year $y$.
- Intervals $t \in \mathcal{T}_y$ of length $\Delta = 0.25$ h, labeled by start time in UTC. Month of interval $t$: $m(t)$, determined from the local market clock (America/Chicago).
- Windows $w = (t, t+1)$, one starting at every interval boundary (§25.192(b)(6)). $\mathcal{W}_m$: windows assigned to month $m$ (default: by start interval; alternative: windows whose two intervals both lie in $m$).
- System demand $L_t$ (MW), defined as ERCOT system demand excluding exports and wholesale storage load. Window mean $\bar L_w = \tfrac12 (L_t + L_{t+1})$.
- Load $i$ demand $l_{i,t}$ (MW), window mean $\bar l_{i,w}$.
- Rate $R$ in USD/(kW·yr); internally $R^{\mathrm{MW}} = 1000R$ USD/(MW·yr).
- Positive part $(x)^+ = \max(x, 0)$.

## 2. Rules as functions

### 2.1 Peak selection

4CP (pre-reform §25.192): for $m \in \{6,7,8,9\}$, $\tau_m = \arg\max_{t:\, m(t)=m} L_t$.

12CP (adopted §25.192(b)(6)): for each of the 12 months of the billing year, $w_m = \arg\max_{w \in \mathcal{W}_m} \bar L_w$.

Ties: the earliest maximizer is selected and the full tie set $\mathcal{A}_m = \{w : \bar L_w = \bar L_{w_m}\}$ is recorded; any quantity depending on the selection is also reported as its range over $\mathcal{A}_m$.

### 2.2 Coincident demands

$$d^{4}_i = \tfrac14 \sum_{m=6}^{9} l_{i,\tau_m}, \qquad d^{12}_i = \tfrac1{12} \sum_{m} \bar l_{i,w_m}.$$

DSP values aggregate customer demands within the DSP (§25.192(b)(3)); ERCOT values sum over DSPs (§25.192(b)(5)).

### 2.3 Large-load minimum billing demand

Non-coincident peak at metering resolution $\rho$: $\mathrm{NCP}^{(15)}_i = \max_t l_{i,t}$; $\mathrm{NCP}^{(30r)}_i = \max_w \bar l_{i,w}$ (rolling); $\mathrm{NCP}^{(30c)}_i$ and $\mathrm{NCP}^{(60)}_i$ over clock-aligned 30- and 60-minute blocks. The period is the 12-month period ending 30 September used for the most recent 12CP intervals (§25.193(f)(2)(A)(ii)).

New interconnection (§25.193(f)(2)(A)):
$$\mathrm{LLMBD}_i = \max\{\,0.85\,\mathrm{CPD}_i,\ \mathrm{NCP}^{(\rho)}_i,\ d^{12}_i\,\}.$$

Expanded interconnection (§25.193(f)(2)(B)), with $\mathrm{CPD}^{\mathrm{inc}}_i$ the contracted peak demand basis named in the clause and $\mathrm{TIC}_i$ the total interconnection capacity:
$$\mathrm{LLMBD}^{\mathrm{exp}}_i = \max\{\,d^{12}_i,\ \min(\mathrm{TIC}_i,\ d^{12}_i + 0.85\,\mathrm{CPD}^{\mathrm{inc}}_i)\,\}.$$
The clause text reads "the customer's 12CP demand plus 85% of the customer's contracted peak demand"; whether the contracted peak demand is total or incremental is recorded as interpretation I-04 in the register and both readings are implemented.

Billing determinant of a covered customer (§25.193(f)(1)): $b_i = \mathrm{LLMBD}_i$ for at least 180 monthly payments from commencement (§25.193(f)(3)); otherwise $b_i = d^{12}_i$ (non-covered) or $d^4_i$ (pre-reform).

### 2.4 Wholesale allocation and rate

DSP billing demand (§25.192(b)(4), (f)(2)): $B_k = D^{12}_k + \sum_{i \in k,\ \text{covered}} (\mathrm{LLMBD}^{\max}_i - d^{12}_i)$, where $\mathrm{LLMBD}^{\max}_i$ is the highest LLMBD identified during the 12-month period and the adjustment is non-negative by construction.

Rate (§25.192(d)(1)): $R = \mathrm{TCOS} / \sum_k B_k$, summed over TSPs: each TSP $j$ has $R_j = \mathrm{TCOS}_j / \sum_k B_k$ and $R = \sum_j R_j$. DSP $k$ pays $R \cdot B_k$ per year in monthly installments based on the previous year's billing demand (§25.192(d)(2)).

### 2.5 Retail pass-through (IOU DSPs, §25.193(d))

For rate class $c$:
$$\mathrm{TCRF}_c = \frac{\left[\sum_{j} \mathrm{NTSR}_j \cdot \mathrm{DSPL} \cdot \tfrac12 \cdot \mathrm{ALLOC}_c\right] + \mathrm{ADJ}_c}{\mathrm{BD}_c},$$
with $\mathrm{ALLOC}_c$ the class allocator based on class demands coincident with the most recent 12CP intervals, adjusted for losses and to include LLMBDs, and $\mathrm{BD}_c$ the class billing determinants including LLMBD in lieu of 12CP demand where the latter is lower. ADJ is the six-period true-up defined in the clause.

## 3. Incentive density

For a charge function $C_i(l_i) = R \cdot b_i(l_i)$ that is piecewise linear in the vector $l_i$, the incentive density is the subgradient element
$$\pi_{i,t} = \frac{1}{\Delta}\,\frac{\partial C_i}{\partial l_{i,t}} \quad [\text{USD/MW per interval} \to \text{USD/MWh after dividing by } \Delta].$$

Closed forms at fixed system peaks:

- 4CP: $\pi_t = \frac{R^{\mathrm{MW}}}{4\Delta}$ if $t \in \{\tau_m\}$, else 0.
- 12CP: $\pi_t = \frac{R^{\mathrm{MW}}}{12 \cdot 2\Delta}$ for each interval of each $w_m$, else 0.
- LLMBD, new interconnection, $\rho = 15$: $\pi_t = \frac{R^{\mathrm{MW}}}{\Delta}\,\mathbf 1\{t = \arg\max_s l_{i,s}\}\,\mathbf 1\{\mathrm{NCP}_i > 0.85\,\mathrm{CPD}_i\}$.

Expected incentive density given information $\mathcal F_s$:
$$\Pi_{i,t}(\mathcal F_s) = \frac{R^{\mathrm{MW}}}{N k \Delta}\,\Pr(t \in \mathcal P \mid \mathcal F_s),$$
with $N$ peaks per year, $k$ intervals per peak window, and $\mathcal P$ the realized peak set.

## 4. Data constructions

### 4.1 Sub-hourly demand proxy

With 15-minute total generation $G_t$, net DC-tie export $X_t$ and storage charging $S_t$ (MW), define $\tilde L_t = G_t - X_t - S_t$. Protocols §9.17.1 defines the official coincident-peak quantity as exactly this generation-based balance (R-15), so the default proxy is $\hat L_t = \tilde L_t$ with no fitted parameters: $G_t$ from the 15-minute fuel-mix report, $S_t$ from its wholesale-storage-load row (2023 onward; zero before, when wholesale storage was negligible), and $X_t$ from EIA-930 hourly total interchange spread uniformly over the hour, with gaps of at most two hours interpolated. E01 found a median absolute error of 0.016 % against official ERCOT totals at official 4CP intervals and a mean difference of 0.03 % against hourly native load, so calibration is not needed where $X_t$ exists. The calibrated form below is retained for months without $X_t$ (before July 2015 and EIA-930 gaps longer than two hours), where it absorbs the missing net import as a monthly bias. For each such month $m$, estimate $(a_m, \lambda_m)$ by least absolute deviations on hours $h$ of the settlement-based hourly native-load archive $N_h$:
$$N_h = a_m + (1-\lambda_m)\,\tfrac14 \sum_{t \in h} \tilde L_t + e_h,$$
then $\hat L_t = a_m + (1-\lambda_m)\tilde L_t$. Calibration uses alternating months for fitting and holdout, then the reverse; reported out-of-sample errors come from holdout months only. The 15-minute proxy error $\varepsilon_t = L_t - \hat L_t$ is modeled as $\varepsilon_t = \sigma(\hat L_t)\,\eta_t$, $\eta_t = \phi\,\eta_{t-1} + \sqrt{1-\phi^2}\,\xi_t$, $\xi_t \sim t_\nu$, with $\sigma(\cdot)$ estimated by binned residual scale on hourly residuals scaled to 15-minute variance using the AR(1) aggregation identity, and $(\phi, \nu)$ estimated from residuals at official 4CP intervals and from DS-10 monthly maxima where 15-minute truth is available.

### 4.2 Identification probability

For month $m$ and draws $r = 1..S$: $L^{(r)}_t = \hat L_t + \varepsilon^{(r)}_t$, $w^{(r)}_m = \arg\max_{w\in\mathcal W_m} \bar L^{(r)}_w$. Then $\hat p_{m}(w) = S^{-1}\sum_r \mathbf 1\{w^{(r)}_m = w\}$ with Monte Carlo standard error $\sqrt{\hat p(1-\hat p)/S}$.

### 4.3 Separation statistics

$g_{m,k} = \bar L_{w_m} - \bar L_{(k)}$ where $\bar L_{(k)}$ is the maximum window on the $k$-th highest distinct day of month $m$. Stability $\delta_m = \min\{\delta \geq 0: \arg\max_w(\bar L_w - \delta\,\mathbf 1_{w=w_m}) \neq w_m\} = \bar L_{w_m} - \max_{w\neq w_m,\ w \text{ not overlapping } w_m} \bar L_w$.

## 5. Peak probability under information

At decision time $s$ in month $m$ with running maximum $M_s = \max_{w \leq s} \bar L_w$, scenarios of the remaining-month path $\{\bar L^{(r)}_w\}_{w > s}$ are generated by: (a) for the operating day, $\bar L^{(r)}_w = F_w + e^{(r)}_w$ with errors drawn from the conditional error model (quantile regression on forecast level, hour, month; trajectories drawn as whole-day residual paths from analog days to preserve intraday correlation); (b) for later days, analog sampling of historical days within ±15 calendar days of the same month, matched on recent temperature anomaly quantile, with their load shapes rescaled to the analog-adjusted daily peak distribution. Then
$$\Pr(w \in \mathcal P \mid \mathcal F_s) \approx \frac1S \sum_r \mathbf 1\Big\{\bar L^{(r)}_w > \max\big(M_s,\ \max_{w' > s,\, w'\neq w} \bar L^{(r)}_{w'}\big)\Big\}.$$
For 4CP the same construction applies to 15-minute intervals in June–September.

## 6. Facility and workload models

### 6.1 Facility power

$P_t = \mathrm{PUE}(T_t)\,[P^{\mathrm{idle}} + (P^{\max} - P^{\mathrm{idle}})\,u_t] + P^{\mathrm{aux}}$, $\mathrm{PUE}(T) = \mathrm{PUE}_0 + \beta (T - T_0)^+$, with $0 \leq u_t \leq 1$ and $P_t \leq \mathrm{CPD}$.

### 6.2 Workload balance

Arrivals $a_t$ (work units), completions $c_t$, backlog $q_t$:
$$q_{t+1} = q_t + a_t - c_t,\quad 0 \leq c_t \leq c^{\max}_t,\quad \sum_{\tau \leq t} c_\tau \geq \sum_{\tau \leq t - T_d} a_\tau,\quad q_0 = q_{\mathrm{end}} = 0 \text{ (or a terminal value)}.$$
Utilization $u_t = c_t / c^{\max}$; energy per unit work $e_w$ (MWh/unit). Training adds pause variables $z_t \in \{0,1\}$ with minimum pause length and restart energy $E^{\mathrm{rst}}$ per pause.

## 7. Decision problems

### 7.1 Deterministic (perfect foresight) month problem

Variables: curtailment $x_t \geq 0$ (or $c_t$ for deferrable archetypes), facility demand $l_t = l^0_t - x_t$ (interruptible) or $l_t = f(c_t)$ (deferrable), auxiliary $z$ (NCP epigraph), $b$ (LLMBD epigraph).
$$\min\ \sum_t \Big[\phi_p p_t l_t \Delta + v\,x_t \Delta\Big] + R^{\mathrm{MW}} \cdot \text{(determinant term)} - \text{payments}$$
subject to workload constraints, $x_t \leq \delta\, l^0_t$, ramp $|l_t - l_{t-1}| \leq r^{\max}$, episode length and annual budget $\sum_t \mathbf 1\{x_t>0\} \leq \bar H/\Delta$ (MILP) or $\sum_t x_t \Delta \leq \bar E$ (LP). Determinant terms: CP rules, $\frac1N\sum_m \bar l_{w_m}$; NCP, $z \geq l_t\ \forall t$; LLMBD, $b \geq 0.85\,\mathrm{CPD}$, $b \geq z$, $b \geq \frac1{12}\sum_m \bar l_{w_m}$. Annual determinants are split across months by attributing each month's contribution; the NCP and LLMBD terms are optimized over the full year.

### 7.2 Receding horizon under information

At each decision time $s$, solve the problem of §7.1 over the remaining billing period with the determinant term replaced by its conditional expectation, implement decisions until the next decision time, update $\mathcal F$, repeat.

### 7.3 Reduction to a deterministic LP with expected incentive densities

**Lemma.** For CP rules with a fixed rate, a risk-neutral price-taking load, and decisions $l_t$ measurable with respect to $\mathcal F_s$, $\mathbb E[\frac1N \sum_m \bar l_{w_m} \mid \mathcal F_s] = \sum_t \Pi_t(\mathcal F_s)\,\Delta\, l_t / R^{\mathrm{MW}}$.

*Proof.* $\frac1N\sum_m \bar l_{w_m} = \frac1N \sum_m \sum_w \mathbf 1\{w = w_m\}\bar l_w = \frac1{Nk}\sum_t \mathbf 1\{t \in \mathcal P\}\, l_t$. Taking conditional expectations with $l_t$ known given $\mathcal F_s$ gives $\frac1{Nk}\sum_t \Pr(t\in\mathcal P\mid\mathcal F_s)\, l_t$, which equals the stated expression by the definition of $\Pi_t$. ∎

Hence each receding-horizon solve is a deterministic LP (or MILP) with cost coefficients $\Pi_t + \phi_p p_t - v$. Risk-averse variants (CVaR of annual cost) require scenario-indexed recourse and are solved only in E15.

## 8. Aggregation and fixed point

Population of agent classes $a = 1..A$ with capacities $D_a$, policies $\sigma_a$ mapping information to curtailment. Open loop: each class uses forecasts $F$ of the baseline; realized path $L'_t = L_t + \sum_a \Delta l_{a,t}$; peaks recomputed on $L'$.

Response-aware fixed point: define $\Phi(\widehat{\Delta L}) = \mathbb E\big[\sum_a \Delta l_a(\sigma_a(F + \widehat{\Delta L}))\big]$. Iterate $\widehat{\Delta L}^{(n+1)} = (1-\lambda)\widehat{\Delta L}^{(n)} + \lambda\,\Phi(\widehat{\Delta L}^{(n)})$ until $\|\widehat{\Delta L}^{(n+1)} - \widehat{\Delta L}^{(n)}\|_\infty < 1$ MW, from five initializations ($0$, full response at the forecast peak, and three random). Because threshold policies make $\Phi$ discontinuous, existence and uniqueness are not assumed; the output records convergence status, the set of distinct limits, and cycle detection (a repeated state within tolerance).

Centralized benchmark (monthly): $\min_{x} \theta$ s.t. $\bar L_w - \bar x_w \leq \theta\ \forall w \in \mathcal W_m$, $0 \leq x_t \leq D$, $\sum_t x_t \Delta \leq E$, plus rebound constraints for deferrable shares.

## 9. Incidence algebra and welfare boundary

Shares: $s_k = B_k / \sum_{k'} B_{k'}$; charges $R B_k = s_k\,\mathrm{TCOS}$. For a change of rule with no behavioral response, $\Delta(\text{charge}_k) = \mathrm{TCOS}\,(s^{1}_k - s^{0}_k)$, and $\sum_k \Delta = 0$ (pure transfer).

Welfare boundary (inside the model): resource cost $= \sum_t c^{\mathrm{gen}}_t(L'_t) + \sum_i v_i X_i + \text{restart and rebound energy}$; under the price-taking approximation, $\Delta \sum_t c^{\mathrm{gen}}_t \approx \sum_t p^{\mathrm{RT}}_t\,\Delta L_t\,\Delta$, which overstates savings when supply is convex and is reported as an upper bound; stress-coincident reductions are reported in MWh by indicator; transmission investment effects are outside the identified boundary. Transfers: transmission charges, energy payments, program payments.

## 10. Regime maps

For a covered new interconnection with flat utilization profile scaled to annual load factor $\mathrm{LF}$ and peak $\mathrm{NCP} = \kappa\,\mathrm{CPD}$:

- If $\kappa \leq 0.85$: $b = 0.85\,\mathrm{CPD}$; all marginal incentives zero.
- If $\kappa > 0.85$: saving from capping at $x \in [0.85\,\mathrm{CPD}, \mathrm{NCP}]$ is $R^{\mathrm{MW}}(\mathrm{NCP} - x)$; cost $(v - \bar p)\sum_t (l_t - x)^+\Delta$. With own load-duration hours $H(x) = \#\{t: l_t > x\}\Delta$, the first-order condition is $H(x^*) = R^{\mathrm{MW}}/(v - \bar p)$ (classic demand-charge result).

## 11. Propositions and proofs

**P1 (dilution invariance).** With fixed peaks, fixed rate and no floor, $\partial C_i/\partial l_{i,t} = R^{\mathrm{MW}}/(Nk)$ for each of the $k$ intervals of each peak window; reducing demand by 1 MW across all peak windows reduces $C_i$ by $R^{\mathrm{MW}}$ per year independently of $N$ and $k$.
*Proof.* $C_i = R^{\mathrm{MW}}\cdot\frac{1}{Nk}\sum_{t\in\mathcal P} l_{i,t}$; differentiate; summing over the $Nk$ intervals gives $R^{\mathrm{MW}}$. ∎

**P2 (non-binding 12CP term).** If $\rho \in \{15, 30r\}$, then $d^{12}_i \leq \mathrm{NCP}^{(\rho)}_i$; therefore $\mathrm{LLMBD}_i = \max\{0.85\,\mathrm{CPD}_i, \mathrm{NCP}^{(\rho)}_i\}$, and $\pi_{i,t} = 0$ for every $t$ not attaining the NCP.
*Proof.* $d^{12}_i = \frac1{12}\sum_m \bar l_{i,w_m} \leq \max_m \bar l_{i,w_m} \leq \max_w \bar l_{i,w} = \mathrm{NCP}^{(30r)}_i \leq \max_t l_{i,t} = \mathrm{NCP}^{(15)}_i$, using that a mean is at most its maximum and a window mean is at most the larger of its two intervals. ∎
*Remark (coarser metering).* For clock-aligned $\rho \in \{30c, 60\}$, a rolling window straddling two blocks can exceed both block means, so $d^{12}_i - \mathrm{NCP}^{(\rho)}_i \leq \omega_i$, where $\omega_i = \max_w \bar l_{i,w} - \mathrm{NCP}^{(\rho)}_i$. Let blocks contain $k$ intervals ($k=2$ for 30c, $k=4$ for 60) and let the maximizing window $w=(a,b)$ with $l_a \ge l_b$ touch blocks whose other intervals have minimum $\underline l$; write $r = l_a - \underline l$. If $w$ straddles two blocks, the block containing $a$ has mean at least $((k-1)\underline l + l_a)/k$, so $\omega_i \le (l_a+l_b)/2 - ((k-1)\underline l + l_a)/k = ((k-2)l_a + k\,l_b - 2(k-1)\underline l)/(2k) \le \tfrac{k-1}{k}\,r$. If $w$ lies within one block, $\omega_i \le \tfrac{k-2}{k}\left(\tfrac{l_a+l_b}{2} - \underline l\right) \le \tfrac{k-1}{k}\,r$. Hence $\omega_i \le \tfrac12 r$ under 30c and $\omega_i \le \tfrac34 r$ under hourly metering; both bounds are attained by a two-interval pulse straddling a block boundary on zero load (property test `test_coarse_metering_bound`). For smooth facility profiles $r$ is small; E05 measures $\omega_i$ on archetype profiles.

**P2′ (expanded interconnections).** Under the expansion formula, if $d^{12}_i + 0.85\,\mathrm{CPD}^{\mathrm{inc}}_i < \mathrm{TIC}_i$, then $\partial b_i / \partial d^{12}_i = 1$ and the full 12CP incentive is retained; if the cap binds and $d^{12}_i < \mathrm{TIC}_i$, then $\partial b_i/\partial d^{12}_i = 0$.
*Proof.* Direct differentiation of the piecewise-linear expression in §2.3. ∎

**P3 (conservation of expected incentive mass).** $\sum_t \Pi_{i,t}(\mathcal F)\,\Delta = R^{\mathrm{MW}}$ per MW-year for any $\mathcal F$.
*Proof.* $\sum_t \Pr(t\in\mathcal P\mid\mathcal F) = \mathbb E[|\mathcal P| \mid \mathcal F] = Nk$, since windows of different months are disjoint and each month contributes exactly $k$ intervals; multiply by $R^{\mathrm{MW}}/(Nk)$. ∎

**P4 (revenue-neutral rate ratio).** With no behavioral response and no LLMBD adjustments, a constant load $l$ pays $\mathrm{TCOS}\cdot l/\sum_k B_k(r)$, so the charge ratio between rules is $\sum_k B_k(r_0)/\sum_k B_k(r_1)$. If $\frac1{12}\sum_m \bar L_{w_m} < \frac14\sum_{m=6}^9 L_{\tau_m}$, the 12CP charge exceeds the 4CP charge. The inequality holds whenever the non-summer monthly window peaks average below the summer interval peaks, since $\bar L_{w_m} \leq L_{\tau_m}$ for each summer month (a 30-minute mean cannot exceed the month's 15-minute maximum).
*Proof.* Substitute $d^4 = d^{12} = l$ into $R B$. The summer-month inequality follows as in P2. ∎

**P5 (floors in the denominator).** With $\sum_k B_k = D + A$, where $A \geq 0$ is the total LLMBD adjustment, $\partial R/\partial A = -\mathrm{TCOS}/(D + A)^2$; each non-covered DSP's charge falls by $R B_k\cdot A/(D+A)$ relative to $A = 0$, and covered customers' charges rise by $R\cdot(\mathrm{LLMBD} - d^{12})$, with total charges unchanged.
*Proof.* Algebra on $R = \mathrm{TCOS}/(D+A)$. ∎

**P6 (myopic optimality).** If the objective is separable across intervals (no workload coupling, no ramp or budget constraints), the load is risk-neutral and $x_t \in [0, \bar x_t]$, then $x^*_t = \bar x_t\,\mathbf 1\{\Pi_t + \phi_p p_t - v > 0\}$ and the expected net value is $\sum_t (\Pi_t + \phi_p p_t - v)^+ \bar x_t \Delta$.
*Proof.* By the Lemma of §7.3 the expected objective is linear and separable; each term is maximized at a bound. ∎

**P7 (load-duration-curve bound).** For month $m$, aggregate curtailment capacity $D$ and energy budget $E$, let $\mathcal W^{\mathrm{even}}_m$ and $\mathcal W^{\mathrm{odd}}_m$ be the two partitions of the month into non-overlapping windows, and let $\theta^{\mathrm{lb}}_E$ be the smallest $\theta$ with $\max_{\pi \in \{\mathrm{even},\mathrm{odd}\}} \sum_{w \in \mathcal W^{\pi}_m} 2\Delta\,(\bar L_w - \theta)^+ \leq E$. Then no feasible curtailment achieves a window maximum below $\theta^*(D,E) = \max\{\bar L_{w_m} - D,\ \theta^{\mathrm{lb}}_E\}$, so $\gamma_m(D) \leq \gamma^*_m(D,E) = (\bar L_{w_m} - \theta^*)/D$.
*Proof.* A window mean falls by at most $D$ when curtailment never exceeds $D$, giving the first term. Bringing window $w$ to mean at most $\theta$ requires removing at least $2\Delta(\bar L_w - \theta)^+$ MWh from its two intervals. Windows within one partition share no intervals, so these requirements add; the required energy is at least the larger of the two partition sums, giving the second term. ∎
*Remark.* The interval-level quantity $\theta_E$ solving $\sum_t (L_t - \theta)^+\Delta = E$ is achievable (shaving every interval to $\theta_E$ bounds every window mean), so $\theta^{\mathrm{lb}}_E \leq \theta^{\mathrm{opt}}_E \leq \theta_E$. The exact value $\theta^{\mathrm{opt}}_E$ is the centralized LP of §8, which the program solves; the bounds bracket it and serve as checks.

**P8 (piecewise-linear regime structure).** For covered new interconnections, $b$ and the private value of capping are piecewise linear in $(\kappa, x)$ with a kink at $\kappa = 0.85$, and the optimal cap satisfies §10.
*Proof.* Follows from §2.3 and P2. ∎

**P9 (transfer neutrality).** If two rules yield identical load paths for every customer, all differences in charges are transfers summing to zero, and the resource cost inside the boundary of §9 is identical.
*Proof.* Resource costs in §9 depend only on load paths; charges sum to TCOS under both rules. ∎

## 12. Verification of the propositions in software

Each proposition maps to tests in `packages/cpalloc/tests/test_propositions.py`, `test_properties.py` and `packages/cpflex/tests/test_propositions_flex.py`, `test_decide.py` and `test_aggregate.py` (E18 lists the mapping): P1, P3–P5, P9 as exact identities over randomized inputs; P2 over 10⁵ random load paths and contracted demands with $\rho \in \{15, 30r\}$ (zero violations) and measurement of $\omega$ for $\rho \in \{30c, 60\}$; P6 by comparison of the closed form with HiGHS LP solutions; P7 by checking simulated and centralized results never exceed the bound. A pre-implementation check of P2, P3 and P5 (`studies/ercot12cp/checks/prototype_propositions.py`; 2,000 random annual paths at 15-minute resolution with rolling 30-minute windows) found zero cases in which the 12CP term determined the LLMBD, a revenue-identity residual of 0, and expected incentive mass equal to R to machine precision.
