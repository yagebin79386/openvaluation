"""Benchmarks, readiness, the engine, and the shape of a result."""

from __future__ import annotations

import pytest

from openvaluation import (
    Berkus,
    CalcContext,
    Engine,
    EVtoARR,
    Multiple,
    Scorecard,
    StaticBenchmarks,
    Step,
    TableBenchmarks,
    Valuation,
    assess,
    get_method,
    method_ids,
    registry,
)
from openvaluation.benchmarks import BenchmarkProvider, UnknownBenchmark
from openvaluation.types import format_number

SAAS = {
    "company": {"sector": "saas", "stage": "seed", "region": "us"},
    "financials": {"revenue": {"arr": 500_000, "annual": 550_000}},
    "scorecard": {"management_team": 1.2},
    "berkus": {"sound_idea": 1.0, "prototype": 0.8},
}


class TestStaticBenchmarks:
    def test_serves_a_seed_average(self):
        assert StaticBenchmarks().seed_pre_money("saas") > 0

    def test_falls_back_for_an_unknown_sector(self):
        provider = StaticBenchmarks()

        assert provider.seed_pre_money("underwater basketry") == provider.seed_pre_money("other")

    def test_serves_multiples(self):
        multiple = StaticBenchmarks().multiple("saas", "ARR")

        assert multiple.p25 <= multiple.p50 <= multiple.p75

    def test_an_unknown_basis_fails_loudly(self):
        with pytest.raises(UnknownBenchmark, match="no CHEESE multiple"):
            StaticBenchmarks().multiple("saas", "CHEESE")

    def test_discount_rates_fall_with_stage(self):
        provider = StaticBenchmarks()

        assert provider.discount_rate("pre_seed") > provider.discount_rate("series_b")

    def test_an_unknown_stage_fails_loudly(self):
        with pytest.raises(UnknownBenchmark, match="no discount rate"):
            StaticBenchmarks().discount_rate("mezzanine")

    def test_announces_that_it_is_a_placeholder(self):
        assert "placeholder" in StaticBenchmarks().sources()[0]

    def test_satisfies_the_protocol(self):
        assert isinstance(StaticBenchmarks(), BenchmarkProvider)


class TestTableBenchmarks:
    @pytest.fixture
    def provider(self):
        return TableBenchmarks(
            seed_valuations={"saas": 4_000_000, "other": 1_000_000},
            multiple_table={("saas", "ARR"): Multiple(4.0, 8.0, 12.0, basis="ARR")},
            rate_table={"seed": 0.5},
            citations=("my comp set",),
        )

    def test_serves_what_it_was_given(self, provider):
        assert provider.seed_pre_money("saas") == 4_000_000
        assert provider.multiple("saas", "ARR").p50 == 8.0
        assert provider.discount_rate("seed") == 0.5

    def test_falls_back_to_other(self, provider):
        assert provider.seed_pre_money("shipping") == 1_000_000

    def test_reports_what_it_lacks(self, provider):
        with pytest.raises(UnknownBenchmark):
            provider.multiple("saas", "EBITDA")

    def test_carries_its_citations(self, provider):
        assert provider.sources() == ("my comp set",)

    def test_satisfies_the_protocol(self, provider):
        assert isinstance(provider, BenchmarkProvider)

    def test_an_empty_table_fails_rather_than_guessing(self):
        with pytest.raises(UnknownBenchmark):
            TableBenchmarks().seed_pre_money("saas")


class TestMultipleType:
    def test_percentiles_must_not_decrease(self):
        with pytest.raises(ValueError, match="must not decrease"):
            Multiple(p25=10.0, p50=5.0, p75=12.0)

    def test_negative_multiples_are_rejected(self):
        with pytest.raises(ValueError, match=">= 0"):
            Multiple(p25=-1.0, p50=0.0, p75=1.0)

    def test_a_flat_distribution_is_allowed(self):
        assert Multiple(5.0, 5.0, 5.0).p50 == 5.0


