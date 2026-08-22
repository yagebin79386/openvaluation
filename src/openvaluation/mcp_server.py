"""An MCP server exposing the valuation methods as tools.

Run it with ``openvaluation-mcp`` after installing the extra::

    pip install "openvaluation[mcp]"

Then point an MCP client at that command. For Claude Desktop or Claude Code,
add to the MCP config::

    {"mcpServers": {"openvaluation": {"command": "openvaluation-mcp"}}}

The server is a thin wrapper over :mod:`openvaluation.tools`; anything it can
do is available to ordinary Python without MCP installed.
"""

from __future__ import annotations

from typing import Any

from . import __version__
from .tools import check_readiness, explain_valuation, list_methods, value_company

__all__ = ["build_server", "main"]

_INSTRUCTIONS = """\
Valuation methods for startups and private companies, run deterministically.

Work in this order:

1. `list_valuation_methods` — the methods available and the exact input format.
2. `check_valuation_readiness` — what the data you have already supports, and
   which missing field would unlock the most. Ask the user for those fields
   rather than inventing them.
3. `value_company` — every applicable method at once.
4. `explain_valuation` — one method's full derivation, for the write-up.

Two things to hold on to. Ratings under `berkus`, `scorecard` and `risk` are
judgements about the company: form them from evidence you have actually read,
and say what that evidence was. And the benchmark figures shipped by default
are placeholders — every result that used them says so in its limitations, and
you should pass that caveat on rather than quoting the number bare.

These methods produce negotiating anchors and sanity checks. They are not
investment advice and not a 409A valuation.
"""


def build_server() -> Any:
    """Construct the MCP server. Raises ImportError if the extra is not installed."""
    try:
        from mcp.server import MCPServer
    except ImportError as exc:  # pragma: no cover - depends on the install
        raise ImportError(
            "the MCP server needs the 'mcp' package: pip install \"openvaluation[mcp]\""
        ) from exc

    server = MCPServer(
        name="openvaluation",
        title="Startup valuation methods",
        version=__version__,
        instructions=_INSTRUCTIONS,
    )

    @server.tool(
        name="list_valuation_methods",
        title="List valuation methods",
        description=(
            "List every valuation method available, what each suits, what it requires, "
            "and the exact company-data format the other tools accept. Call this first "
            "so you fill in field names correctly rather than guessing."
        ),
    )
    def _list_methods() -> dict[str, Any]:
        return list_methods()

    @server.tool(
        name="check_valuation_readiness",
        title="Check which methods the data supports",
        description=(
            "Given whatever is known about a company, report which valuation methods "
            "can already run, which are blocked and on what, and which missing field "
            "would unlock the most methods. Use this to decide what to ask the user "
            "for next, instead of guessing at values."
        ),
    )
    def _check_readiness(company: dict[str, Any]) -> dict[str, Any]:
        return check_readiness(company)

    @server.tool(
        name="value_company",
        title="Value a company",
        description=(
            "Run every applicable valuation method and return what each concluded, "
            "with a median and a range. Methods that cannot run are reported rather "
            "than silently skipped. Report the range and the individual methods; the "
            "median alone hides the disagreement that matters."
        ),
    )
    def _value_company(
        company: dict[str, Any],
        stage: str | None = None,
        currency: str = "USD",
    ) -> dict[str, Any]:
        return value_company(company, stage=stage, currency=currency)

    @server.tool(
        name="explain_valuation",
        title="Explain one valuation",
        description=(
            "Run a single valuation method and return its full derivation: every step "
            "of the arithmetic, the assumptions made on the company's behalf, what the "
            "figure does not account for, and citations for the method. Use this when "
            "writing up a valuation someone will have to defend."
        ),
    )
    def _explain(
        company: dict[str, Any],
        method: str,
        currency: str = "USD",
    ) -> dict[str, Any]:
        return explain_valuation(company, method, currency=currency)

    return server


def main() -> None:
    """Entry point for ``openvaluation-mcp``: serve over stdio."""
    build_server().run(transport="stdio")


if __name__ == "__main__":  # pragma: no cover
    main()
