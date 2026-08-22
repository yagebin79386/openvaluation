"""The Venture Capital Method."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider, UnknownBenchmark
from ..data import CompanyData
from ..types import CalcContext, MissingInput, Step, Valuation
from .base import Method

__all__ = ["VCMethod"]

_DEFAULT_YEARS = 5


class VCMethod(Method):
    """Work backwards from what the company might sell for.

    Sahlman's method asks what an investor needs rather than what the company
    is worth today: project a value at exit, discount it at the rate the fund
    underwrites to, and subtract the money going in.

    ::

        post_money = exit_value / (1 + rate) ** years
        pre_money  = post_money - investment

    Supply the exit value directly at ``exit.value``, or give a metric and let
    the method apply a multiple::

        {"company": {"sector": "saas", "stage": "seed"},
         "exit": {"revenue": 40_000_000, "years": 5},
         "funding": {"round_size": 2_000_000}}

    The discount rate comes from the benchmark provider by stage unless you set
    ``exit.discount_rate``. These rates are high — 40% to 70% — because they
    price a portfolio in which most companies return nothing, not because
    anyone expects that return from this company.

    Expected dilution from later rounds, set at ``exit.dilution`` as a fraction,
    reduces the present value by the share today's investor will not still own
    at exit.
    """

    id: ClassVar[str] = "vc_method"
    name: ClassVar[str] = "Venture Capital Method"
    summary: ClassVar[str] = (
        "Discounts a projected exit value back to today at a venture rate of return."
    )
    stage_fit: ClassVar[tuple[str, ...]] = ("seed", "series_a", "series_b")
    requires: ClassVar[tuple[str, ...]] = ()
    recommends: ClassVar[tuple[str, ...]] = (
        "exit.value",
        "exit.revenue",
        "exit.multiple",
        "exit.years",
        "exit.discount_rate",
        "exit.dilution",
        "company.sector",
        "company.stage",
        "funding.round_size",
    )
    sources: ClassVar[tuple[str, ...]] = (
        "William A. Sahlman, 'A Method for Valuing High-Risk, Long-Term Investments: "
        "The Venture Capital Method', Harvard Business School 9-288-006",
    )

    def missing(self, data) -> tuple[str, ...]:
        from ..data import coerce

        company = coerce(data)
        gaps = list(super().missing(company))
        if not (company.has("exit.value") or company.has("exit.revenue")):
            gaps.append("exit.value|exit.revenue")
        return tuple(gaps)

    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        steps: list[Step] = []
        limitations: list[str] = []
        sector = data.text("company.sector") or "other"
        stage = data.text("company.stage") or "seed"

        exit_value, exit_detail, multiple_used = self._exit_value(data, benchmarks, sector)
        steps.append(Step(label="Exit value", value=exit_value, detail=exit_detail))

        years = int(data.number("exit.years", _DEFAULT_YEARS))
        if years <= 0:
            raise ValueError("exit.years must be > 0")

        rate = data.rate("exit.discount_rate")
        if rate is None:
            try:
                rate = benchmarks.discount_rate(stage)
            except UnknownBenchmark as exc:
                raise MissingInput(
                    self.id,
                    ["exit.discount_rate"],
                    f"no rate for stage {stage!r} and none supplied ({exc})",
                ) from exc
            rate_detail = f"benchmark rate for {stage}"
        else:
            rate_detail = "supplied"
        if rate <= -1:
            raise ValueError("exit.discount_rate must be greater than -1")

        discount = (1 + rate) ** years
        post_money = exit_value / discount
        steps.append(Step(label="Discount rate", value=rate, detail=rate_detail))
        steps.append(Step(label="Discount factor", value=discount,
                          detail=f"(1 + {rate:.2f}) ^ {years} years"))
        steps.append(Step(label="Post-money valuation", value=post_money,
                          detail="exit value discounted to today"))

        dilution = data.rate("exit.dilution")
        if dilution:
            if not 0 <= dilution < 1:
                raise ValueError("exit.dilution must be between 0 and 1")
            post_money *= 1 - dilution
            steps.append(Step(label="After expected dilution", value=post_money,
                              detail=f"reduced by {dilution:.0%} for later rounds"))
        else:
            limitations.append(
                "No dilution assumed. Later rounds will reduce today's investor's share, "
                "so this overstates what that stake is worth at exit."
            )

        investment = data.number("funding.round_size", 0.0) or 0.0
        pre_money = post_money - investment
        if investment:
            steps.append(Step(label="Pre-money valuation", value=pre_money,
                              detail=f"post-money less {investment:,.0f} invested"))
        else:
            limitations.append(
                "No round size given, so the figure shown is post-money; subtract the "
                "investment to get pre-money."
            )

        limitations.append(
            f"Everything rests on the exit assumption: {exit_detail}. "
            "The method transmits that estimate, it does not test it."
        )
        limitations.append(
            "The discount rate prices portfolio-wide venture risk, so this is what an "
            "investor can pay to hit a fund return, not an intrinsic value."
        )
        if pre_money <= 0:
            limitations.append(
                "Pre-money is zero or negative: at this exit value and rate, the round "
                "cannot clear. Either the exit projection is too low or the round is too large."
            )

        # A one-year swing in exit timing is the single largest source of
        # variation in practice, so the band uses one year either way.
        low = (exit_value / (1 + rate) ** (years + 1)) - investment
        high = (exit_value / (1 + rate) ** max(1, years - 1)) - investment
        if dilution:
            low *= 1 - dilution
            high *= 1 - dilution

        return Valuation(
            method=self.id,
            value=max(0.0, pre_money),
            low=max(0.0, min(low, high)),
            high=max(0.0, max(low, high)),
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions={
                "exit_value": exit_value,
                "exit_multiple": multiple_used,
                "years_to_exit": years,
                "discount_rate": rate,
                "dilution": dilution or 0.0,
                "investment": investment,
                "stage": stage,
            },
            limitations=tuple(limitations),
            sources=self.sources + benchmarks.sources(),
        )

    def _exit_value(
        self,
        data: CompanyData,
        benchmarks: BenchmarkProvider,
        sector: str,
    ) -> tuple[float, str, float | None]:
        """Resolve the exit value, preferring an explicit figure over a derived one."""
        explicit = data.number("exit.value")
        if explicit is not None:
            return explicit, "supplied directly", None

        exit_revenue = data.number("exit.revenue")
        if exit_revenue is None:
            raise MissingInput(
                self.id,
                ["exit.value", "exit.revenue"],
                "supply an exit value, or projected revenue at exit to apply a multiple to",
            )

        multiple = data.number("exit.multiple")
        if multiple is None:
            multiple = benchmarks.multiple(sector, "revenue").p50
            detail = f"{exit_revenue:,.0f} exit revenue x {multiple:.1f} benchmark revenue multiple"
        else:
            detail = f"{exit_revenue:,.0f} exit revenue x {multiple:.1f} supplied multiple"

        return exit_revenue * multiple, detail, multiple
