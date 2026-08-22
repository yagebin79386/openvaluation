"""The First Chicago Method."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider
from ..data import CompanyData
from ..types import CalcContext, MissingInput, Step, Valuation
from .base import Method

__all__ = ["FirstChicago", "SCENARIOS"]

SCENARIOS: tuple[tuple[str, str], ...] = (
    ("success", "Success — the plan works"),
    ("base", "Base case — the company does reasonably well"),
    ("failure", "Failure — the company does not work out"),
)

_PROBABILITY_TOLERANCE = 0.01


def _explicit_zero(company: CompanyData, key: str) -> bool:
    """Whether a scenario carries an explicit zero.

    A failure case worth nothing is a real, common input, but zero reads as
    "absent" everywhere else in the package. Here it has to count as supplied,
    or every sensible three-scenario model would look incomplete.
    """
    from ..data import as_number

    return any(
        as_number(company.get(f"scenarios.{key}.{part}")) is not None
        for part in ("value", "revenue")
    )


class FirstChicago(Method):
    """Weight three futures by how likely each one is.

    Single-point valuations hide the shape of venture outcomes, where most of
    the expected value sits in a small chance of a large result. The First
    Chicago method makes that explicit: value the company under a success, a
    base and a failure case, then weight by probability.

    Give each scenario a value and a probability::

        {"scenarios": {
            "success": {"value": 80_000_000, "probability": 0.15},
            "base":    {"value": 15_000_000, "probability": 0.35},
            "failure": {"value": 0,          "probability": 0.50}}}

    Or give each a revenue figure and let a multiple do the work::

        {"company": {"sector": "saas"},
         "scenarios": {
            "success": {"revenue": 10_000_000, "probability": 0.15},
            "base":    {"revenue": 2_000_000,  "probability": 0.35},
            "failure": {"revenue": 0,          "probability": 0.50}}}

    Probabilities must sum to 1. The method reports the spread between success
    and failure alongside the weighted figure, because that spread is the
    information a single number throws away.
    """

    id: ClassVar[str] = "first_chicago"
    name: ClassVar[str] = "First Chicago Method"
    summary: ClassVar[str] = (
        "Probability-weights a success, base and failure scenario into one expected value."
    )
    stage_fit: ClassVar[tuple[str, ...]] = ("seed", "series_a", "series_b")
    requires: ClassVar[tuple[str, ...]] = ()
    recommends: ClassVar[tuple[str, ...]] = tuple(
        f"scenarios.{key}.{part}"
        for key, _ in SCENARIOS
        for part in ("value", "probability")
    )
    sources: ClassVar[tuple[str, ...]] = (
        "First Chicago Venture Capital; described in Kenneth W. Rind, "
        "'The Role of Venture Capital in Corporate Development'",
    )

    def missing(self, data) -> tuple[str, ...]:
        from ..data import coerce

        company = coerce(data)
        gaps = list(super().missing(company))
        for key, _ in SCENARIOS:
            if not company.has(f"scenarios.{key}.probability"):
                gaps.append(f"scenarios.{key}.probability")
            if not (
                company.has(f"scenarios.{key}.value")
                or company.has(f"scenarios.{key}.revenue")
                # The failure case is legitimately worth zero, which reads as
                # absent everywhere else, so an explicit key counts as given.
                or _explicit_zero(company, key)
            ):
                gaps.append(f"scenarios.{key}.value|scenarios.{key}.revenue")
        return tuple(gaps)

    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        sector = data.text("company.sector") or "other"
        multiple = self._multiple(data, benchmarks, sector)

        steps: list[Step] = []
        values: dict[str, float] = {}
        probabilities: dict[str, float] = {}
        derived_any = False
        missing: list[str] = []

        for key, label in SCENARIOS:
            probability = data.rate(f"scenarios.{key}.probability")
            if probability is None:
                missing.append(f"scenarios.{key}.probability")
                continue

            value = data.number(f"scenarios.{key}.value")
            if value is None:
                revenue = data.number(f"scenarios.{key}.revenue")
                if revenue is None:
                    missing.append(f"scenarios.{key}.value")
                    continue
                value = revenue * multiple
                derived_any = True
                detail = (
                    f"p={probability:.0%}, {revenue:,.0f} revenue x {multiple:.1f} multiple"
                )
            else:
                detail = f"p={probability:.0%}"

            values[key] = value
            probabilities[key] = probability
            steps.append(Step(label=label, value=value, detail=detail))

        if missing:
            raise MissingInput(
                self.id,
                missing,
                "each scenario needs a probability and either a value or a revenue figure",
            )

        total_probability = sum(probabilities.values())
        if abs(total_probability - 1.0) > _PROBABILITY_TOLERANCE:
            raise ValueError(
                f"scenario probabilities must sum to 1, got {total_probability:.3f}"
            )

        expected = sum(values[key] * probabilities[key] for key in values)
        for key, label in SCENARIOS:
            steps.append(
                Step(
                    label=f"{key.title()} contribution",
                    value=values[key] * probabilities[key],
                    detail=f"{values[key]:,.0f} x {probabilities[key]:.0%}",
                )
            )
        steps.append(Step(label="Expected value", value=expected,
                          detail="probability-weighted across scenarios"))

        success, failure = values["success"], values["failure"]
        limitations = [
            "The answer is only as good as the three probabilities, which are estimates "
            "about the future and are rarely tested against outcomes.",
            f"The scenarios span {failure:,.0f} to {success:,.0f}; the weighted figure is "
            "an expectation, not a value anyone will transact at.",
            "Three scenarios stand in for a continuous distribution, so the tails are coarse.",
        ]
        if derived_any:
            limitations.append(
                f"Some scenario values were derived by applying a {multiple:.1f}x revenue "
                "multiple, which assumes the same multiple holds in every future."
            )
        if probabilities["success"] > 0.5:
            limitations.append(
                f"A {probabilities['success']:.0%} probability of the success case is far above "
                "observed venture outcomes; check that it is deliberate."
            )

        return Valuation(
            method=self.id,
            value=expected,
            low=values["failure"],
            high=values["success"],
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions={
                "scenario_values": values,
                "probabilities": probabilities,
                "revenue_multiple": multiple if derived_any else None,
            },
            limitations=tuple(limitations),
            sources=self.sources + (benchmarks.sources() if derived_any else ()),
        )

    @staticmethod
    def _multiple(data: CompanyData, benchmarks: BenchmarkProvider, sector: str) -> float:
        supplied = data.number("scenarios.multiple")
        if supplied is not None:
            return supplied
        needs_multiple = any(
            data.number(f"scenarios.{key}.value") is None
            and data.number(f"scenarios.{key}.revenue") is not None
            for key, _ in SCENARIOS
        )
        if not needs_multiple:
            return 0.0
        return benchmarks.multiple(sector, "revenue").p50
