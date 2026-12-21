"""Pre-implementation numerical checks of Propositions P2, P3 and P5.

See docs/specs/MATHEMATICAL_FRAMEWORK.md, section 11. These checks use synthetic
paths only; they verify algebraic properties of the adopted rule structure and
carry no empirical content.
"""

from __future__ import annotations

import numpy as np

INTERVALS_PER_YEAR = 35_040  # 15-minute intervals in a non-leap year
RATE_USD_PER_MW_YR = 75_527.27  # 2026 ERCOT postage-stamp rate, PUCT Docket 59080


def twelve_cp_demand(load: np.ndarray, system: np.ndarray) -> float:
    """Mean customer demand over the twelve monthly 30-minute system peak windows.

    Windows start at every 15-minute boundary (16 TAC 25.192(b)(6)); months are
    approximated by twelve equal blocks, which does not affect the inequality tested.
    """
    load_w = 0.5 * (load[:-1] + load[1:])
    system_w = 0.5 * (system[:-1] + system[1:])
    months = np.array_split(np.arange(system_w.size), 12)
    return float(np.mean([load_w[m[np.argmax(system_w[m])]] for m in months]))


def check_p2(n_trials: int, rng: np.random.Generator) -> int:
    """Count trials in which the 12CP term strictly determines the LLMBD (P2 predicts zero)."""
    violations = 0
    t = np.arange(INTERVALS_PER_YEAR)
    for _ in range(n_trials):
        load = np.clip(rng.normal(90.0, 8.0, t.size) + 5.0 * np.sin(2 * np.pi * t / 96), 0.0, 120.0)
        system = rng.normal(60_000.0, 8_000.0, t.size)
        cpd = rng.uniform(80.0, 130.0)
        ncp_15min = load.max()
        cp12 = twelve_cp_demand(load, system)
        if cp12 > max(0.85 * cpd, ncp_15min):
            violations += 1
    return violations


def check_p5_revenue_identity(rng: np.random.Generator) -> float:
    """Absolute revenue residual when LLMBD adjustments enter the rate denominator."""
    tcos = 6.0e9
    base_kw = rng.uniform(1.0, 500.0, 50) * 1_000.0
    floors_kw = np.where(rng.random(50) < 0.2, base_kw * rng.uniform(1.0, 1.6, 50), base_kw)
    billing_kw = np.maximum(base_kw, floors_kw)
    rate = tcos / billing_kw.sum()
    return float(abs(np.sum(rate * billing_kw) - tcos))


def check_p3_incentive_mass(
    rng: np.random.Generator, peaks: int = 12, windows: int = 2_920
) -> float:
    """Total expected incentive mass (USD/kW-yr) under arbitrary peak-location beliefs."""
    rate_kw = RATE_USD_PER_MW_YR / 1_000.0
    beliefs = rng.dirichlet(np.ones(windows), size=peaks)
    return float((rate_kw / peaks * beliefs).sum())


def main() -> None:
    rng = np.random.default_rng(7)
    print("P2 violations:", check_p2(2_000, rng))
    print("P5 revenue residual (USD):", check_p5_revenue_identity(rng))
    print("P3 expected incentive mass (USD/kW-yr):", check_p3_incentive_mass(rng))
    for label, hours in [
        ("4CP, perfect foresight", 1.0),
        ("12CP, perfect foresight", 6.0),
        ("NCP cap, flat load", 8_760.0),
    ]:
        print(f"Break-even net compute value, {label}: {RATE_USD_PER_MW_YR / hours:,.0f} USD/MWh")


if __name__ == "__main__":
    main()
