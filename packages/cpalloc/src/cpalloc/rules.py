"""Rule specifications.

A rule specification is a YAML document whose every computational field either cites a
clause of a source in the regulatory register or names an interpretation. Two document
kinds exist: coincident-peak allocation rules (:class:`CoincidentPeakRule`) and minimum
billing demand rules (:class:`MinimumBillingDemandRule`). Unknown keys are rejected so that
a misspelled field cannot silently fall back to a default.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from cpalloc.errors import RuleSpecError
from cpalloc.units import INTERVAL_MIN


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Citation(_Frozen):
    register_id: str
    clause: str
    page: str | None = None
    status: str


class Sourced(_Frozen):
    """A value with either a citation or an interpretation identifier."""

    value: str | int | float
    citation: str | None = None
    interpretation: str | None = None
    status: str | None = None


class BillingPeriod(_Frozen):
    start_month_day: str | None = None
    end_month_day: str | None = None
    months: list[int] | None = None
    local_timezone: str

    @model_validator(mode="after")
    def _one_form(self) -> BillingPeriod:
        has_span = self.start_month_day is not None and self.end_month_day is not None
        if has_span == (self.months is not None):
            raise ValueError("give either start/end month-day or a list of months")
        return self


class IntervalSpec(_Frozen):
    length_min: int = Field(gt=0)
    rolling_step_min: int = Field(gt=0)
    alignment: str
    citation: str | None = None
    status: str | None = None

    @model_validator(mode="after")
    def _grid(self) -> IntervalSpec:
        if self.length_min % INTERVAL_MIN or self.rolling_step_min % INTERVAL_MIN:
            raise ValueError("window length and step must be multiples of 15 minutes")
        return self

    @property
    def intervals_per_window(self) -> int:
        return self.length_min // INTERVAL_MIN

    @property
    def step_intervals(self) -> int:
        return self.rolling_step_min // INTERVAL_MIN


class PeakSelection(_Frozen):
    """Which windows set the determinant.

    ``scope: month`` (the ERCOT form) takes ``peaks_per_month`` windows in each listed month.
    ``scope: period`` takes the ``peaks_per_period`` highest windows over all listed months, as in
    PJM's summer five coincident peaks; ``one_per_local_day`` keeps at most one window per local
    calendar day (a daily-peak rule), and ``day_filter`` restricts candidates to weekdays or to
    weekdays that are not NERC (or federal) holidays.
    """

    months: list[int]
    scope: Literal["month", "period"] = "month"
    peaks_per_month: int = Field(default=1, ge=1)
    peaks_per_period: int | None = Field(default=None, ge=1)
    one_per_local_day: bool = False
    day_filter: Sourced | None = None
    quantity: str
    exclusions: list[str] = []
    measurement_basis: Sourced
    tie_rule: Sourced
    straddle_rule: Sourced | None = None

    @model_validator(mode="after")
    def _values(self) -> PeakSelection:
        if not self.months or any(m < 1 or m > 12 for m in self.months):
            raise ValueError("months must be calendar months 1-12")
        if len(set(self.months)) != len(self.months):
            raise ValueError("months must not repeat")
        if self.tie_rule.value not in ("earliest",):
            raise ValueError(f"unsupported tie rule {self.tie_rule.value!r}")
        if self.straddle_rule is not None and self.straddle_rule.value not in (
            "month_of_window_start",
            "exclude",
        ):
            raise ValueError(f"unsupported straddle rule {self.straddle_rule.value!r}")
        if (self.scope == "period") != (self.peaks_per_period is not None):
            raise ValueError("peaks_per_period is required with scope: period and only then")
        if self.day_filter is not None and self.day_filter.value not in (
            "weekdays",
            "nerc_non_holiday_weekdays",
            "federal_non_holiday_weekdays",
        ):
            raise ValueError(f"unsupported day filter {self.day_filter.value!r}")
        return self


class DeterminantSpec(_Frozen):
    level: Literal["dsp", "customer"]
    aggregation: Literal["mean"]
    includes: list[str] = []
    citation: str | None = None


class RateSpec(_Frozen):
    numerator: Literal["tcos"]
    denominator: Literal["sum_dsp_billing_demand", "ercot_4cp"]
    conversion: str | None = None
    lag_years: int = 1
    citation: str | None = None
    status: str | None = None


class CoincidentPeakRule(_Frozen):
    """Peak selection, coincident determinant and rate rule (4CP, 12CP or hypothetical)."""

    rule_id: str
    status: Literal["adopted", "superseded", "proposed", "hypothetical"]
    jurisdiction: str
    title: str
    citations: list[Citation]
    vintage: dict[str, Any] = {}
    billing_period: BillingPeriod
    interval: IntervalSpec
    peak_selection: PeakSelection
    determinant: DeterminantSpec
    adjustments: dict[str, Any] = {}
    rate: RateSpec | None = None
    interpretations: list[str] = []

    @property
    def n_peaks(self) -> int:
        ps = self.peak_selection
        if ps.scope == "period":
            assert ps.peaks_per_period is not None
            return ps.peaks_per_period
        return len(ps.months) * ps.peaks_per_month

    @property
    def straddle(self) -> str:
        sr = self.peak_selection.straddle_rule
        return "month_of_window_start" if sr is None else str(sr.value)


class FloorTerm(_Frozen):
    basis: Literal["contracted_peak_demand", "ncp", "cp12"]
    coefficient: float = Field(gt=0)
    citation: str
    period: str | None = None
    resolution: dict[str, Any] | None = None


class NewInterconnectionFloor(_Frozen):
    combine: Literal["max"]
    terms: list[FloorTerm]


class ExpansionFloor(_Frozen):
    formula: str
    contracted_peak_demand_basis: dict[str, Any]
    citation: str
    cpd_coefficient: float = Field(gt=0)


class Floors(_Frozen):
    new_interconnection: NewInterconnectionFloor
    expansion: ExpansionFloor


class MinimumBillingDemandRule(_Frozen):
    """Large load minimum billing demand rule (§25.193(f))."""

    rule_id: str
    status: Literal["adopted", "superseded", "proposed", "hypothetical"]
    jurisdiction: str
    title: str
    citations: list[Citation]
    applicability: dict[str, Any]
    floors: Floors
    duration: dict[str, Any]
    financial_security: dict[str, Any] = {}
    billing: dict[str, Any] = {}
    interpretations: list[str] = []

    def term(self, basis: str) -> FloorTerm:
        for t in self.floors.new_interconnection.terms:
            if t.basis == basis:
                return t
        raise RuleSpecError(f"{self.rule_id} has no floor term with basis {basis!r}")


RuleSpec = CoincidentPeakRule | MinimumBillingDemandRule


def parse(document: dict[str, Any]) -> RuleSpec:
    """Validate a parsed YAML document as a rule specification."""
    try:
        if "floors" in document:
            return MinimumBillingDemandRule.model_validate(document)
        return CoincidentPeakRule.model_validate(document)
    except ValidationError as exc:
        name = document.get("rule_id", "<unnamed>")
        raise RuleSpecError(f"invalid rule specification {name}: {exc}") from exc


def load(path: str | Path) -> RuleSpec:
    """Load and validate a rule specification from a YAML file."""
    with Path(path).open(encoding="utf-8") as fh:
        document = yaml.safe_load(fh)
    if not isinstance(document, dict):
        raise RuleSpecError(f"{path} does not contain a mapping")
    return parse(document)


def load_cp(path: str | Path) -> CoincidentPeakRule:
    """Load a coincident-peak rule, raising if the file holds another kind."""
    rule = load(path)
    if not isinstance(rule, CoincidentPeakRule):
        raise RuleSpecError(f"{path} is not a coincident-peak rule")
    return rule


def load_floor(path: str | Path) -> MinimumBillingDemandRule:
    """Load a minimum billing demand rule, raising if the file holds another kind."""
    rule = load(path)
    if not isinstance(rule, MinimumBillingDemandRule):
        raise RuleSpecError(f"{path} is not a minimum billing demand rule")
    return rule


BUNDLED_DIR = Path(__file__).resolve().parent / "rulespecs"


def bundled(name: str) -> Path:
    """Path of a rule specification shipped with the package, such as ``ercot_12cp_2026``.

    The bundled files are copies of the repository's ``specs/rules`` documents; the test suite
    checks that the two are identical.
    """
    path = BUNDLED_DIR / (name if name.endswith(".yaml") else f"{name}.yaml")
    if not path.is_file():
        available = sorted(p.stem for p in BUNDLED_DIR.glob("*.yaml"))
        raise RuleSpecError(f"no bundled rule specification {name!r}; available: {available}")
    return path
