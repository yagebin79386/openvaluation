"""Market data the methods need, behind one small interface.

Valuation methods need outside numbers: what a seed company in this sector
typically raises at, what revenue multiple the sector trades on, what discount
rate a fund at this stage underwrites to. Those numbers are not part of the
arithmetic and they go stale, so they arrive through a provider you supply.

:class:`StaticBenchmarks` ships illustrative figures so the package runs out of
the box. **They are placeholders, not research.** Read the warning on that
class before putting any output in front of someone who will act on it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Protocol, runtime_checkable

__all__ = [
    "Multiple",
    "BenchmarkProvider",
    "StaticBenchmarks",
    "TableBenchmarks",
    "UnknownBenchmark",
]


class UnknownBenchmark(LookupError):
    """A provider holds no figure for what was asked.

    Methods let this propagate rather than substituting a guess: a valuation
    built on an invented multiple is worse than no valuation.
    """


@dataclass(frozen=True)
class Multiple:
    """A distribution of a valuation multiple across comparable companies."""

    p25: float
    p50: float
    p75: float
    basis: str = ""
    """What the multiple applies to, such as ``"ARR"`` or ``"EBITDA"``."""
    source: str = ""
    """Where the figures came from, carried through to the result's citations."""
    sample_size: int | None = None
    as_of: str | None = None

    def __post_init__(self) -> None:
        if not (self.p25 <= self.p50 <= self.p75):
            raise ValueError(
                f"percentiles must not decrease: {self.p25}, {self.p50}, {self.p75}"
            )
        if self.p25 < 0:
            raise ValueError("multiples must be >= 0")


@runtime_checkable
class BenchmarkProvider(Protocol):
    """Market figures, keyed by sector and region.

    Every method raises :class:`UnknownBenchmark` rather than inventing a
    number, so a provider that does not cover a sector fails loudly.

    All calls are synchronous. A provider backed by a database or an API should
    load its data when constructed; keeping the interface sync means valuations
    stay ordinary function calls.
    """

    def seed_pre_money(self, sector: str, region: str = "global") -> float:
        """Typical pre-money valuation for an early-stage company in this sector.

        The base figure that Scorecard and Risk Factor Summation adjust.
        """
        ...

    def multiple(self, sector: str, basis: str, region: str = "global") -> Multiple:
        """Valuation multiple distribution for ``basis`` — ``"ARR"``, ``"revenue"``, ``"EBITDA"``."""
        ...

    def discount_rate(self, stage: str) -> float:
        """Annual rate a venture investor underwrites to at this stage, as a fraction."""
        ...

    def sources(self) -> tuple[str, ...]:
        """Citations for whatever this provider serves."""
        ...


# Sector keys used by the shipped data. A provider may recognise more.
SECTORS = (
    "saas",
    "ecommerce",
    "fintech",
    "healthcare",
    "hardware",
    "marketplace",
    "services",
    "other",
)

STAGES = ("pre_seed", "seed", "series_a", "series_b", "growth")


@dataclass
class TableBenchmarks:
    """A provider built from figures you supply.

    Use this to plug in real data without implementing the protocol::

        benchmarks = TableBenchmarks(
            seed_valuations={"saas": 4_200_000},
            multiple_table={("saas", "ARR"): Multiple(4.1, 6.8, 11.2, basis="ARR",
                                                      source="Our 2026 comp set")},
            rate_table={"seed": 0.50},
            citations=("Our 2026 comp set, n=180",),
        )

    Sector lookups fall back from ``(sector, region)`` to ``sector`` to
    ``"other"``; multiple lookups from ``(sector, basis, region)`` to
    ``(sector, basis)`` to ``("other", basis)``. Anything still unmatched
    raises :class:`UnknownBenchmark`.
    """

    seed_valuations: Mapping[str, float] = field(default_factory=dict)
    multiple_table: Mapping[tuple, Multiple] = field(default_factory=dict)
    rate_table: Mapping[str, float] = field(default_factory=dict)
    citations: tuple[str, ...] = ()

    def seed_pre_money(self, sector: str, region: str = "global") -> float:
        sector = sector.lower()
        for key in ((sector, region), sector, "other"):
            if key in self.seed_valuations:
                return float(self.seed_valuations[key])
        raise UnknownBenchmark(f"no seed pre-money for sector {sector!r} in {region!r}")

    def multiple(self, sector: str, basis: str, region: str = "global") -> Multiple:
        sector = sector.lower()
        for key in ((sector, basis, region), (sector, basis), ("other", basis)):
            if key in self.multiple_table:
                return self.multiple_table[key]
        raise UnknownBenchmark(f"no {basis} multiple for sector {sector!r} in {region!r}")

    def discount_rate(self, stage: str) -> float:
        stage = stage.lower()
        if stage in self.rate_table:
            return float(self.rate_table[stage])
        raise UnknownBenchmark(f"no discount rate for stage {stage!r}")

    def sources(self) -> tuple[str, ...]:
        return tuple(self.citations)


