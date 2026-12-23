# cpflex

Information-constrained curtailment decisions by large flexible loads, recomputation of system
peaks under aggregate response, alignment of induced reductions with grid stress, and cost
incidence under coincident-peak transmission allocation. Built on `cpalloc`.

## Installation

```bash
pip install ./packages/cpalloc ./packages/cpflex     # from a clone of the repository
```

Requires Python 3.11 or later. Optimization uses HiGHS through `highspy`.

## Modules

| Module | Contents |
|---|---|
| `cpflex.data` | Acquisition of public ERCOT, PUCT, EIA and NOAA files with SHA-256 manifests (`python -m cpflex.data.acquire`), parsers, and harmonized 15-minute tables (`python -m cpflex.data.build`) |
| `cpflex.events` | System demand proxy excluding exports and wholesale storage load, peak catalog with identification probabilities, stress indicators (gross and net load, price adders, scarcity prices, emergency operations, temperature) |
| `cpflex.forecast` | Climatology, threshold alert rule and scenario model on the day-ahead demand forecast; rolling-origin fits; Brier, log and calibration metrics |
| `cpflex.decide` | Staged information sets, incentive densities, the myopic rule (P6), receding-horizon linear and mixed-integer programs for deferrable workloads, monthly ledgers |
| `cpflex.flex` | Facility power with cooling and utilization, minimum-bill regimes, NCP capping curves and capturable depth |
| `cpflex.aggregate` | Recomputed monthly peaks under aggregate response, the load-duration bound (P7), the centralized benchmark, and the response-aware fixed point with convergence and cycle diagnostics |
| `cpflex.provenance` | Run records with configuration, code version, input and output digests |

## Example

```python
import numpy as np

from cpflex.decide.policies import incentive_density, myopic
from cpflex.flex.llmbd import capturable_depth

rate = 75_527.27  # 2026 ERCOT postage-stamp rate, USD per MW-year

# Expected incentive density under 12CP (N = 12 windows of k = 2 intervals) for intervals
# whose public peak probabilities are 0.5 %, 5 % and 40 %.
prob = np.array([0.005, 0.05, 0.40])
pi = incentive_density(prob, rate, n_peaks=12, k=2)
print(pi.round(0))  # USD/MWh

# Proposition P6: an interruptible load with computing worth 1,000 USD/MWh on a fixed-price
# contract curtails where the expected density exceeds that value.
print(myopic(pi, v=1_000.0))

# A covered new interconnection whose own peak is 95 % of contracted demand can lower its
# minimum bill only by capping that peak, by at most this share of contracted demand.
print(capturable_depth(0.95))
```

## Validation

- The myopic closed form equals the linear-program solution, enumeration equals the
  mixed-integer program, and simulated recomputed peaks never exceed the load-duration bound;
  these and the other analytical limits are listed in `results/validation/e18_report.json`.
- The system demand proxy is benchmarked against ERCOT's official 4CP intervals
  (`results/validation/e01_summary.json`).

```bash
pytest packages/cpflex/tests
```

## Limitations

- Load archetypes are scenario points within stated ranges; no facility's behavior is
  identified.
- Wholesale prices are exogenous except in labeled sensitivity analyses.
- Stress indicators are proxies for reliability value; avoided unserved energy and avoided
  transmission investment are outside the model.
- Threshold policies make the response-aware fixed point discontinuous; existence is not
  assumed and every run reports its status.

## License

BSD 3-Clause.
