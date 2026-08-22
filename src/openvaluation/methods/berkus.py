"""The Berkus Method."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider
from ..data import CompanyData
from ..types import CalcContext, Step, Valuation
from .base import Method

__all__ = ["Berkus", "ELEMENTS"]

ELEMENTS: tuple[tuple[str, str], ...] = (
    ("sound_idea", "Sound idea — basic value, product risk"),
    ("prototype", "Prototype — technology risk"),
    ("management_team", "Quality management team — execution risk"),
    ("strategic_relationships", "Strategic relationships — market risk"),
    ("product_rollout", "Product rollout or sales — production risk"),
)
"""The five risk elements, each worth up to the per-element cap."""

# How far along a product has to be before the prototype element scores full
# credit, used only when no explicit rating is given.
_STAGE_CREDIT = {
    "idea": 0.0,
    "concept": 0.0,
    "design": 0.25,
    "prototype": 0.75,
    "mvp": 1.0,
    "beta": 1.0,
    "launched": 1.0,
    "live": 1.0,
    "scaling": 1.0,
}


class Berkus(Method):
    """Value a pre-revenue company by how much risk it has retired.

    Dave Berkus's method assigns up to a fixed amount for each of five risk
    elements, and adds them. It deliberately produces a capped figure: five
    elements at 500,000 each cap a pre-revenue company at 2.5 million, which is
    the point — it is a sanity bound for companies with no financials to
    discount, not a growth model.

    Score each element from 0.0 to 1.0 at ``berkus.<element>``, where 1.0 means
    the risk is fully retired. Anything above 1 is read as a percentage, so
    ``80`` and ``0.8`` mean the same thing::

        {"berkus": {"sound_idea": 1.0, "prototype": 0.75,
                    "management_team": 0.5, "strategic_relationships": 0.0,
                    "product_rollout": 0.25}}

    Scoring is a judgement, and the method exists to record it, not to make it.
    An unscored element counts as zero, except ``prototype``, which falls back
    to ``product.stage`` when that is given.

    Berkus set the per-element cap for a US early-stage market and has since
    noted it should move with the market being valued. Override it with
    ``Berkus(cap_per_element=...)`` rather than treating 500,000 as a law.
    """

    id: ClassVar[str] = "berkus"
    name: ClassVar[str] = "Berkus Method"
    summary: ClassVar[str] = (
        "Adds a capped amount for each of five retired risks; for pre-revenue companies."
    )
    stage_fit: ClassVar[tuple[str, ...]] = ("pre_seed", "seed")
    requires: ClassVar[tuple[str, ...]] = ()
    recommends: ClassVar[tuple[str, ...]] = tuple(
        f"berkus.{key}" for key, _ in ELEMENTS
    ) + ("product.stage",)
    sources: ClassVar[tuple[str, ...]] = (
        "Dave Berkus, 'The Berkus Method: Valuing an Early Stage Investment' "
        "(berkonomics.com)",
    )

    def __init__(self, cap_per_element: float = 500_000.0) -> None:
        if cap_per_element <= 0:
            raise ValueError("cap_per_element must be > 0")
        self.cap_per_element = float(cap_per_element)

    @property
    def cap(self) -> float:
        """The most this method will produce: five elements at full credit."""
        return self.cap_per_element * len(ELEMENTS)

    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        steps: list[Step] = []
        assumptions: dict[str, object] = {"cap_per_element": self.cap_per_element}
        unscored: list[str] = []
        total = 0.0

        for key, label in ELEMENTS:
            rating = data.rate(f"berkus.{key}")
            detail = ""

            if rating is None and key == "prototype":
                rating, detail = self._from_product_stage(data)

            if rating is None:
                rating = 0.0
                unscored.append(key)
                detail = "not scored, counted as zero"

            rating = min(max(rating, 0.0), 1.0)
            contribution = rating * self.cap_per_element
            total += contribution
            steps.append(Step(label=label, value=contribution, detail=detail or f"rating {rating:.2f}"))

        steps.append(Step(label="Pre-money valuation", value=total, detail="sum of five elements"))

        limitations = [
            "Berkus caps pre-revenue value and ignores market size, growth and financials.",
            f"Ratings are judgements, not measurements; this run capped at {self.cap:,.0f}.",
        ]
        if unscored:
            limitations.append(
                f"Unscored elements counted as zero: {', '.join(unscored)}. "
                "The figure is a floor, not an estimate."
            )
        if data.has("financials.revenue.arr") or data.has("financials.revenue.annual"):
            limitations.append(
                "This company reports revenue; Berkus was designed for pre-revenue "
                "companies and a revenue-based method will usually say more."
            )

        # Berkus produces a single figure. The band reflects one element of
        # scoring disagreement in either direction, not a modelled distribution.
        margin = self.cap_per_element
        return Valuation(
            method=self.id,
            value=total,
            low=max(0.0, total - margin),
            high=min(self.cap, total + margin),
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions=assumptions,
            limitations=tuple(limitations),
            sources=self.sources,
        )

    @staticmethod
    def _from_product_stage(data: CompanyData) -> tuple[float | None, str]:
        stage = data.text("product.stage")
        if stage in _STAGE_CREDIT:
            credit = _STAGE_CREDIT[stage]
            return credit, f"inferred from product stage {stage!r}"
        return None, ""
