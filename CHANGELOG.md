# Changelog

All notable changes to this project are documented here. This project follows
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.2] — 2026-12-08

Listing and metadata only. No change to any calculation.

### Added

- `server.json` and the `mcp-name` marker on the README's first line, so the MCP server can be
  listed in the official MCP Registry as `tech.siliconawakening/openvaluation`. The registry
  checks the marker against this package's PyPI description, which is why it needs a release.
- `glama.json`, naming the maintainer for the Glama directory.
- A `uvx` configuration for running the MCP server with nothing installed.
- The version test now also covers both version fields in `server.json`.

## [0.1.1] — 2026-08-22

Documentation and metadata only. No change to any calculation.

### Changed

- `Homepage` now points at the project page on siliconawakening.tech, which carries the
  maturity, limitations and evidence links, rather than straight at the repository.
- The README states the positioning line verbatim — "Pitch deck in, defensible valuation range
  out — deterministically, from any AI agent" — so it reads the same here as everywhere else the
  project is described.

### Added

- A test asserting the version agrees across `pyproject.toml`, `__init__.py` and `CITATION.cff`,
  and that the changelog has an entry for it. Three hand-maintained copies drift silently, and a
  release that publishes one number while claiming another is hard to notice afterwards.

## [0.1.0] — 2026-08-20

First release.

### Added

- Eight valuation methods, each implemented from its published description and citing it:
  `berkus`, `scorecard`, `risk_factor_summation`, `vc_method`, `first_chicago`, `ev_arr`,
  `ev_revenue`, `ev_ebitda`.
- `Engine.run()` for one method and `Engine.run_all()` for everything applicable, collecting
  failures rather than raising on the first gap.
- `Engine.readiness()` reports which methods can run and what the rest are waiting for.
  `unlocks()` ranks missing fields by how many methods each would free up. A method reported
  ready always runs, and that invariant is tested.
- Every result carries its arithmetic (`steps`), its `assumptions`, its `limitations`, the field
  paths it read (`inputs_used`) and citations for the method and any data used.
  `Valuation.explain()` renders all of it.
- `BenchmarkProvider` protocol for market data, with `TableBenchmarks` for supplying your own
  figures and `StaticBenchmarks` shipping clearly-labelled placeholders so examples run. Results
  that consult placeholder data say so in their limitations; methods that never touch market data
  do not. A provider with no figure raises `UnknownBenchmark` rather than guessing.
- Method constants — the Berkus per-element cap, the Risk Factor Summation step — are constructor
  arguments rather than buried literals.
- `CompanyData` reads a plain nested dict by dotted path, accepting bare numbers, numeric strings
  and `{"value": ..., "currency": ...}` objects, and normalising rates written as either `0.4`
  or `40`.
- `CalcContext` carries the currency and an `as_of` date, so methods that age data stay
  reproducible.
- `openvaluation` command line entry point, with `--readiness`, `--method`, `--explain`,
  `--stage`, `--json` and `--list-methods`.
- `openvaluation.tools` — four JSON-in, JSON-out functions (`list_methods`, `check_readiness`,
  `value_company`, `explain_valuation`) for agents and services. They report problems in the
  return value rather than raising, and publish the full input format so a caller need not guess
  at field names.
- An MCP server over those functions, installed with the `mcp` extra and run as
  `openvaluation-mcp`. Its instructions tell a model that ratings are judgements needing evidence,
  that shipped benchmark figures are placeholders whose caveat must travel with the number, and
  that a median is not by itself an answer.
- Documentation under `docs/`: a page per method with the formula, a worked example, limitations
  and the source it was implemented from, plus an FAQ. Every `>>>` example in the docs and README
  is executed by the test suite, so a worked example cannot drift from the code.
- A `py.typed` marker, so the annotations are visible to type checkers as the `Typing :: Typed`
  classifier already claimed.
- Monetary results are rounded to cents and step values to six places, so binary residue like
  `5875000.000000001` no longer reaches callers through `as_dict()` or the agent tools.

### Notes

- No runtime dependencies.
- These methods produce negotiating anchors and sanity checks, not investment advice and not
  409A valuations.

[0.1.2]: https://github.com/yagebin79386/openvaluation/releases/tag/v0.1.2
[0.1.1]: https://github.com/yagebin79386/openvaluation/releases/tag/v0.1.1
[0.1.0]: https://github.com/yagebin79386/openvaluation/releases/tag/v0.1.0