class TestReadiness:
    def test_reports_ready_and_blocked_methods(self):
        report = assess(SAAS)

        ready = {m.method for m in report.ready}
        assert "berkus" in ready
        assert "ev_arr" in ready
        assert "ev_ebitda" in {m.method for m in report.blocked}

    def test_nothing_known_still_allows_judgement_only_methods(self):
        report = assess({})

        # Berkus asks for no facts at all; it scores judgements.
        assert "berkus" in {m.method for m in report.ready}
        assert "scorecard" in {m.method for m in report.blocked}

    def test_names_what_each_blocked_method_needs(self):
        blocked = {m.method: m.missing_required for m in assess({}).blocked}

        assert blocked["scorecard"] == ("company.sector",)
        assert "financials.ebitda" in blocked["ev_ebitda"]

    def test_unlocks_ranks_fields_by_how_much_they_free_up(self):
        unlocks = assess({}).unlocks()

        assert list(unlocks)[0] == "company.sector"
        assert len(unlocks["company.sector"]) > 1

    def test_completeness_counts_recommended_inputs(self):
        entry = next(m for m in assess(SAAS) if m.method == "berkus")

        assert 0 < entry.completeness < 1

    def test_a_blocked_method_has_no_completeness(self):
        entry = next(m for m in assess({}) if m.method == "scorecard")

        assert entry.completeness == 0.0

    def test_for_stage_filters_to_suitable_methods(self):
        seed_methods = {m.method for m in assess(SAAS).for_stage("seed")}

        assert "berkus" in seed_methods
        assert "ev_ebitda" not in seed_methods

    def test_can_be_narrowed_to_chosen_methods(self):
        report = assess(SAAS, methods=[Berkus()])

        assert len(report) == 1

    def test_serialises(self):
        payload = assess(SAAS).as_dict()

        assert set(payload) == {"ready", "blocked", "unlocks", "methods"}

    @pytest.mark.parametrize(
        "company",
        [
            SAAS,
            {},
            {"company": {"sector": "saas"}},
            {"company": {"sector": "saas", "stage": "seed"},
             "financials": {"ebitda": 200_000, "revenue": {"annual": 1e6, "arr": 9e5}},
             "exit": {"value": 5e7},
             "scenarios": {"success": {"value": 8e7, "probability": 0.2},
                           "base": {"value": 1e7, "probability": 0.3},
                           "failure": {"value": 0, "probability": 0.5}}},
        ],
        ids=["typical", "empty", "sector-only", "complete"],
    )
    def test_every_method_reported_ready_actually_runs(self, company):
        """The readiness report is only worth having if it does not lie."""
        engine = Engine()
        promised = {entry.method for entry in engine.readiness(company).ready}
        delivered = set(engine.run_all(company).by_method())

        assert promised == delivered


class TestEngine:
    def test_runs_one_method(self):
        result = Engine().run(SAAS, "berkus")

        assert result.method == "berkus"
        assert result.value > 0

    def test_accepts_a_method_instance(self):
        assert Engine().run(SAAS, Berkus()).method == "berkus"

    def test_rejects_an_unknown_method(self):
        with pytest.raises(KeyError, match="unknown method"):
            Engine().run(SAAS, "astrology")

    def test_runs_everything_that_can_run(self):
        report = Engine().run_all(SAAS)

        assert len(report) >= 5
        assert report.median > 0

    def test_collects_failures_instead_of_raising(self):
        report = Engine().run_all({})

        assert report.failures
        assert all(f.kind in {"missing_input", "missing_benchmark", "error"}
                   for f in report.failures)

    def test_a_failure_names_its_method_and_reason(self):
        failure = next(f for f in Engine().run_all(SAAS).failures if f.method == "ev_ebitda")

        assert "financials.ebitda" in failure.reason

    def test_can_be_narrowed_to_a_stage(self):
        report = Engine().run_all(SAAS, stage="seed")

        assert "ev_ebitda" not in report.by_method()

    def test_each_result_records_only_its_own_reads(self):
        report = Engine().run_all(SAAS)
        berkus = report.by_method()["berkus"]

        assert all(path.startswith(("berkus.", "product.", "financials."))
                   for path in berkus.inputs_used)

    def test_uses_the_provider_it_was_given(self):
        provider = TableBenchmarks(
            seed_valuations={"saas": 10_000_000}, citations=("mine",)
        )

        result = Engine(benchmarks=provider).run(SAAS, "scorecard")

        assert result.value > 9_000_000
        assert "mine" in result.sources

    def test_carries_the_context_currency(self):
        engine = Engine(ctx=CalcContext(currency="EUR"))

        assert engine.run(SAAS, "berkus").currency == "EUR"
        assert engine.run_all(SAAS).currency == "EUR"

    def test_can_be_built_from_a_subset_of_methods(self):
        engine = Engine(methods=[Berkus(), Scorecard()])

        assert len(engine.run_all(SAAS)) == 2


