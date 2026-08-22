"""Core result types.

Every valuation returns a :class:`Valuation`: a range, the steps that produced
it, the assumptions it rested on, and what it cannot tell you. A number without
those four things is not reviewable, and an unreviewable valuation is not worth
much to the person who has to defend it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

__all__ = [
    "Step",
    "Valuation",
    "CalcContext",
    "ValuationError",
    "MissingInput",
    "format_number",
]


class ValuationError(Exception):
    """A valuation could not be produced."""


class MissingInput(ValuationError):
    """A required input was absent or unusable.

    Carries the field paths at fault so a caller can ask for exactly what is
    missing rather than re-running to discover the next gap.
    """

    def __init__(self, method: str, paths: Sequence[str], detail: str = "") -> None:
        self.method = method
        self.paths = tuple(paths)
        self.detail = detail
        missing = ", ".join(self.paths)
        message = f"{method} needs {missing}"
        if detail:
            message = f"{message} ({detail})"
        super().__init__(message)


def format_number(value: float) -> str:
    """Render a step value the way a reader expects to see it.

    Amounts get thousands separators and no decimals; rates, multiples and
    weights keep four significant digits. Without the split, general formatting
    turns 500000 into ``5e+05``, which is unreadable in a valuation.
    """
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    return f"{value:.4g}"


@dataclass(frozen=True)
class Step:
    """One line of the arithmetic, in the order it was performed."""

    label: str
    value: float
    detail: str = ""

    def __post_init__(self) -> None:
        # Six places is far below anything a step means and far above binary
        # noise, so this clears artifacts like 1.1750000000000003 without
        # touching a rate or a multiplier anyone wrote down.
        object.__setattr__(self, "value", round(float(self.value), 6))

    def __str__(self) -> str:
        rendered = f"{self.label}: {format_number(self.value)}"
        return f"{rendered}  — {self.detail}" if self.detail else rendered

    def as_dict(self) -> dict[str, Any]:
        return {"label": self.label, "value": self.value, "detail": self.detail}


@dataclass(frozen=True)
class Valuation:
    """The output of one valuation method."""

    method: str
    """Registry id of the method, such as ``"berkus"``."""

    value: float
    """Point estimate, in ``currency``."""

    low: float
    high: float
    """Range around the estimate. Methods that cannot justify a range set both to ``value``."""

    currency: str = "USD"

    steps: tuple[Step, ...] = ()
    """The arithmetic, in order, so the number can be re-derived by hand."""

    assumptions: Mapping[str, Any] = field(default_factory=dict)
    """Every value the method supplied rather than read from the company data."""

    limitations: tuple[str, ...] = ()
    """What this figure does not account for. Never empty in practice."""

    inputs_used: tuple[str, ...] = ()
    """Field paths actually read, for auditing which data drove the result."""

    sources: tuple[str, ...] = ()
    """Citations for the method and for any benchmark data it used."""

    def __post_init__(self) -> None:
        # Multiplying a comparable average by a weighted sum leaves binary
        # residue: 5,875,000.000000001. Formatted output hid it, but as_dict()
        # and the agent tools hand callers the raw float, and a valuation
        # quoted to nine decimal places reads as a bug. Rounding to cents is
        # below any meaningful precision here and monotonic, so it cannot
        # invert the range checked next.
        for money in ("value", "low", "high"):
            object.__setattr__(self, money, round(float(getattr(self, money)), 2))

        if self.low > self.high:
            raise ValueError(f"{self.method}: low ({self.low}) exceeds high ({self.high})")

    @property
    def spread(self) -> float:
        """Width of the range as a fraction of the point estimate."""
        if self.value == 0:
            return 0.0
        return (self.high - self.low) / self.value

    def explain(self) -> str:
        """A plain-text derivation, suitable for a report appendix."""
        lines = [f"{self.method}: {self.value:,.0f} {self.currency} "
                 f"(range {self.low:,.0f}–{self.high:,.0f})", ""]
        if self.steps:
            lines.append("Steps")
            lines += [f"  {index}. {step}" for index, step in enumerate(self.steps, 1)]
            lines.append("")
        if self.assumptions:
            lines.append("Assumptions")
            lines += [f"  {key}: {value}" for key, value in self.assumptions.items()]
            lines.append("")
        if self.limitations:
            lines.append("Limitations")
            lines += [f"  - {item}" for item in self.limitations]
            lines.append("")
        if self.sources:
            lines.append("Sources")
            lines += [f"  - {item}" for item in self.sources]
        return "\n".join(lines).rstrip()

    def as_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "value": self.value,
            "low": self.low,
            "high": self.high,
            "currency": self.currency,
            "steps": [step.as_dict() for step in self.steps],
            "assumptions": dict(self.assumptions),
            "limitations": list(self.limitations),
            "inputs_used": list(self.inputs_used),
            "sources": list(self.sources),
        }


@dataclass(frozen=True)
class CalcContext:
    """Settings that apply across methods.

    ``as_of`` fixes the clock. Methods that age data — a funding round from
    eighteen months ago, a stale revenue figure — read it instead of calling
    ``now()``, so the same inputs always produce the same output.
    """

    currency: str = "USD"
    as_of: Any = None
    """A ``date``. ``None`` means today, which makes results non-reproducible."""

    def today(self) -> Any:
        from datetime import date

        return self.as_of or date.today()
