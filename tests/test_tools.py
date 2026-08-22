"""The agent-facing surface, and the MCP server built on it."""

from __future__ import annotations

import importlib.util
import json

import pytest

from openvaluation.tools import (
    INPUT_FORMAT,
    check_readiness,
    explain_valuation,
    list_methods,
    value_company,
)

COMPANY = {
    "company": {"sector": "saas", "stage": "seed", "region": "us"},
    "financials": {"revenue": {"arr": 480_000}},
    "berkus": {"sound_idea": 1.0, "prototype": 0.8},
    "scorecard": {"management_team": 1.25},
}


def json_roundtrip(payload):
    """Everything an agent receives has to survive JSON."""
    return json.loads(json.dumps(payload))


class TestListMethods:
    def test_describes_every_method(self):
        payload = list_methods()

        assert len(payload["methods"]) == 8
        assert {m["id"] for m in payload["methods"]} >= {"berkus", "scorecard", "ev_arr"}

    def test_each_entry_carries_what_an_agent_needs(self):
        for entry in list_methods()["methods"]:
            assert entry["summary"]
            assert entry["sources"]
            assert entry["suits_stages"]

    def test_publishes_the_input_format(self):
        fields = list_methods()["input_format"]

        assert set(fields) >= {"company", "financials", "berkus", "scorecard", "risk", "exit"}

    def test_input_format_documents_the_rating_scales(self):
        assert "0.0-1.0" in INPUT_FORMAT["berkus"]["_doc"]
        assert "-2" in INPUT_FORMAT["risk"]["_doc"]
        assert "at par" in INPUT_FORMAT["scorecard"]["_doc"]

    def test_input_format_lists_every_berkus_element(self):
        from openvaluation.methods import ELEMENTS

        for key, _ in ELEMENTS:
            assert key in INPUT_FORMAT["berkus"]

    def test_input_format_lists_every_scorecard_factor(self):
        from openvaluation.methods import FACTORS

        for key, _, _ in FACTORS:
            assert key in INPUT_FORMAT["scorecard"]

    def test_input_format_lists_every_risk_factor(self):
        from openvaluation.methods import RISK_FACTORS

        for key, _ in RISK_FACTORS:
            assert key in INPUT_FORMAT["risk"]

    def test_warns_that_ratings_are_judgements(self):
        assert "judgements" in list_methods()["note"]

    def test_serialises(self):
        assert json_roundtrip(list_methods())["methods"]


class TestCheckReadiness:
    def test_splits_ready_from_blocked(self):
        payload = check_readiness(COMPANY)

        assert {e["method"] for e in payload["ready"]} >= {"berkus", "ev_arr"}
        assert {e["method"] for e in payload["blocked"]} >= {"ev_ebitda"}

    def test_says_what_blocked_methods_need(self):
        blocked = {e["method"]: e["needs"] for e in check_readiness(COMPANY)["blocked"]}

        assert "financials.ebitda" in blocked["ev_ebitda"]

    def test_ranks_the_most_useful_missing_fields(self):
        ranked = check_readiness({})["most_useful_to_find_out"]

        assert ranked[0]["field"] == "company.sector"
        assert len(ranked[0]["unlocks"]) > 1
        assert len(ranked) <= 5

    def test_explains_the_alternatives_notation(self):
        assert "|" in check_readiness(COMPANY)["note"]

    def test_empty_data_is_answered_not_rejected(self):
        payload = check_readiness({})

        assert payload["ready"] or payload["blocked"]

    def test_serialises(self):
        assert json_roundtrip(check_readiness(COMPANY))["ready"]


class TestValueCompany:
    def test_returns_a_range_and_every_method(self):
        payload = value_company(COMPANY)

        assert payload["median"] > 0
        assert payload["low"] <= payload["median"] <= payload["high"]
        assert len(payload["valuations"]) >= 3

    def test_orders_valuations_by_value(self):
        values = [v["value"] for v in value_company(COMPANY)["valuations"]]

        assert values == sorted(values)

    def test_reports_methods_that_could_not_run(self):
        payload = value_company(COMPANY)

        assert {e["method"] for e in payload["could_not_run"]} >= {"ev_ebitda"}

    def test_each_valuation_carries_its_limitations(self):
        for entry in value_company(COMPANY)["valuations"]:
            assert entry["limitations"]

    def test_tells_the_agent_not_to_quote_the_median_alone(self):
        assert "range, not one number" in value_company(COMPANY)["how_to_read_this"]

    def test_narrows_by_stage(self):
        payload = value_company(COMPANY, stage="seed")

        assert "ev_ebitda" not in {v["method"] for v in payload["valuations"]}

    def test_carries_the_currency(self):
        assert value_company(COMPANY, currency="EUR")["currency"] == "EUR"

    def test_empty_data_reports_failures_rather_than_raising(self):
        payload = value_company({})

        assert payload["could_not_run"]

    def test_serialises(self):
        assert json_roundtrip(value_company(COMPANY))["valuations"]


