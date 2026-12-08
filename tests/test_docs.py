"""The documentation is executed, not trusted.

Every ``>>>`` example in ``docs/`` and in the READMEs runs here. A worked
example that drifts from the code is worse than no example, because a reader
checking the library against the docs concludes the library is broken.
"""

from __future__ import annotations

import doctest
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent
PAGES = sorted((DOCS / "docs").rglob("*.md")) + [DOCS / "README.md"]

OPTIONS = doctest.NORMALIZE_WHITESPACE | doctest.ELLIPSIS | doctest.IGNORE_EXCEPTION_DETAIL


def has_examples(path: Path) -> bool:
    return ">>>" in path.read_text(encoding="utf-8")


@pytest.mark.parametrize("page", [p for p in PAGES if p.exists()], ids=lambda p: p.name)
def test_examples_in_the_docs_still_hold(page: Path):
    if not has_examples(page):
        pytest.skip(f"{page.name} has no executable examples")

    failures, attempted = doctest.testfile(
        str(page),
        module_relative=False,
        optionflags=OPTIONS,
        verbose=False,
    )

    assert attempted > 0, f"{page.name} looked like it had examples but ran none"
    assert failures == 0, f"{failures} of {attempted} examples in {page.name} are out of date"


README_COMPANY = {
    "company": {"sector": "saas", "stage": "seed", "region": "us"},
    "financials": {"revenue": {"arr": 480_000}},
    "berkus": {"sound_idea": 1.0, "prototype": 1.0, "management_team": 0.8,
               "strategic_relationships": 0.4, "product_rollout": 0.6},
    "scorecard": {"management_team": 1.25, "opportunity_size": 1.4},
}
"""The company in the README's headline example."""


@pytest.fixture(scope="module")
def readme():
    return (DOCS / "README.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def summary():
    from openvaluation import Engine

    return Engine().run_all(README_COMPANY, stage="seed").summary()


class TestReadmeFigures:
    """The README shows output in plain blocks, so doctest cannot check it.

    It is also the most-read file in the package, and the one where a stale
    number does the most damage. These assertions pin the figures it quotes.
    """

    def test_the_headline_summary_line_is_current(self, readme, summary):
        headline = summary.splitlines()[0]

        assert headline in readme, f"README's summary line is stale; now: {headline}"

    @pytest.mark.parametrize("method", ["berkus", "ev_arr", "risk_factor_summation", "scorecard"])
    def test_each_quoted_valuation_row_is_current(self, readme, summary, method):
        row = next(line for line in summary.splitlines() if line.strip().startswith(method))

        assert row in readme, f"README's {method} row is stale; now: {row.strip()}"

    def test_the_berkus_derivation_is_current(self, readme):
        from openvaluation import Engine

        explanation = Engine().run(README_COMPANY, "berkus").explain()

        for line in explanation.splitlines():
            if line.strip().startswith(("1.", "2.", "3.", "4.", "5.", "6.")):
                assert line in readme, f"README's Berkus steps are stale; now: {line.strip()}"


def test_every_method_has_a_page():
    """A method without documentation is a method nobody will find."""
    from openvaluation import method_ids

    pages = {p.stem.replace("-", "_") for p in (DOCS / "docs" / "methods").glob("*.md")}
    documented = {m for m in method_ids() if m in pages}
    multiples = {"ev_arr", "ev_revenue", "ev_ebitda"}

    undocumented = set(method_ids()) - documented - multiples
    assert not undocumented, f"no docs page for: {sorted(undocumented)}"
    assert "market_multiples" in pages, "the multiple methods share one page"

def test_the_version_agrees_across_every_file_that_states_it():
    """Three files carry the version by hand; drift between them is silent.

    pyproject feeds the wheel, __init__ feeds the MCP server's advertised
    version, and CITATION.cff feeds anyone citing the software. A release where
    they disagree publishes one number and claims another.
    """
    import re

    from openvaluation import __version__

    pyproject = (DOCS / "pyproject.toml").read_text(encoding="utf-8")
    citation = (DOCS / "CITATION.cff").read_text(encoding="utf-8")

    in_pyproject = re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1)
    in_citation = re.search(r"^version: (\S+)", citation, re.M).group(1)

    assert in_pyproject == __version__, f"pyproject says {in_pyproject}, package says {__version__}"
    assert in_citation == __version__, f"CITATION.cff says {in_citation}, package says {__version__}"

    # server.json feeds the official MCP Registry, which refuses a version PyPI does not have.
    import json

    server = json.loads((DOCS / "server.json").read_text(encoding="utf-8"))
    assert server["version"] == __version__, f"server.json says {server['version']}, package says {__version__}"
    for pkg in server["packages"]:
        assert pkg["version"] == __version__, f"server.json package says {pkg['version']}, package says {__version__}"


def test_the_readme_claims_the_registry_name_that_server_json_publishes():
    """The registry proves ownership by finding `mcp-name: <name>` in the PyPI description."""
    import json

    server = json.loads((DOCS / "server.json").read_text(encoding="utf-8"))
    first_line = (DOCS / "README.md").read_text(encoding="utf-8").splitlines()[0]
    assert first_line == f"<!-- mcp-name: {server['name']} -->"


def test_the_changelog_documents_the_current_version():
    changelog = (DOCS / "CHANGELOG.md").read_text(encoding="utf-8")

    from openvaluation import __version__

    assert f"[{__version__}]" in changelog, f"CHANGELOG has no entry for {__version__}"
