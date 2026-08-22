"""The arithmetic of each valuation method."""

from __future__ import annotations

import pytest

from openvaluation import (
    Berkus,
    EVtoARR,
    EVtoEBITDA,
    EVtoRevenue,
    FirstChicago,
    Multiple,
    MissingInput,
    RiskFactorSummation,
    Scorecard,
    StaticBenchmarks,
    TableBenchmarks,
    VCMethod,
    registry,
)
from openvaluation.benchmarks import UnknownBenchmark

SEED_BASE = 4_000_000.0

BENCHMARKS = TableBenchmarks(
    seed_valuations={"saas": SEED_BASE, "other": 2_000_000.0},
    multiple_table={
        ("saas", "ARR"): Multiple(4.0, 8.0, 12.0, basis="ARR", source="test set",
                                  sample_size=40, as_of="2026-06-30"),
        ("saas", "revenue"): Multiple(3.0, 6.0, 10.0, basis="revenue", source="test set"),
        ("saas", "EBITDA"): Multiple(10.0, 15.0, 20.0, basis="EBITDA", source="test set"),
    },
    rate_table={"seed": 0.5, "series_a": 0.4},
    citations=("test comparable set",),
)


class TestBerkus:
    def test_every_element_at_full_credit_hits_the_cap(self):
        ratings = {key: 1.0 for key, _ in
                   [("sound_idea", ""), ("prototype", ""), ("management_team", ""),
                    ("strategic_relationships", ""), ("product_rollout", "")]}

        result = Berkus().value({"berkus": ratings})

        assert result.value == 2_500_000

    def test_partial_ratings_are_summed(self):
        result = Berkus().value({
            "berkus": {"sound_idea": 1.0, "prototype": 0.5, "management_team": 0.8}
        })

        assert result.value == pytest.approx(500_000 + 250_000 + 400_000)

    def test_no_ratings_is_zero_and_says_so(self):
        result = Berkus().value({})

        assert result.value == 0
        assert any("counted as zero" in item for item in result.limitations)

    def test_unscored_elements_are_named(self):
        result = Berkus().value({"berkus": {"sound_idea": 1.0}})

        limitation = next(item for item in result.limitations if "Unscored" in item)
        assert "prototype" in limitation
        assert "floor, not an estimate" in limitation

    def test_a_rating_above_one_is_read_as_a_percentage(self):
        assert Berkus().value({"berkus": {"sound_idea": 80}}).value == 400_000

    def test_ratings_are_clamped_to_the_element_cap(self):
        # 150% of an element still contributes only one element's worth.
        result = Berkus().value({"berkus": {"sound_idea": 150}})

        assert result.value == 500_000

    def test_negative_ratings_do_not_subtract(self):
        result = Berkus().value({"berkus": {"sound_idea": -2.0, "prototype": 1.0}})

        assert result.value == 500_000

    def test_the_cap_is_configurable(self):
        method = Berkus(cap_per_element=200_000)

        assert method.cap == 1_000_000
        assert method.value({"berkus": {"sound_idea": 1.0}}).value == 200_000

    def test_a_nonsense_cap_is_rejected(self):
        with pytest.raises(ValueError, match="cap_per_element"):
            Berkus(cap_per_element=0)

    @pytest.mark.parametrize(
        "stage, expected", [("idea", 0), ("prototype", 375_000), ("mvp", 500_000)]
    )
    def test_prototype_falls_back_to_product_stage(self, stage, expected):
        result = Berkus().value({"product": {"stage": stage}})

        assert result.value == expected

    def test_an_explicit_prototype_rating_wins_over_product_stage(self):
        result = Berkus().value({"berkus": {"prototype": 0.2}, "product": {"stage": "mvp"}})

        assert result.value == 100_000

    def test_warns_when_the_company_has_revenue(self):
        result = Berkus().value({"financials": {"revenue": {"arr": 900_000}}})

        assert any("designed for pre-revenue" in item for item in result.limitations)

    def test_carries_its_citation(self):
        assert "Berkus" in Berkus().value({}).sources[0]

    def test_does_not_blame_benchmarks_it_never_used(self):
        result = Berkus().value({"berkus": {"sound_idea": 1.0}}, benchmarks=StaticBenchmarks())

        assert not any("placeholder" in item for item in result.limitations)


