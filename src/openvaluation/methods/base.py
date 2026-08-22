"""What every valuation method provides."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Mapping

from ..benchmarks import BenchmarkProvider, StaticBenchmarks
from ..data import CompanyData, coerce
from ..types import CalcContext, Valuation

__all__ = ["Method"]


class Method(ABC):
    """Base class for valuation methods.

    A method declares what it needs and what it can do with more, so the
    readiness layer can answer "which methods can I run" without running them.

    Subclasses implement :meth:`_compute`. The public :meth:`value` handles the
    shared work: defaulting the context and provider, checking required inputs,
    and recording which fields were read.
    """

    id: ClassVar[str]
    """Registry key, such as ``"berkus"``."""

    name: ClassVar[str]
    """Human-readable name."""

    summary: ClassVar[str]
    """One sentence on what the method does and when it applies."""

    stage_fit: ClassVar[tuple[str, ...]] = ()
    """Funding stages this method suits."""

    requires: ClassVar[tuple[str, ...]] = ()
    """Field paths without which the method cannot run."""

    recommends: ClassVar[tuple[str, ...]] = ()
    """Field paths that improve the result but are not required."""

    sources: ClassVar[tuple[str, ...]] = ()
    """Citations for the method itself."""

    def value(
        self,
        data: CompanyData | Mapping[str, Any] | None,
        ctx: CalcContext | None = None,
        benchmarks: BenchmarkProvider | None = None,
    ) -> Valuation:
        """Run the method.

        Raises :class:`~openvaluation.types.MissingInput` naming every required
        field that is absent, and
        :class:`~openvaluation.benchmarks.UnknownBenchmark` if the provider
        holds no figure the method needs.
        """
        company = coerce(data)
        context = ctx or CalcContext()
        provider = benchmarks if benchmarks is not None else StaticBenchmarks()
        watched = _WatchedProvider(provider)

        company.require(self.id, *self.requires)
        result = self._compute(company, context, watched)

        limitations = tuple(result.limitations)
        if isinstance(provider, StaticBenchmarks) and watched.used:
            # Placeholder benchmark data must travel with the number it produced.
            # Methods that never consulted the provider do not carry the warning.
            limitations += (StaticBenchmarks.WARNING,)

        return Valuation(
            method=result.method,
            value=result.value,
            low=result.low,
            high=result.high,
            currency=result.currency or context.currency,
            steps=result.steps,
            assumptions=result.assumptions,
            limitations=limitations,
            inputs_used=result.inputs_used or company.reads,
            sources=tuple(result.sources) or self.sources,
        )

    @abstractmethod
    def _compute(
        self,
        data: CompanyData,
        ctx: CalcContext,
        benchmarks: BenchmarkProvider,
    ) -> Valuation:
        """Do the arithmetic. Required inputs are already known to be present."""

    def missing(self, data: CompanyData | Mapping[str, Any] | None) -> tuple[str, ...]:
        """Required field paths this data does not supply.

        Methods whose requirements are alternatives rather than a flat list
        override this. Such a method reports the choice as one entry joining
        the options with ``|``, so ``"exit.value|exit.revenue"`` means either
        one will do.

        Readiness is read from here rather than from :attr:`requires`, so a
        method that reports itself ready must actually run.
        """
        company = coerce(data)
        return tuple(path for path in self.requires if not company.has(path))

    def can_run(self, data: CompanyData | Mapping[str, Any] | None) -> bool:
        return not self.missing(data)

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id!r}>"


class _WatchedProvider:
    """Forwards to a provider while noting whether any figure was actually read.

    Methods differ in whether they touch market data at all — Berkus never
    does — and a caveat about benchmark quality only belongs on results that
    depended on it.
    """

    __slots__ = ("_inner", "used")

    def __init__(self, inner: BenchmarkProvider) -> None:
        self._inner = inner
        self.used = False

    def seed_pre_money(self, sector: str, region: str = "global") -> float:
        self.used = True
        return self._inner.seed_pre_money(sector, region)

    def multiple(self, sector: str, basis: str, region: str = "global"):
        self.used = True
        return self._inner.multiple(sector, basis, region)

    def discount_rate(self, stage: str) -> float:
        self.used = True
        return self._inner.discount_rate(stage)

    def sources(self) -> tuple[str, ...]:
        # Reading citations is not using data, so this does not set the flag.
        return self._inner.sources() if self.used else ()
