"""Which methods can run on the data you have, and what the rest are waiting for.

This is the question that usually comes before valuation and rarely gets a
straight answer: given what is known about this company, which approaches are
even available, and what single piece of missing information would unlock the
most?
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .data import CompanyData, coerce
from .methods import Method, registry

__all__ = ["MethodReadiness", "Readiness", "assess"]


@dataclass(frozen=True)
class MethodReadiness:
    """Whether one method can run, and what it is missing."""

    method: str
    name: str
    ready: bool
    missing_required: tuple[str, ...]
    missing_recommended: tuple[str, ...]
    stage_fit: tuple[str, ...]
    summary: str
    recommended_total: int
    """How many recommended inputs the method declares, the denominator for completeness."""

    @property
    def completeness(self) -> float:
        """Share of recommended inputs supplied, from 0.0 to 1.0.

        Only meaningful once ``ready`` is true: a method that cannot run at all
        is not partially done, so it reports 0.0.
        """
        if not self.ready:
            return 0.0
        if not self.recommended_total:
            return 1.0
        supplied = self.recommended_total - len(self.missing_recommended)
        return supplied / self.recommended_total

    def as_dict(self) -> dict[str, Any]:
        return {
            "method": self.method,
            "name": self.name,
            "ready": self.ready,
            "missing_required": list(self.missing_required),
            "missing_recommended": list(self.missing_recommended),
            "completeness": round(self.completeness, 3),
            "stage_fit": list(self.stage_fit),
            "summary": self.summary,
        }


@dataclass(frozen=True)
class Readiness:
    """What the whole method set makes of this company's data."""

    methods: tuple[MethodReadiness, ...]

    @property
    def ready(self) -> tuple[MethodReadiness, ...]:
        return tuple(m for m in self.methods if m.ready)

    @property
    def blocked(self) -> tuple[MethodReadiness, ...]:
        return tuple(m for m in self.methods if not m.ready)

    def unlocks(self) -> dict[str, tuple[str, ...]]:
        """Missing fields, mapped to the methods each one would unlock.

        Ordered by how many methods a field frees up, so the first entry is the
        most useful thing to go and find out.
        """
        by_field: dict[str, list[str]] = {}
        for entry in self.blocked:
            for path in entry.missing_required:
                by_field.setdefault(path, []).append(entry.method)
        ordered = sorted(by_field.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        return {path: tuple(methods) for path, methods in ordered}

    def for_stage(self, stage: str) -> tuple[MethodReadiness, ...]:
        """Ready methods that suit a funding stage.

        A method with no declared stage fit is included: it makes no claim
        about where it applies, so it is not excluded on that basis.
        """
        return tuple(
            m for m in self.ready if not m.stage_fit or stage in m.stage_fit
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "ready": [m.method for m in self.ready],
            "blocked": [m.method for m in self.blocked],
            "unlocks": {path: list(methods) for path, methods in self.unlocks().items()},
            "methods": [m.as_dict() for m in self.methods],
        }

    def __len__(self) -> int:
        return len(self.methods)

    def __iter__(self):
        return iter(self.methods)


def assess(
    data: CompanyData | Mapping[str, Any] | None,
    methods: Sequence[Method] | None = None,
) -> Readiness:
    """Report which methods can run on ``data``.

    ::

        report = assess({"company": {"sector": "saas"},
                         "financials": {"revenue": {"arr": 500_000}}})

        [m.method for m in report.ready]     # ['berkus', 'ev_arr', ...]
        report.unlocks()                     # {'financials.ebitda': ('ev_ebitda',), ...}
    """
    company = coerce(data)
    candidates = list(methods) if methods is not None else list(registry().values())

    entries = []
    for method in candidates:
        # Ask the method, not its `requires` list: methods with either/or
        # requirements express them by overriding missing().
        missing_required = method.missing(company)
        missing_recommended = tuple(p for p in method.recommends if not company.has(p))
        entries.append(
            MethodReadiness(
                method=method.id,
                name=method.name,
                ready=not missing_required,
                missing_required=missing_required,
                missing_recommended=missing_recommended,
                stage_fit=tuple(method.stage_fit),
                summary=method.summary,
                recommended_total=len(method.recommends),
            )
        )

    return Readiness(methods=tuple(entries))