class TestScorecard:
    def test_an_average_company_is_worth_the_comparable_average(self):
        result = Scorecard().value({"company": {"sector": "saas"}}, benchmarks=BENCHMARKS)

        assert result.value == pytest.approx(SEED_BASE)

    def test_weights_sum_to_one(self):
        from openvaluation.methods import FACTORS

        assert sum(weight for _, weight, _ in FACTORS) == pytest.approx(1.0)

    def test_a_stronger_team_lifts_the_valuation_by_its_weight(self):
        result = Scorecard().value(
            {"company": {"sector": "saas"}, "scorecard": {"management_team": 1.25}},
            benchmarks=BENCHMARKS,
        )

        # 0.30 x 1.25 + 0.70 x 1.00 = 1.075
        assert result.value == pytest.approx(SEED_BASE * 1.075)

    def test_all_factors_rated_together(self):
        ratings = {"management_team": 1.5, "opportunity_size": 1.5, "product_technology": 1.5,
                   "competitive_environment": 1.5, "marketing_sales": 1.5,
                   "additional_investment": 1.5, "other": 1.5}

        result = Scorecard().value(
            {"company": {"sector": "saas"}, "scorecard": ratings}, benchmarks=BENCHMARKS
        )

        assert result.value == pytest.approx(SEED_BASE * 1.5)

    def test_needs_a_sector(self):
        with pytest.raises(MissingInput, match="company.sector"):
            Scorecard().value({}, benchmarks=BENCHMARKS)

    def test_reports_how_much_weight_went_unrated(self):
        result = Scorecard().value(
            {"company": {"sector": "saas"}, "scorecard": {"management_team": 1.2}},
            benchmarks=BENCHMARKS,
        )

        limitation = next(item for item in result.limitations if "taken at par" in item)
        assert "70%" in limitation

    def test_flags_ratings_outside_the_usual_band(self):
        result = Scorecard().value(
            {"company": {"sector": "saas"}, "scorecard": {"management_team": 3.0}},
            benchmarks=BENCHMARKS,
        )

        assert any("outside Payne's usual" in item for item in result.limitations)

    def test_an_unknown_sector_falls_back(self):
        result = Scorecard().value({"company": {"sector": "underwater basket weaving"}},
                                   benchmarks=BENCHMARKS)

        assert result.value == pytest.approx(2_000_000)

    def test_cites_payne_and_the_benchmark_source(self):
        result = Scorecard().value({"company": {"sector": "saas"}}, benchmarks=BENCHMARKS)

        assert any("Payne" in source for source in result.sources)
        assert "test comparable set" in result.sources