class TestReport:
    def test_median_sits_between_the_bounds(self):
        report = Engine().run_all(SAAS)

        assert report.low <= report.median <= report.high

    def test_an_empty_report_reports_nothing_rather_than_zero(self):
        report = Engine(methods=[EVtoARR()]).run_all({})

        assert report.median is None
        assert report.low is None
        assert "No method could run" in report.summary()

    def test_disagreement_needs_two_methods(self):
        assert Engine(methods=[Berkus()]).run_all(SAAS).disagreement() is None

    def test_disagreement_measures_spread_against_the_median(self):
        report = Engine().run_all(SAAS)

        assert report.disagreement() > 0

    def test_summary_lists_every_method(self):
        summary = Engine().run_all(SAAS).summary()

        assert "berkus" in summary
        assert "methods ran" in summary

    def test_summary_uses_singular_for_one_failure(self):
        from openvaluation import EVtoEBITDA

        summary = Engine(methods=[Berkus(), EVtoEBITDA()]).run_all(SAAS).summary()

        assert "1 method could not run" in summary

    def test_summary_uses_plural_for_several_failures(self):
        summary = Engine().run_all(SAAS).summary()

        assert "methods could not run" in summary

    def test_summary_warns_when_methods_disagree_widely(self):
        summary = Engine().run_all(SAAS).summary()

        if Engine().run_all(SAAS).disagreement() > 1:
            assert "Read them individually" in summary

    def test_serialises(self):
        payload = Engine().run_all(SAAS).as_dict()

        assert set(payload) >= {"median", "low", "high", "valuations", "failures"}


class TestValuationType:
    def test_rejects_an_inverted_range(self):
        with pytest.raises(ValueError, match="exceeds high"):
            Valuation(method="m", value=5.0, low=10.0, high=1.0)

    def test_rounds_money_to_cents(self):
        """Binary residue must not reach a caller as 5,875,000.000000001."""
        result = Valuation(
            method="m",
            value=5_000_000 * 1.175,
            low=5_000_000 * 1.175 * 0.9,
            high=5_000_000 * 1.175 * 1.1,
        )

        assert result.value == 5_875_000.0
        assert result.low == 5_287_500.0
        assert result.high == 6_462_500.0

    def test_rounding_keeps_real_cents(self):
        assert Valuation(method="m", value=1234.56, low=1234.56, high=1234.56).value == 1234.56

    def test_rounding_cannot_invert_a_valid_range(self):
        result = Valuation(method="m", value=1.0, low=0.999, high=1.001)

        assert result.low <= result.high

    def test_steps_round_away_binary_noise(self):
        # The Scorecard weighted sum that yields 1.1750000000000003 unrounded.
        noisy = 0.3 * 1.25 + 0.25 * 1.5 + 0.15 * 1.0 + 0.1 * 0.75 + 0.1 + 0.05 + 0.05
        assert noisy != 1.175

        assert Step("Weighted factors", noisy).value == 1.175

    def test_steps_keep_precision_a_rate_needs(self):
        assert Step("Discount rate", 0.4275).value == 0.4275

    def test_spread_is_relative_to_the_estimate(self):
        assert Valuation(method="m", value=100, low=50, high=150).spread == pytest.approx(1.0)

    def test_a_zero_valuation_has_no_spread(self):
        assert Valuation(method="m", value=0, low=0, high=0).spread == 0.0

    def test_explain_covers_every_section(self):
        result = Valuation(
            method="m", value=1000, low=900, high=1100,
            steps=(Step("First", 500, "detail"),),
            assumptions={"rate": 0.5},
            limitations=("cannot see the future",),
            sources=("a book",),
        )

        text = result.explain()

        assert "Steps" in text and "First" in text
        assert "Assumptions" in text and "rate" in text
        assert "Limitations" in text and "cannot see" in text
        assert "Sources" in text and "a book" in text

    def test_explain_omits_empty_sections(self):
        assert "Steps" not in Valuation(method="m", value=1, low=1, high=1).explain()

    def test_serialises(self):
        payload = Valuation(method="m", value=1, low=1, high=1).as_dict()

        assert payload["method"] == "m"
        assert payload["steps"] == []


class TestFormatNumber:
    @pytest.mark.parametrize(
        "value, expected",
        [(500_000, "500,000"), (1_150_000, "1,150,000"), (0.6, "0.6"),
         (1.25, "1.25"), (0.375, "0.375"), (12, "12"), (0, "0"), (-2500, "-2,500")],
    )
    def test_reads_the_way_a_person_expects(self, value, expected):
        assert format_number(value) == expected


class TestRegistry:
    def test_ids_are_sorted_and_unique(self):
        ids = method_ids()

        assert list(ids) == sorted(ids)
        assert len(set(ids)) == len(ids)

    def test_get_method_finds_each_one(self):
        for method_id in method_ids():
            assert get_method(method_id).id == method_id

    def test_an_unknown_id_lists_what_exists(self):
        with pytest.raises(KeyError, match="available:"):
            get_method("nope")

    def test_the_registry_is_a_copy(self):
        registry()["invented"] = Berkus()

        assert "invented" not in method_ids()
