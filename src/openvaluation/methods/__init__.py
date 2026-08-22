"""The method registry."""

from __future__ import annotations

from .base import Method
from .berkus import ELEMENTS, Berkus
from .first_chicago import SCENARIOS, FirstChicago
from .multiples import EVtoARR, EVtoEBITDA, EVtoRevenue, MultipleMethod
from .risk_factor import RISK_FACTORS, RiskFactorSummation
from .scorecard import FACTORS, Scorecard
from .vc_method import VCMethod

__all__ = [
    "Method",
    "Berkus",
    "Scorecard",
    "RiskFactorSummation",
    "VCMethod",
    "FirstChicago",
    "MultipleMethod",
    "EVtoARR",
    "EVtoRevenue",
    "EVtoEBITDA",
    "ELEMENTS",
    "FACTORS",
    "RISK_FACTORS",
    "SCENARIOS",
    "registry",
    "get_method",
    "method_ids",
]


def _build_registry() -> dict[str, Method]:
    instances = (
        Berkus(),
        Scorecard(),
        RiskFactorSummation(),
        VCMethod(),
        FirstChicago(),
        EVtoARR(),
        EVtoRevenue(),
        EVtoEBITDA(),
    )
    return {method.id: method for method in instances}


_REGISTRY = _build_registry()


def registry() -> dict[str, Method]:
    """Every built-in method, keyed by id.

    Returns a fresh dict, so adding your own method to the copy does not
    change what the next caller sees.
    """
    return dict(_REGISTRY)


def get_method(method_id: str) -> Method:
    """Look up one method by id."""
    try:
        return _REGISTRY[method_id]
    except KeyError:
        raise KeyError(
            f"unknown method {method_id!r}; available: {', '.join(sorted(_REGISTRY))}"
        ) from None


def method_ids() -> tuple[str, ...]:
    return tuple(sorted(_REGISTRY))