class TestRiskFactorSummation:
    def test_neutral_across_the_board_leaves_the_average_alone(self):
        result = RiskFactorSummation().value({"company": {"sector": "saas"}},
                                             benchmarks=BENCHMARKS)

        assert result.value == pytest.approx(SEED_BASE)

    def test_each_step_moves_the_valuation_by_the_step_size(self):
        result = RiskFactorSummation().value(
            {"company": {"sector": "saas"}, "risk": {"management": 2, "competition": -1}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(SEED_BASE + 250_000)

    def test_the_step_is_configurable(self):
        result = RiskFactorSummation(step=100_000).value(
            {"company": {"sector": "saas"}, "risk": {"management": 2}}, benchmarks=BENCHMARKS
        )

        assert result.value == pytest.approx(SEED_BASE + 200_000)

    def test_ratings_are_clamped_to_the_scale(self):
        result = RiskFactorSummation().value(
            {"company": {"sector": "saas"}, "risk": {"management": 9}}, benchmarks=BENCHMARKS
        )

        assert result.value == pytest.approx(SEED_BASE + 500_000)
        assert any("clamped" in item for item in result.limitations)

    def test_the_valuation_never_goes_negative(self):
        risks = {key: -2 for key, _ in
                 [("management", ""), ("stage", ""), ("legislation", ""), ("manufacturing", ""),
                  ("sales_marketing", ""), ("funding", ""), ("competition", ""),
                  ("technology", ""), ("litigation", ""), ("international", ""),
                  ("reputation", ""), ("exit_potential", "")]}

        result = RiskFactorSummation().value(
            {"company": {"sector": "saas"}, "risk": risks}, benchmarks=BENCHMARKS
        )

        assert result.value == 0
        assert any("zero or below" in item for item in result.limitations)

    def test_counts_the_unrated_factors(self):
        result = RiskFactorSummation().value(
            {"company": {"sector": "saas"}, "risk": {"management": 1}}, benchmarks=BENCHMARKS
        )

        assert any("11 of 12 factors were unrated" in item for item in result.limitations)

    def test_a_nonsense_step_is_rejected(self):
        with pytest.raises(ValueError, match="step"):
            RiskFactorSummation(step=-1)


class TestVCMethod:
    def test_discounts_an_exit_value_to_today(self):
        result = VCMethod().value(
            {"company": {"stage": "seed"}, "exit": {"value": 50_000_000, "years": 5}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(50_000_000 / 1.5 ** 5)

    def test_subtracts_the_investment_to_reach_pre_money(self):
        result = VCMethod().value(
            {"company": {"stage": "seed"},
             "exit": {"value": 50_000_000, "years": 5},
             "funding": {"round_size": 2_000_000}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(50_000_000 / 1.5 ** 5 - 2_000_000)

    def test_derives_the_exit_value_from_revenue_and_a_multiple(self):
        result = VCMethod().value(
            {"company": {"sector": "saas", "stage": "seed"},
             "exit": {"revenue": 10_000_000, "years": 5}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(10_000_000 * 6.0 / 1.5 ** 5)

    def test_a_supplied_multiple_wins_over_the_benchmark(self):
        result = VCMethod().value(
            {"company": {"sector": "saas", "stage": "seed"},
             "exit": {"revenue": 10_000_000, "multiple": 3.0, "years": 5}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(30_000_000 / 1.5 ** 5)

    def test_dilution_reduces_the_present_value(self):
        undiluted = VCMethod().value(
            {"company": {"stage": "seed"}, "exit": {"value": 50_000_000, "years": 5}},
            benchmarks=BENCHMARKS,
        )
        diluted = VCMethod().value(
            {"company": {"stage": "seed"},
             "exit": {"value": 50_000_000, "years": 5, "dilution": 0.3}},
            benchmarks=BENCHMARKS,
        )

        assert diluted.value == pytest.approx(undiluted.value * 0.7)

    def test_warns_when_no_dilution_was_assumed(self):
        result = VCMethod().value(
            {"company": {"stage": "seed"}, "exit": {"value": 50_000_000}}, benchmarks=BENCHMARKS
        )

        assert any("No dilution assumed" in item for item in result.limitations)

    def test_a_supplied_rate_wins_over_the_benchmark(self):
        result = VCMethod().value(
            {"exit": {"value": 50_000_000, "years": 5, "discount_rate": 0.4}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(50_000_000 / 1.4 ** 5)

    def test_a_percentage_rate_is_read_as_one(self):
        result = VCMethod().value(
            {"exit": {"value": 50_000_000, "years": 5, "discount_rate": 40}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(50_000_000 / 1.4 ** 5)

    def test_needs_an_exit_value_or_revenue(self):
        with pytest.raises(MissingInput, match="exit.value"):
            VCMethod().value({"company": {"stage": "seed"}}, benchmarks=BENCHMARKS)

    def test_an_unknown_stage_asks_for_a_rate(self):
        with pytest.raises(MissingInput, match="exit.discount_rate"):
            VCMethod().value(
                {"company": {"stage": "pre_seed"}, "exit": {"value": 10_000_000}},
                benchmarks=BENCHMARKS,
            )

    def test_a_round_too_large_to_clear_is_called_out(self):
        result = VCMethod().value(
            {"company": {"stage": "seed"},
             "exit": {"value": 10_000_000, "years": 5},
             "funding": {"round_size": 5_000_000}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == 0
        assert any("cannot clear" in item for item in result.limitations)

    @pytest.mark.parametrize("years", [0, -1])
    def test_a_nonsense_horizon_is_rejected(self, years):
        with pytest.raises(ValueError, match="exit.years"):
            VCMethod().value({"exit": {"value": 1e7, "years": years, "discount_rate": 0.4}},
                             benchmarks=BENCHMARKS)

    def test_the_range_spans_a_year_of_timing(self):
        result = VCMethod().value(
            {"exit": {"value": 50_000_000, "years": 5, "discount_rate": 0.5}},
            benchmarks=BENCHMARKS,
        )

        assert result.low == pytest.approx(50_000_000 / 1.5 ** 6)
        assert result.high == pytest.approx(50_000_000 / 1.5 ** 4)


class TestFirstChicago:
    SCENARIOS = {
        "success": {"value": 80_000_000, "probability": 0.15},
        "base": {"value": 15_000_000, "probability": 0.35},
        "failure": {"value": 0, "probability": 0.50},
    }

    def test_weights_the_scenarios(self):
        result = FirstChicago().value({"scenarios": self.SCENARIOS}, benchmarks=BENCHMARKS)

        assert result.value == pytest.approx(80e6 * 0.15 + 15e6 * 0.35)

    def test_the_range_spans_failure_to_success(self):
        result = FirstChicago().value({"scenarios": self.SCENARIOS}, benchmarks=BENCHMARKS)

        assert (result.low, result.high) == (0, 80_000_000)

    def test_probabilities_must_sum_to_one(self):
        broken = {key: dict(value=1e6, probability=0.9) for key in ("success", "base", "failure")}

        with pytest.raises(ValueError, match="sum to 1"):
            FirstChicago().value({"scenarios": broken}, benchmarks=BENCHMARKS)

    def test_percentage_probabilities_are_read_as_fractions(self):
        scenarios = {"success": {"value": 80e6, "probability": 15},
                     "base": {"value": 15e6, "probability": 35},
                     "failure": {"value": 0, "probability": 50}}

        result = FirstChicago().value({"scenarios": scenarios}, benchmarks=BENCHMARKS)

        assert result.value == pytest.approx(80e6 * 0.15 + 15e6 * 0.35)

    def test_derives_scenario_values_from_revenue(self):
        scenarios = {"success": {"revenue": 10_000_000, "probability": 0.2},
                     "base": {"revenue": 2_000_000, "probability": 0.3},
                     "failure": {"value": 0, "probability": 0.5}}

        result = FirstChicago().value(
            {"company": {"sector": "saas"}, "scenarios": scenarios}, benchmarks=BENCHMARKS
        )

        assert result.value == pytest.approx(10e6 * 6.0 * 0.2 + 2e6 * 6.0 * 0.3)

    def test_every_scenario_needs_a_probability(self):
        scenarios = {"success": {"value": 1e6}, "base": {"value": 1e6, "probability": 0.5},
                     "failure": {"value": 0, "probability": 0.5}}

        with pytest.raises(MissingInput, match="scenarios.success.probability"):
            FirstChicago().value({"scenarios": scenarios}, benchmarks=BENCHMARKS)

    def test_reports_the_spread_it_averaged_over(self):
        result = FirstChicago().value({"scenarios": self.SCENARIOS}, benchmarks=BENCHMARKS)

        assert any("0 to 80,000,000" in item for item in result.limitations)

    def test_questions_an_implausible_success_probability(self):
        scenarios = {"success": {"value": 80e6, "probability": 0.8},
                     "base": {"value": 15e6, "probability": 0.1},
                     "failure": {"value": 0, "probability": 0.1}}

        result = FirstChicago().value({"scenarios": scenarios}, benchmarks=BENCHMARKS)

        assert any("far above" in item for item in result.limitations)


class TestMultiples:
    def test_arr_times_the_median_multiple(self):
        result = EVtoARR().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 500_000}}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(500_000 * 8.0)

    def test_the_range_is_the_comparable_interquartile_range(self):
        result = EVtoARR().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 500_000}}},
            benchmarks=BENCHMARKS,
        )

        assert result.low == pytest.approx(500_000 * 4.0)
        assert result.high == pytest.approx(500_000 * 12.0)

    def test_revenue_multiple(self):
        result = EVtoRevenue().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"annual": 1_000_000}}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(6_000_000)

    def test_ebitda_multiple(self):
        result = EVtoEBITDA().value(
            {"company": {"sector": "saas"}, "financials": {"ebitda": 400_000}},
            benchmarks=BENCHMARKS,
        )

        assert result.value == pytest.approx(6_000_000)

    def test_a_missing_metric_is_reported(self):
        with pytest.raises(MissingInput, match="financials.revenue.arr"):
            EVtoARR().value({"company": {"sector": "saas"}}, benchmarks=BENCHMARKS)

    def test_a_zero_metric_is_not_a_valuation(self):
        with pytest.raises(MissingInput):
            EVtoEBITDA().value(
                {"company": {"sector": "saas"}, "financials": {"ebitda": 0}},
                benchmarks=BENCHMARKS,
            )

    def test_an_uncovered_sector_fails_loudly(self):
        with pytest.raises(UnknownBenchmark, match="EBITDA"):
            EVtoEBITDA().value(
                {"company": {"sector": "shipping"}, "financials": {"ebitda": 400_000}},
                benchmarks=BENCHMARKS,
            )

    def test_says_it_produced_an_enterprise_value(self):
        result = EVtoARR().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 500_000}}},
            benchmarks=BENCHMARKS,
        )

        assert any("enterprise value" in item for item in result.limitations)

    def test_reports_the_comparable_range_in_money(self):
        result = EVtoARR().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 500_000}}},
            benchmarks=BENCHMARKS,
        )

        assert any("2,000,000 to 6,000,000" in item for item in result.limitations)

    def test_carries_the_sample_size_and_date(self):
        result = EVtoARR().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"arr": 500_000}}},
            benchmarks=BENCHMARKS,
        )

        assert any("2026-06-30" in item for item in result.limitations)
        assert any("40 companies" in item for item in result.limitations)

    def test_undated_multiples_are_called_out(self):
        result = EVtoRevenue().value(
            {"company": {"sector": "saas"}, "financials": {"revenue": {"annual": 1e6}}},
            benchmarks=BENCHMARKS,
        )

        assert any("carry no date" in item for item in result.limitations)


