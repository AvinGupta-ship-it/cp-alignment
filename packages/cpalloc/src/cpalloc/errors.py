"""Typed exceptions raised by cpalloc."""

from __future__ import annotations


class CpallocError(Exception):
    """Base class for all cpalloc errors."""


class RuleSpecError(CpallocError):
    """A rule specification is malformed, inconsistent or used outside its scope."""


class DataCompletenessError(CpallocError):
    """A demand series is irregular, has gaps, or does not cover the required period."""


class ReconciliationError(CpallocError):
    """Allocated charges do not reconcile to the revenue requirement within tolerance."""
