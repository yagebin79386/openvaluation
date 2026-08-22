"""Running several methods over one company and collecting what they say."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .benchmarks import BenchmarkProvider, StaticBenchmarks, UnknownBenchmark
from .data import CompanyData, coerce
from .methods import Method, get_method, registry
from .readiness import Readiness, assess
from .types import CalcContext, Valuation, ValuationError

__all__ = ["Engine", "Report", "Failure"]


@dataclass(frozen=True)
class Failure:
    """A method that could not run, and why."""

    method: str
    reason: str
    kind: str
    """``"missing_input"``, ``"missing_benchmark"`` or ``"error"``."""

    def as_dict(self) -> dict[str, Any]:
        return {"method": self.method, "reason": self.reason, "kind": self.kind}


@dataclass(frozen=True)
class Report:
    """What every method that ran had to say."""

    valuations: tuple[Valuation, ...]
    failures: tuple[Failure, ...] = ()
    currency: str = "USD"

    @property
    def values(self) -> tuple[float, ...]:
        return tuple(v.value for v in self.valuations)

    @property
    def median(self) -> float | None:
        """Middle valuation across methods.

        The median rather than the mean: with a handful of methods, one
        outlier — usually a multiple applied to a tiny denominator — would drag
        an average somewhere no method actually went.
        """
        return statistics.median(self.values) if self.valuations else None

    @property
    def low(self) -> float | None:
        """Lowest bound any method reported."""
        return min((v.low for v in self.valuations), default=None)

    @property
    def high(self) -> float | None:
        """Highest bound any method reported."""
        return max((v.high for v in self.valuations), default=None)

    def by_method(self) -> dict[str, Valuation]:
        return {v.method: v for v in self.valuations}

    def disagreement(self) -> float | None:
        """Spread of point estimates, as a multiple of the median.

        A value near 0 means the methods concur. Above roughly 1 means they are
        answering different questions and the median is not worth quoting on
        its own.
        """
        median = self.median
        if not median or len(self.valuations) < 2:
            return None
        return (max(self.values) - min(self.values)) / median

    def summary(self) -> str:
        if not self.valuations:
            return "No method could run on this data."

        lines = [
            f"{len(self.valuations)} methods ran; median {self.median:,.0f} {self.currency} "
            f"(range {self.low:,.0f}–{self.high:,.0f})",
            "",
        ]
        for valuation in sorted(self.valuations, key=lambda v: v.value):
            lines.append(
                f"  {valuation.method:<24} {valuation.value:>15,.0f}  "
                f"[{valuation.low:,.0f} – {valuation.high:,.0f}]"
            )
        spread = self.disagreement()
        if spread is not None and spread > 1:
            lines += [
                "",
                f"  Methods disagree by {spread:.1f}x the median. Read them individually "
                "rather than quoting the median.",
            ]
        if self.failures:
            count = len(self.failures)
            lines += ["", f"  {count} method{'s' if count > 1 else ''} could not run:"]
            lines += [f"    {f.method}: {f.reason}" for f in self.failures]
        return "\n".join(lines)

    def as_dict(self) -> dict[str, Any]:
        return {
            "currency": self.currency,
            "median": self.median,
            "low": self.low,
            "high": self.high,
            "disagreement": self.disagreement(),
            "valuations": [v.as_dict() for v in self.valuations],
            "failures": [f.as_dict() for f in self.failures],
        }

    def __len__(self) -> int:
        return len(self.valuations)

    def __iter__(self):
        return iter(self.valuations)


class Engine:
    """Runs valuation methods against company data.

    ::

        engine = Engine()
        engine.readiness(data)          # what can run
        engine.run(data, "berkus")      # one method
        engine.run_all(data)            # everything that can run

    Supply a benchmark provider for anything beyond experimenting; the default
    :class:`~openvaluation.benchmarks.StaticBenchmarks` serves placeholder
    figures and says so in every result it touches.
    """

    def __init__(
        self,
        benchmarks: BenchmarkProvider | None = None,
        ctx: CalcContext | None = None,
        methods: Sequence[Method] | None = None,
    ) -> None:
        self.benchmarks = benchmarks if benchmarks is not None else StaticBenchmarks()
        self.ctx = ctx or CalcContext()
        self.methods = list(methods) if methods is not None else list(registry().values())

    def readiness(self, data: CompanyData | Mapping[str, Any] | None) -> Readiness:
        """Which methods can run on this data, and what the others need."""
        return assess(data, self.methods)

    def run(
        self,
        data: CompanyData | Mapping[str, Any] | None,
        method: str | Method,
    ) -> Valuation:
        """Run one method. Raises if it cannot."""
        chosen = method if isinstance(method, Method) else get_method(method)
        # A fresh CompanyData per run keeps each result's inputs_used to its own reads.
        return chosen.value(coerce(data).raw, self.ctx, self.benchmarks)

    def run_all(
        self,
        data: CompanyData | Mapping[str, Any] | None,
        stage: str | None = None,
    ) -> Report:
        """Run every method that can run, collecting failures rather than raising.

        ``stage`` narrows to methods that suit a funding stage.
        """
        company = coerce(data)
        wanted = self.methods
        if stage is not None:
            wanted = [m for m in wanted if not m.stage_fit or stage in m.stage_fit]

        valuations: list[Valuation] = []
        failures: list[Failure] = []

        for method in wanted:
            try:
                valuations.append(self.run(company.raw, method))
            except ValuationError as exc:
                failures.append(Failure(method.id, str(exc), "missing_input"))
            except UnknownBenchmark as exc:
                failures.append(Failure(method.id, str(exc), "missing_benchmark"))
            except (ValueError, KeyError, ZeroDivisionError, ArithmeticError) as exc:
                failures.append(Failure(method.id, f"{type(exc).__name__}: {exc}", "error"))

        return Report(
            valuations=tuple(valuations),
            failures=tuple(failures),
            currency=self.ctx.currency,
        )
