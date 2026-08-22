"""The Scorecard Method (Bill Payne)."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider
from ..data import CompanyData
from ..types import CalcContext, Step, Valuation
from .base import Method

__all__ = ["Scorecard", "FACTORS"]

FACTORS: tuple[tuple[str, float, str], ...] = (
    ("management_team", 0.30, "Strength of the management team"),
    ("opportunity_size", 0.25, "Size of the opportunity"),
    ("product_technology", 0.15, "Product and technology"),
    ("competitive_environment", 0.10, "Competitive environment"),
    ("marketing_sales", 0.10, "Marketing, sales channels and partnerships"),
    ("additional_investment", 0.05, "Need for additional investment"),
    ("other", 0.05, "Other factors, such as early customer feedback"),
)
"""Payne's seven factors and their weights, which sum to 1.0."""

_TYPICAL_RANGE = (0.5, 1.5)
"""Payne's guidance keeps factor ratings within roughly ±50% of the average."""


class Scorecard(Method):
    """Value a pre-revenue company against what comparable ones are worth.

    Bill Payne's method starts from the average pre-money valuation of
    comparable early-stage companies in the same region and sector, then
    adjusts it by how the target compares on seven weighted factors.

    Rate each factor as a multiple of the average at ``scorecard.<factor>``:
    ``1.0`` is at par, ``1.25`` is 25% better than the comparable set, ``0.75``
    is 25% worse. Unrated factors count as at par, which is what the method
    intends — everything is relative to the average, so silence means average.

    ::

        {"company": {"sector": "saas", "region": "us"},
         "scorecard": {"management_team": 1.25, "opportunity_size": 1.5,
                       "product_technology": 1.0, "competitive_environment": 0.75}}

    The whole result rests on the comparable average, which comes from the
    benchmark provider. A method this simple is only as good as that figure.
    """

    id: ClassVar[str] = "scorecard"
    name: ClassVar[str] = "Scorecard Method"
    summary: ClassVar[str] = (
        "Adjusts the average pre-money valuation of comparable companies by seven "
        "weighted factors; for pre-revenue companies."
    )
    stage_fit: ClassVar[tuple[str, ...]] = ("pre_seed", "seed")
    requires: ClassVar[tuple[str, ...]] = ("company.sector",)
    recommends: ClassVar[tuple[str, ...]] = tuple(
        f"scorecard.{key}" for key, _, _ in FACTORS
    ) + ("company.region",)
    sources: ClassVar[tuple[str, ...]] = (
        "Bill Payne, 'Scorecard Valuation Methodology' (rev. 2019), "
        "Angel Capital Association",
    )

    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        sector = data.text("company.sector") or "other"
        region = data.text("company.region") or "global"

        base = benchmarks.seed_pre_money(sector, region)
        steps: list[Step] = [
            Step(
                label="Comparable pre-money average",
                value=base,
                detail=f"{sector} companies in {region}",
            )
        ]

        multiplier = 0.0
        unrated: list[str] = []
        out_of_range: list[str] = []

        for key, weight, label in FACTORS:
            rating = data.number(f"scorecard.{key}")
            if rating is None:
                rating = 1.0
                unrated.append(key)
                detail = f"weight {weight:.0%}, unrated so taken at par"
            else:
                rating = max(0.0, float(rating))
                detail = f"weight {weight:.0%} x rating {rating:.2f}"
                if not _TYPICAL_RANGE[0] <= rating <= _TYPICAL_RANGE[1]:
                    out_of_range.append(f"{key}={rating:.2f}")

            contribution = weight * rating
            multiplier += contribution
            steps.append(Step(label=label, value=contribution, detail=detail))

        value = base * multiplier
        steps.append(Step(label="Sum of weighted factors", value=multiplier,
                          detail="1.00 would be an average company"))
        steps.append(Step(label="Pre-money valuation", value=value,
                          detail="comparable average x weighted factors"))

        limitations = [
            "The result scales directly with the comparable average; an unrepresentative "
            "comparable set moves the answer one-for-one.",
            "Factor ratings are judgements about relative quality, not measurements.",
            "Designed for pre-revenue companies, so it reflects no financial performance.",
        ]
        if unrated:
            limitations.append(
                f"Factors taken at par because they were not rated: {', '.join(unrated)} "
                f"({sum(w for k, w, _ in FACTORS if k in unrated):.0%} of the weight)."
            )
        if out_of_range:
            limitations.append(
                f"Ratings outside Payne's usual 0.5–1.5 band: {', '.join(out_of_range)}."
            )

        # The band reflects ±10% on the weighted multiplier, standing in for
        # ordinary disagreement between two people scoring the same company.
        return Valuation(
            method=self.id,
            value=value,
            low=base * multiplier * 0.9,
            high=base * multiplier * 1.1,
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions={
                "comparable_pre_money": base,
                "sector": sector,
                "region": region,
                "weighted_multiplier": round(multiplier, 6),
            },
            limitations=tuple(limitations),
            sources=self.sources + benchmarks.sources(),
        )
