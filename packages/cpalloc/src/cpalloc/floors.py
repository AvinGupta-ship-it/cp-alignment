"""Large load minimum billing demand (§25.193(f)(2))."""

from __future__ import annotations

from dataclasses import dataclass

from cpalloc.errors import RuleSpecError
from cpalloc.rules import MinimumBillingDemandRule


@dataclass(frozen=True)
class FloorResult:
    """A minimum billing demand with its terms and the binding term(s)."""

    value: float
    terms: dict[str, float]
    binding: tuple[str, ...]

    @property
    def excess_over_cp12(self) -> float:
        return self.value - self.terms["cp12"]


def _binding(terms: dict[str, float], value: float, rtol: float = 1e-12) -> tuple[str, ...]:
    scale = max(abs(value), 1.0)
    return tuple(k for k, v in terms.items() if abs(v - value) <= rtol * scale)


def llmbd_new_interconnection(
    rule: MinimumBillingDemandRule,
    *,
    contracted_peak_demand: float,
    ncp: float,
    cp12: float,
) -> FloorResult:
    """LLMBD of a new interconnection: the maximum of the rule's coefficient-weighted terms."""
    if min(contracted_peak_demand, ncp, cp12) < 0:
        raise RuleSpecError("demands must be non-negative")
    basis_values = {"contracted_peak_demand": contracted_peak_demand, "ncp": ncp, "cp12": cp12}
    terms: dict[str, float] = {
        str(t.basis): t.coefficient * basis_values[t.basis]
        for t in rule.floors.new_interconnection.terms
    }
    if "cp12" not in terms:
        raise RuleSpecError(f"{rule.rule_id}: new-interconnection floor lacks the 12CP term")
    value = max(terms.values())
    return FloorResult(value=value, terms=terms, binding=_binding(terms, value))


def llmbd_expansion(
    rule: MinimumBillingDemandRule,
    *,
    cp12: float,
    contracted_peak_demand_basis: float,
    total_interconnection_capacity: float,
) -> FloorResult:
    """LLMBD of an expansion: max(cp12, min(TIC, cp12 + c * CPD basis)).

    Whether the contracted peak demand basis is the incremental or total contracted peak
    demand is interpretation I-04; the caller supplies the chosen basis.
    """
    if min(cp12, contracted_peak_demand_basis, total_interconnection_capacity) < 0:
        raise RuleSpecError("demands must be non-negative")
    c = rule.floors.expansion.cpd_coefficient
    capped = min(total_interconnection_capacity, cp12 + c * contracted_peak_demand_basis)
    terms = {"cp12": cp12, "capped_cp12_plus_cpd": capped}
    value = max(cp12, capped)
    return FloorResult(value=value, terms=terms, binding=_binding(terms, value))