class StaticBenchmarks:
    """Illustrative figures so the package runs with no setup.

    .. warning::

       **These numbers are placeholders, not research.** They are round,
       undated, order-of-magnitude figures chosen so examples and tests run.
       They are not a comp set, they carry no sample size, and they do not
       track any market.

       Replace them before any output reaches a decision. Pass your own
       :class:`TableBenchmarks`, or implement :class:`BenchmarkProvider` over a
       real source — sector multiples and costs of capital published by
       Aswath Damodaran at NYU Stern are the usual free starting point.

    Any valuation produced with this provider carries that warning in its
    ``limitations``, so it cannot be quietly passed off as grounded.
    """

    WARNING = (
        "Benchmark figures are illustrative placeholders, not market data; "
        "replace StaticBenchmarks with a real source before relying on this figure"
    )

    _SEED_PRE_MONEY = {
        "saas": 5_000_000.0,
        "fintech": 5_000_000.0,
        "healthcare": 5_000_000.0,
        "marketplace": 4_000_000.0,
        "ecommerce": 3_000_000.0,
        "hardware": 3_000_000.0,
        "services": 2_000_000.0,
        "other": 3_000_000.0,
    }

    _MULTIPLES = {
        ("saas", "ARR"): (5.0, 8.0, 12.0),
        ("saas", "revenue"): (4.0, 7.0, 11.0),
        ("saas", "EBITDA"): (12.0, 18.0, 26.0),
        ("fintech", "revenue"): (3.0, 5.0, 8.0),
        ("fintech", "EBITDA"): (10.0, 15.0, 22.0),
        ("marketplace", "revenue"): (2.0, 4.0, 7.0),
        ("ecommerce", "revenue"): (1.0, 2.0, 3.5),
        ("ecommerce", "EBITDA"): (7.0, 10.0, 14.0),
        ("healthcare", "revenue"): (2.5, 4.5, 7.5),
        ("hardware", "revenue"): (1.0, 2.0, 3.5),
        ("services", "revenue"): (0.8, 1.5, 2.5),
        ("services", "EBITDA"): (4.0, 6.0, 9.0),
        ("other", "revenue"): (1.0, 2.5, 4.5),
        ("other", "ARR"): (3.0, 5.0, 8.0),
        ("other", "EBITDA"): (6.0, 9.0, 13.0),
    }

    # Venture rates of return by stage, reflecting that earlier money
    # underwrites to a higher rate because more of it is lost entirely.
    _DISCOUNT_RATES = {
        "pre_seed": 0.70,
        "seed": 0.60,
        "series_a": 0.50,
        "series_b": 0.40,
        "growth": 0.30,
    }

    def seed_pre_money(self, sector: str, region: str = "global") -> float:
        key = sector.lower()
        if key not in self._SEED_PRE_MONEY:
            key = "other"
        return self._SEED_PRE_MONEY[key]

    def multiple(self, sector: str, basis: str, region: str = "global") -> Multiple:
        for key in ((sector.lower(), basis), ("other", basis)):
            if key in self._MULTIPLES:
                p25, p50, p75 = self._MULTIPLES[key]
                return Multiple(
                    p25=p25,
                    p50=p50,
                    p75=p75,
                    basis=basis,
                    source="openvaluation illustrative defaults (not market data)",
                )
        raise UnknownBenchmark(
            f"no {basis} multiple available; StaticBenchmarks covers "
            f"{sorted({b for _, b in self._MULTIPLES})}"
        )

    def discount_rate(self, stage: str) -> float:
        key = stage.lower()
        if key not in self._DISCOUNT_RATES:
            raise UnknownBenchmark(
                f"no discount rate for stage {stage!r}; known stages are {list(STAGES)}"
            )
        return self._DISCOUNT_RATES[key]

    def sources(self) -> tuple[str, ...]:
        return (self.WARNING,)

    def __repr__(self) -> str:
        return "StaticBenchmarks(illustrative placeholders)"
