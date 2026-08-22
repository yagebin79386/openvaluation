"""Command line entry point: ``openvaluation company.json``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .engine import Engine
from .methods import get_method, method_ids, registry
from .types import CalcContext, ValuationError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openvaluation",
        description="Value a company from a JSON file of facts and judgements.",
        epilog="Benchmark defaults are placeholders; see the README before quoting output.",
    )
    parser.add_argument(
        "company",
        type=Path,
        nargs="?",
        help="JSON file of company data; '-' reads stdin",
    )
    parser.add_argument(
        "--method",
        choices=method_ids(),
        help="run one method instead of every applicable one",
    )
    parser.add_argument(
        "--readiness",
        action="store_true",
        help="report which methods can run and what the others need, without valuing",
    )
    parser.add_argument("--stage", help="limit to methods suiting this funding stage")
    parser.add_argument("--currency", default="USD", help="currency label (default: USD)")
    parser.add_argument(
        "--explain",
        action="store_true",
        help="show each method's full derivation, assumptions and limitations",
    )
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument(
        "--list-methods", action="store_true", help="list the available methods and exit"
    )
    parser.add_argument("--version", action="version", version=f"openvaluation {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_methods:
        for method in registry().values():
            print(f"{method.id:<24} {method.summary}")
        return 0

    if args.company is None:
        parser.error("a company JSON file is required (or --list-methods)")

    try:
        data = _load(args.company)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"openvaluation: {exc}", file=sys.stderr)
        return 2

    engine = Engine(ctx=CalcContext(currency=args.currency))

    if args.readiness:
        return _report_readiness(engine, data, args.json)

    if args.method:
        return _report_one(engine, data, args.method, args.json, args.explain)

    return _report_all(engine, data, args.stage, args.json, args.explain)


def _load(path: Path) -> dict:
    if str(path) == "-":
        return json.load(sys.stdin)
    return json.loads(path.read_text(encoding="utf-8"))


def _report_readiness(engine: Engine, data: dict, as_json: bool) -> int:
    report = engine.readiness(data)

    if as_json:
        print(json.dumps(report.as_dict(), indent=2))
        return 0

    print(f"Ready to run ({len(report.ready)}):")
    for entry in report.ready:
        print(f"  {entry.method:<24} {entry.completeness:>5.0%} of recommended inputs")

    if report.blocked:
        print(f"\nBlocked ({len(report.blocked)}):")
        for entry in report.blocked:
            print(f"  {entry.method:<24} needs {', '.join(entry.missing_required)}")

    unlocks = report.unlocks()
    if unlocks:
        print("\nMost useful things to find out:")
        for path, methods in list(unlocks.items())[:5]:
            print(f"  {path:<32} unlocks {', '.join(methods)}")
    return 0


def _report_one(engine: Engine, data: dict, method: str, as_json: bool, explain: bool) -> int:
    try:
        result = engine.run(data, get_method(method))
    except ValuationError as exc:
        print(f"openvaluation: {exc}", file=sys.stderr)
        return 1

    if as_json:
        print(json.dumps(result.as_dict(), indent=2))
    elif explain:
        print(result.explain())
    else:
        print(f"{result.value:,.0f} {result.currency} "
              f"(range {result.low:,.0f}–{result.high:,.0f})")
    return 0


def _report_all(engine: Engine, data: dict, stage: str | None, as_json: bool, explain: bool) -> int:
    report = engine.run_all(data, stage=stage)

    if as_json:
        print(json.dumps(report.as_dict(), indent=2))
        return 0 if report.valuations else 1

    print(report.summary())
    if explain:
        for valuation in report.valuations:
            print("\n" + "-" * 70 + "\n")
            print(valuation.explain())
    return 0 if report.valuations else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
