"""Risk Factor Summation."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider
from ..data import CompanyData
from ..types import CalcContext, Step, Valuation
from .base import Method

__all__ = ["RiskFactorSummation", "RISK_FACTORS"]

RISK_FACTORS: tuple[tuple[str, str], ...] = (
    ("management", "Management"),
    ("stage", "Stage of the business"),
    ("legislation", "Legislation and political risk"),
    ("manufacturing", "Manufacturing risk"),
    ("sales_marketing", "Sales and marketing risk"),
    ("funding", "Funding and capital-raising risk"),
    ("competition", "Competition risk"),
    ("technology", "Technology risk"),
    ("litigation", "Litigation risk"),
    ("international", "International risk"),
    ("reputation", "Reputation risk"),
    ("exit_potential", "Potential for a lucrative exit"),
)
"""The twelve risks, each rated from -2 to +2."""

_RATING_LABELS = {
    2: "very positive",
    1: "positive",
    0: "neutral",
    -1: "negative",
    -2: "very negative",
}

_MIN_RATING, _MAX_RATING = -2, 2


class RiskFactorSummation(Method):
    """Adjust a comparable average up or down across twelve categories of risk.

    Where Scorecard weights a handful of quality factors, Risk Factor Summation
    walks a longer checklist and moves the valuation by a fixed step for each.
    Its value is breadth: it forces attention onto risks — litigation,
    legislation, international exposure — that quality-focused methods skip.

    Rate each factor at ``risk.<factor>`` as an integer from -2 to +2, where
    +2 is very positive for the company and -2 is very negative::

        {"company": {"sector": "saas"},
         "risk": {"management": 2, "competition": -1, "technology": 1,
                  "litigation": 0, "exit_potential": 2}}

    Each step moves the valuation by ``step`` (250,000 by default). Unrated
    factors count as neutral. Twelve factors at ±2 bound the adjustment at
    ±24 steps, so with the default step the method can at most move a
    comparable average by ±6,000,000.
    """

    id: ClassVar[str] = "risk_factor_summation"
    name: ClassVar[str] = "Risk Factor Summation"
    summary: ClassVar[str] = (
        "Adjusts a comparable average by a fixed step for each of twelve rated risks; "
        "for pre-revenue companies."
    )
    stage_fit: ClassVar[tuple[str, ...]] = ("pre_seed", "seed")
    requires: ClassVar[tuple[str, ...]] = ("company.sector",)
    recommends: ClassVar[tuple[str, ...]] = tuple(
        f"risk.{key}" for key, _ in RISK_FACTORS
    ) + ("company.region",)
    sources: ClassVar[tuple[str, ...]] = (
        "Ohio TechAngel Funds, 'Risk Factor Summation Method', as described in "
        "the Bill Payne valuation worksheets",
    )

    def __init__(self, step: float = 250_000.0) -> None:
        if step <= 0:
            raise ValueError("step must be > 0")
        self.step = float(step)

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

        total_rating = 0
        unrated: list[str] = []
        clamped: list[str] = []

        for key, label in RISK_FACTORS:
            raw = data.number(f"risk.{key}")
            if raw is None:
                unrated.append(key)
                steps.append(Step(label=label, value=0.0, detail="unrated, treated as neutral"))
                continue

            rating = int(round(raw))
            if rating != raw or not _MIN_RATING <= rating <= _MAX_RATING:
                clamped.append(f"{key}={raw:g}")
            rating = max(_MIN_RATING, min(_MAX_RATING, rating))

            total_rating += rating
            steps.append(
                Step(
                    label=label,
                    value=rating * self.step,
                    detail=f"{rating:+d} ({_RATING_LABELS[rating]})",
                )
            )

        adjustment = total_rating * self.step
        value = base + adjustment

        steps.append(Step(label="Net risk rating", value=float(total_rating),
                          detail=f"sum across {len(RISK_FACTORS)} factors"))
        steps.append(Step(label="Total adjustment", value=adjustment,
                          detail=f"{total_rating:+d} x {self.step:,.0f}"))
        steps.append(Step(label="Pre-money valuation", value=value,
                          detail="comparable average plus adjustment"))

        limitations = [
            "The result scales directly with the comparable average.",
            "Every risk moves the valuation by the same fixed step, so the method treats "
            "litigation risk and management risk as equally consequential.",
            "Ratings are judgements, not measurements.",
        ]
        if unrated:
            limitations.append(
                f"{len(unrated)} of {len(RISK_FACTORS)} factors were unrated and treated as "
                f"neutral: {', '.join(unrated)}."
            )
        if clamped:
            limitations.append(
                f"Ratings outside the -2..+2 scale were clamped: {', '.join(clamped)}."
            )
        if value <= 0:
            limitations.append(
                "Risk adjustments drove the valuation to zero or below, which usually means "
                "the comparable average is wrong for this company rather than that it is worthless."
            )

        # Enough negative ratings can drive the raw figure below zero. Floor the
        # whole band together, not just the point estimate, or the range inverts.
        return Valuation(
            method=self.id,
            value=max(0.0, value),
            low=max(0.0, value - self.step),
            high=max(0.0, value + self.step),
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions={
                "comparable_pre_money": base,
                "step": self.step,
                "net_rating": total_rating,
                "sector": sector,
                "region": region,
            },
            limitations=tuple(limitations),
            sources=self.sources + benchmarks.sources(),
        )
