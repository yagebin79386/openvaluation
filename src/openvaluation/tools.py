"""A JSON-in, JSON-out surface for agents and services.

These four functions are what an AI agent, an HTTP handler or a notebook
should call. They take plain dicts, return plain dicts, never raise for
ordinary problems like missing inputs, and carry no dependency on any
particular protocol — :mod:`openvaluation.mcp_server` is a thin wrapper over
them, and anything else can be too.

The contract is deliberately forgiving: an agent that has read half a pitch
deck should get a useful answer about what it can already value and what it
still needs, not an exception.
"""

from __future__ import annotations

from typing import Any, Mapping

from .benchmarks import BenchmarkProvider
from .engine import Engine
from .methods import get_method, registry
from .types import CalcContext

__all__ = [
    "list_methods",
    "check_readiness",
    "value_company",
    "explain_valuation",
    "INPUT_FORMAT",
]

INPUT_FORMAT: dict[str, Any] = {
    "company": {
        "sector": "one of: saas, ecommerce, fintech, healthcare, hardware, "
                  "marketplace, services, other",
        "stage": "one of: pre_seed, seed, series_a, series_b, growth",
        "region": "free-form, e.g. 'us', 'eu', 'global'",
    },
    "financials": {
        "revenue": {"arr": "number, annual recurring revenue",
                    "annual": "number, total revenue over the last year"},
        "ebitda": "number, may be negative",
        "growth_rate": "0.4 or 40, both read as 40%",
    },
    "product": {"stage": "one of: idea, concept, design, prototype, mvp, beta, "
                         "launched, live, scaling"},
    "berkus": {
        "_doc": "Five risk elements, each rated 0.0-1.0 for how far the risk is retired.",
        "sound_idea": 0.0,
        "prototype": 0.0,
        "management_team": 0.0,
        "strategic_relationships": 0.0,
        "product_rollout": 0.0,
    },
    "scorecard": {
        "_doc": "Seven factors, each a multiple of the comparable average. "
                "1.0 is at par, 1.25 is 25% better, 0.75 is 25% worse.",
        "management_team": 1.0,
        "opportunity_size": 1.0,
        "product_technology": 1.0,
        "competitive_environment": 1.0,
        "marketing_sales": 1.0,
        "additional_investment": 1.0,
        "other": 1.0,
    },
    "risk": {
        "_doc": "Twelve risks, each an integer from -2 (very negative) to "
                "+2 (very positive).",
        "management": 0,
        "stage": 0,
        "legislation": 0,
        "manufacturing": 0,
        "sales_marketing": 0,
        "funding": 0,
        "competition": 0,
        "technology": 0,
        "litigation": 0,
        "international": 0,
        "reputation": 0,
        "exit_potential": 0,
    },
    "exit": {
        "value": "number, expected value at exit; or give 'revenue' instead",
        "revenue": "number, projected revenue at exit",
        "multiple": "number, applied to exit revenue; defaults to a benchmark",
        "years": "integer, years to exit (default 5)",
        "discount_rate": "0.5 or 50; defaults to a benchmark rate for the stage",
        "dilution": "0.3 or 30, expected dilution from later rounds",
    },
    "funding": {"round_size": "number, the investment being made now"},
    "scenarios": {
        "_doc": "For the First Chicago method. Probabilities must sum to 1.",
        "success": {"value": 0, "probability": 0.0},
        "base": {"value": 0, "probability": 0.0},
        "failure": {"value": 0, "probability": 0.0},
    },
}
"""A worked description of every field the methods read.

Returned by :func:`list_methods` so an agent can fill in a company profile
without guessing at field names.
"""


def _engine(
    currency: str = "USD",
    benchmarks: BenchmarkProvider | None = None,
) -> Engine:
    return Engine(benchmarks=benchmarks, ctx=CalcContext(currency=currency))


def list_methods() -> dict[str, Any]:
    """Describe every valuation method and the input format they share."""
    return {
        "methods": [
            {
                "id": method.id,
                "name": method.name,
                "summary": method.summary,
                "suits_stages": list(method.stage_fit) or ["any"],
                "required_inputs": list(method.requires),
                "recommended_inputs": list(method.recommends),
                "sources": list(method.sources),
            }
            for method in registry().values()
        ],
        "input_format": INPUT_FORMAT,
        "note": (
            "Ratings under 'berkus', 'scorecard' and 'risk' are judgements about the "
            "company, not facts to be looked up. Supply them from evidence you have "
            "read, and say what that evidence was."
        ),
    }


def check_readiness(company: Mapping[str, Any]) -> dict[str, Any]:
    """Report which methods the available data supports.

    Use this before valuing: it names the methods that can run, and orders the
    missing fields by how many methods each would unlock.
    """
    report = _engine().readiness(company)
    return {
        "ready": [
            {
                "method": entry.method,
                "name": entry.name,
                "recommended_inputs_supplied": round(entry.completeness, 2),
            }
            for entry in report.ready
        ],
        "blocked": [
            {
                "method": entry.method,
                "name": entry.name,
                "needs": list(entry.missing_required),
            }
            for entry in report.blocked
        ],
        "most_useful_to_find_out": [
            {"field": path, "unlocks": list(methods)}
            for path, methods in list(report.unlocks().items())[:5]
        ],
        "note": "A field written with '|' means any one of those alternatives will do.",
    }


def value_company(
    company: Mapping[str, Any],
    stage: str | None = None,
    currency: str = "USD",
) -> dict[str, Any]:
    """Run every applicable valuation method and return what each concluded.

    Methods that cannot run are reported under ``could_not_run`` rather than
    stopping the others.
    """
    report = _engine(currency).run_all(company, stage=stage)

    return {
        "currency": report.currency,
        "median": report.median,
        "low": report.low,
        "high": report.high,
        "disagreement": report.disagreement(),
        "valuations": [
            {
                "method": v.method,
                "value": v.value,
                "low": v.low,
                "high": v.high,
                "limitations": list(v.limitations),
                "sources": list(v.sources),
            }
            for v in sorted(report.valuations, key=lambda v: v.value)
        ],
        "could_not_run": [
            {"method": f.method, "reason": f.reason} for f in report.failures
        ],
        "how_to_read_this": (
            "The median is a summary, not a valuation. Methods answer different "
            "questions, so where they disagree the individual figures and their "
            "limitations carry the information. Report the range, not one number."
        ),
    }


def explain_valuation(
    company: Mapping[str, Any],
    method: str,
    currency: str = "USD",
) -> dict[str, Any]:
    """Run one method and return its full derivation.

    The result carries every step of the arithmetic, the assumptions supplied
    on the company's behalf, what the figure does not account for, and
    citations — enough to check the number by hand.
    """
    try:
        chosen = get_method(method)
    except KeyError as exc:
        return {"error": str(exc), "method": method}

    try:
        result = _engine(currency).run(company, chosen)
    except Exception as exc:  # reported, not raised: agents handle data, not tracebacks
        return {
            "error": str(exc),
            "method": method,
            "needs": list(chosen.missing(company)),
        }

    payload = result.as_dict()
    payload["explanation"] = result.explain()
    return payload