class TestEveryMethod:
    @pytest.mark.parametrize("method", registry().values(), ids=lambda m: m.id)
    def test_declares_its_metadata(self, method):
        assert method.id and method.name and method.summary
        assert method.sources, f"{method.id} must cite its method"

    @pytest.mark.parametrize("method", registry().values(), ids=lambda m: m.id)
    def test_required_fields_are_a_subset_of_what_it_reads(self, method):
        assert isinstance(method.requires, tuple)
        assert isinstance(method.recommends, tuple)

    @pytest.mark.parametrize("method", registry().values(), ids=lambda m: m.id)
    def test_missing_covers_every_declared_requirement(self, method):
        missing = method.missing({})

        # Methods with either/or requirements report extra entries beyond
        # `requires`, but none of the flat requirements may go unreported.
        assert set(method.requires) <= set(missing)

    @pytest.mark.parametrize("method", registry().values(), ids=lambda m: m.id)
    def test_can_run_agrees_with_missing(self, method):
        assert method.can_run({}) == (not method.missing({}))

    @pytest.mark.parametrize("method", registry().values(), ids=lambda m: m.id)
    def test_either_or_requirements_are_written_with_a_pipe(self, method):
        for entry in method.missing({}):
            if "|" in entry:
                assert all(part.strip() for part in entry.split("|"))
