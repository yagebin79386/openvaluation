"""openvaluation — startup valuation methods as auditable code.

Pre-revenue valuation methods live in textbooks, angel-group worksheets and
spreadsheets, but not in maintained software. This package implements them so
they can be called, tested and checked::

    from openvaluation import Engine

    company = {
        "company": {"sector": "saas", "stage": "seed", "region": "us"},
        "financials": {"revenue": {"arr": 480_000}},
        "scorecard": {"management_team": 1.25, "opportunity_size": 1.4},
    }

    engine = Engine()
    print(engine.readiness(company).unlocks())   # what to go and find out
    print(engine.run_all(company).summary())     # what the methods say

Every result carries the arithmetic that produced it, the assumptions it rested
on, and what it cannot tell you — see :meth:`~openvaluation.types.Valuation.explain`.

The benchmark figures shipped by default are placeholders. Read
:class:`~openvaluation.benchmarks.StaticBenchmarks` before using output for
anything that matters.
"""

from .benchmarks import (
    BenchmarkProvider,
    Multiple,
    StaticBenchmarks,
    TableBenchmarks,
    UnknownBenchmark,
)
from .data import CompanyData
from .engine import Engine, Failure, Report
from .methods import (
    Berkus,
    EVtoARR,
    EVtoEBITDA,
    EVtoRevenue,
    FirstChicago,
    Method,
    RiskFactorSummation,
    Scorecard,
    VCMethod,
    get_method,
    method_ids,
    registry,
)
from .readiness import MethodReadiness, Readiness, assess
from .tools import check_readiness, explain_valuation, list_methods, value_company
from .types import CalcContext, MissingInput, Step, Valuation, ValuationError

__version__ = "0.1.1"

__all__ = [
    "Engine",
    "Report",
    "Failure",
    "Valuation",
    "Step",
    "CalcContext",
    "ValuationError",
    "MissingInput",
    "CompanyData",
    "assess",
    "Readiness",
    "MethodReadiness",
    "BenchmarkProvider",
    "StaticBenchmarks",
    "TableBenchmarks",
    "Multiple",
    "UnknownBenchmark",
    "Method",
    "Berkus",
    "Scorecard",
    "RiskFactorSummation",
    "VCMethod",
    "FirstChicago",
    "EVtoARR",
    "EVtoRevenue",
    "EVtoEBITDA",
    "registry",
    "get_method",
    "method_ids",
    "list_methods",
    "check_readiness",
    "value_company",
    "explain_valuation",
    "__version__",
]
