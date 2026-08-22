"""Market multiple methods: apply what comparable companies trade at."""

from __future__ import annotations

from typing import ClassVar

from ..benchmarks import BenchmarkProvider, Multiple
from ..data import CompanyData
from ..types import CalcContext, Step, Valuation
from .base import Method

__all__ = ["MultipleMethod", "EVtoARR", "EVtoRevenue", "EVtoEBITDA"]


class MultipleMethod(Method):
    """Multiply a company's own metric by what comparable companies fetch.

    The arithmetic is one line — metric times multiple — so everything that
    matters is in the comparable set and in whether the metric is stated the
    same way the comparables state theirs.

    The result reports the interquartile range from the comparable set as its
    band rather than inventing one: if comparable companies trade between 5x
    and 12x, that spread is the honest uncertainty.
    """

    metric_path: ClassVar[str]
    """Where to read the company's metric."""

    basis: ClassVar[str]
    """What the multiple applies to, matched against the benchmark provider."""

    requires_positive: ClassVar[bool] = True
    """Whether a non-positive metric makes the method inapplicable."""

    stage_fit: ClassVar[tuple[str, ...]] = ("series_a", "series_b", "growth")
    sources: ClassVar[tuple[str, ...]] = (
        "Standard comparable-company analysis; see Aswath Damodaran, "
        "'Investment Valuation', on relative valuation",
    )

    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        sector = data.text("company.sector") or "other"
        region = data.text("company.region") or "global"

        metric = data.number(self.metric_path)
        if metric is None or (self.requires_positive and metric <= 0):
            from ..types import MissingInput

            raise MissingInput(
                self.id,
                [self.metric_path],
                "must be present and greater than zero" if self.requires_positive else "",
            )

        multiple: Multiple = benchmarks.multiple(sector, self.basis, region)
        value = metric * multiple.p50

        steps = [
            Step(label=f"{self.basis}", value=metric, detail=f"read from {self.metric_path}"),
            Step(
                label=f"Comparable {self.basis} multiple (median)",
                value=multiple.p50,
                detail=f"{sector} in {region}; range {multiple.p25:.1f}x–{multiple.p75:.1f}x",
            ),
            Step(label="Enterprise value", value=value,
                 detail=f"{metric:,.0f} x {multiple.p50:.1f}"),
        ]

        limitations = [
            "A multiple carries the market's view of the comparable set, not of this "
            "company; a genuinely different business will be mispriced by it.",
            # basis is already cased for reading — "ARR", "revenue", "EBITDA" —
            # and lowercasing it turned the acronyms into what looked like typos.
            f"The comparable range of {multiple.p25:.1f}x–{multiple.p75:.1f}x means the same "
            f"{self.basis} supports valuations from {metric * multiple.p25:,.0f} to "
            f"{metric * multiple.p75:,.0f}.",
            "This is an enterprise value: adjust for cash and debt to reach equity value.",
        ]
        if multiple.as_of:
            limitations.append(f"Multiples are as of {multiple.as_of} and move with the market.")
        else:
            limitations.append("The multiples carry no date; check how current they are.")
        if multiple.sample_size:
            limitations.append(f"Comparable set of {multiple.sample_size} companies.")

        return Valuation(
            method=self.id,
            value=value,
            low=metric * multiple.p25,
            high=metric * multiple.p75,
            currency=ctx.currency,
            steps=tuple(steps),
            assumptions={
                "metric": metric,
                "basis": self.basis,
                "multiple_p25": multiple.p25,
                "multiple_p50": multiple.p50,
                "multiple_p75": multiple.p75,
                "sector": sector,
                "region": region,
                "multiple_source": multiple.source,
            },
            limitations=tuple(limitations),
            sources=self.sources + benchmarks.sources(),
        )


class EVtoARR(MultipleMethod):
    """Value a subscription business on annual recurring revenue.

    ARR earns a higher multiple than the same amount of one-off revenue because
    it is contracted and repeats, so the method only makes sense where revenue
    genuinely recurs.
    """

    id: ClassVar[str] = "ev_arr"
    name: ClassVar[str] = "EV / ARR"
    summary: ClassVar[str] = "Applies a comparable ARR multiple; for subscription businesses."
    metric_path: ClassVar[str] = "financials.revenue.arr"
    basis: ClassVar[str] = "ARR"
    stage_fit: ClassVar[tuple[str, ...]] = ("seed", "series_a", "series_b", "growth")
    requires: ClassVar[tuple[str, ...]] = ("financials.revenue.arr", "company.sector")
    recommends: ClassVar[tuple[str, ...]] = ("company.region", "financials.growth_rate")


class EVtoRevenue(MultipleMethod):
    """Value a company on total revenue.

    The broadest of the multiple methods and the one that works when a company
    is growing but not yet profitable.
    """

    id: ClassVar[str] = "ev_revenue"
    name: ClassVar[str] = "EV / Revenue"
    summary: ClassVar[str] = "Applies a comparable revenue multiple; works before profitability."
    metric_path: ClassVar[str] = "financials.revenue.annual"
    basis: ClassVar[str] = "revenue"
    requires: ClassVar[tuple[str, ...]] = ("financials.revenue.annual", "company.sector")
    recommends: ClassVar[tuple[str, ...]] = ("company.region", "financials.growth_rate")


class EVtoEBITDA(MultipleMethod):
    """Value a profitable company on operating earnings.

    Needs positive EBITDA, which rules out most early-stage companies. Where it
    does apply it is the most defensible of the multiple methods, because it
    prices earnings rather than the hope of them.
    """

    id: ClassVar[str] = "ev_ebitda"
    name: ClassVar[str] = "EV / EBITDA"
    summary: ClassVar[str] = (
        "Applies a comparable EBITDA multiple; for companies with positive operating earnings."
    )
    metric_path: ClassVar[str] = "financials.ebitda"
    basis: ClassVar[str] = "EBITDA"
    stage_fit: ClassVar[tuple[str, ...]] = ("series_b", "growth")
    requires: ClassVar[tuple[str, ...]] = ("financials.ebitda", "company.sector")
    recommends: ClassVar[tuple[str, ...]] = ("company.region", "financials.revenue.annual")