class TestExplainValuation:
    def test_returns_the_full_derivation(self):
        payload = explain_valuation(COMPANY, "berkus")

        assert payload["method"] == "berkus"
        assert payload["steps"]
        assert payload["limitations"]
        assert payload["sources"]

    def test_includes_readable_text(self):
        text = explain_valuation(COMPANY, "berkus")["explanation"]

        assert "Steps" in text and "Limitations" in text

    def test_an_unknown_method_is_reported_not_raised(self):
        payload = explain_valuation(COMPANY, "astrology")

        assert "error" in payload
        assert "available" in payload["error"]

    def test_a_method_that_cannot_run_says_what_it_needs(self):
        payload = explain_valuation(COMPANY, "ev_ebitda")

        assert "error" in payload
        assert "financials.ebitda" in payload["needs"]

    def test_bad_input_is_reported_not_raised(self):
        broken = dict(COMPANY, scenarios={"success": {"value": 1, "probability": 0.9},
                                          "base": {"value": 1, "probability": 0.9},
                                          "failure": {"value": 0, "probability": 0.9}})

        payload = explain_valuation(broken, "first_chicago")

        assert "error" in payload
        assert "sum to 1" in payload["error"]

    def test_serialises(self):
        assert json_roundtrip(explain_valuation(COMPANY, "berkus"))["steps"]


# Scoped to the class below, not the module. As a module-level
# importorskip this silently skipped every tool-layer test too — 37 of them,
# on the four CI versions that install without the extra — which defeats the
# point of keeping those tests free of any MCP dependency.
MCP_INSTALLED = importlib.util.find_spec("mcp") is not None


@pytest.fixture(scope="module")
def server():
    from openvaluation.mcp_server import build_server

    return build_server()


def unwrapped(text: str) -> str:
    """Collapse line wrapping so assertions can match phrases, not layout."""
    return " ".join(text.split()).lower()


@pytest.mark.skipif(not MCP_INSTALLED, reason="the MCP server needs the 'mcp' extra")
class TestMcpServer:
    def test_identifies_itself(self, server):
        from openvaluation import __version__

        assert server.name == "openvaluation"
        assert server.version == __version__

    def test_instructions_tell_the_agent_how_to_work(self, server):
        instructions = unwrapped(server.instructions)

        assert "check_valuation_readiness" in instructions
        assert "not investment advice" in instructions
        assert "placeholder" in instructions

    def test_registers_four_tools(self, server):
        import asyncio

        tools = asyncio.run(server.list_tools())

        assert {t.name for t in tools} == {
            "list_valuation_methods",
            "check_valuation_readiness",
            "value_company",
            "explain_valuation",
        }

    def test_every_tool_is_described_for_a_model(self, server):
        import asyncio

        for tool in asyncio.run(server.list_tools()):
            assert tool.description and len(tool.description) > 80

    def test_tool_schemas_require_the_company(self, server):
        import asyncio

        by_name = {t.name: t for t in asyncio.run(server.list_tools())}

        assert by_name["check_valuation_readiness"].input_schema["required"] == ["company"]
        assert set(by_name["explain_valuation"].input_schema["required"]) == {"company", "method"}

    def test_calling_a_tool_returns_structured_content(self, server):
        import asyncio

        result = asyncio.run(
            server.call_tool("check_valuation_readiness", {"company": COMPANY})
        )

        assert not result.is_error
        assert "ready" in result.structured_content

    def test_valuing_through_the_server_matches_the_library(self, server):
        import asyncio

        result = asyncio.run(server.call_tool("value_company", {"company": COMPANY}))

        assert result.structured_content["median"] == value_company(COMPANY)["median"]
