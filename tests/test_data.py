"""Reading company data: coercion, presence, dotted paths."""

from __future__ import annotations

import pytest

from openvaluation import CompanyData, MissingInput
from openvaluation.data import as_number, coerce, is_present


class TestAsNumber:
    @pytest.mark.parametrize(
        "raw, expected",
        [
            (5, 5.0),
            (5.5, 5.5),
            (0, 0.0),
            (-3, -3.0),
            ("1200000", 1200000.0),
            ("1,200,000", 1200000.0),
            ("  42 ", 42.0),
            ("1_000", 1000.0),
            ({"value": 750}, 750.0),
            ({"amount": 750}, 750.0),
            ({"value": "1,000", "currency": "EUR"}, 1000.0),
        ],
    )
    def test_reads_what_it_can(self, raw, expected):
        assert as_number(raw) == expected

    @pytest.mark.parametrize("raw", [None, "", "   ", "abc", "€1.2m", {}, {"currency": "EUR"}, []])
    def test_returns_none_for_the_rest(self, raw):
        assert as_number(raw) is None

    def test_rejects_booleans(self):
        # True is not a quantity, and float(True) == 1.0 would hide that.
        assert as_number(True) is None
        assert as_number(False) is None


class TestIsPresent:
    @pytest.mark.parametrize("raw", [1, 0.5, "text", ["a"], {"value": 5}, True, False])
    def test_information_is_present(self, raw):
        assert is_present(raw)

    @pytest.mark.parametrize("raw", [None, "", "   ", [], {}, 0, 0.0, -1, {"value": 0}])
    def test_nothing_is_not(self, raw):
        assert not is_present(raw)

    def test_zero_is_absent_because_it_says_nothing(self):
        # Zero revenue and unknown revenue are the same input to these methods.
        assert not is_present(0)
        assert not is_present({"value": 0, "currency": "USD"})


class TestCompanyData:
    @pytest.fixture
    def data(self):
        return CompanyData({
            "company": {"sector": "SaaS", "stage": "seed"},
            "financials": {"revenue": {"arr": {"value": 480_000, "currency": "USD"}},
                           "growth_rate": 40},
            "team": {"founders": ["ann", "bo"], "size": 12},
            "empty": {"nothing": None, "zero": 0},
        })

    def test_reads_a_nested_path(self, data):
        assert data.number("financials.revenue.arr") == 480_000

    def test_missing_paths_return_the_default(self, data):
        assert data.get("nope.nope") is None
        assert data.number("nope.nope", 7) == 7

    def test_does_not_walk_into_non_mappings(self, data):
        assert data.get("company.sector.deeper") is None

    def test_has_follows_presence_rules(self, data):
        assert data.has("financials.revenue.arr")
        assert not data.has("empty.nothing")
        assert not data.has("empty.zero")

    def test_contains_is_has(self, data):
        assert "team.size" in data
        assert "empty.zero" not in data

    def test_text_lowercases(self, data):
        assert data.text("company.sector") == "saas"

    def test_text_unwraps_objects(self):
        assert CompanyData({"a": {"b": {"type": "Subscription"}}}).text("a.b") == "subscription"

    def test_count_measures_lists(self, data):
        assert data.count("team.founders") == 2

    def test_count_accepts_a_bare_number(self, data):
        assert data.count("team.size") == 12

    def test_count_of_nothing_is_zero(self, data):
        assert data.count("nope") == 0
        assert data.count("company.sector") == 0

    @pytest.mark.parametrize(
        "raw, expected",
        [(40, 0.40), (0.4, 0.4), (150, 1.5), (1, 1.0), (0.01, 0.01), (-20, -0.2)],
    )
    def test_rate_normalises_percentages(self, raw, expected):
        assert CompanyData({"g": raw}).rate("g") == pytest.approx(expected)

    def test_rate_defaults_when_absent(self):
        assert CompanyData({}).rate("g", 0.25) == 0.25

    def test_reads_are_recorded_without_duplicates(self, data):
        data.number("team.size")
        data.number("team.size")
        data.has("company.sector")

        assert data.reads == ("team.size", "company.sector")

    def test_require_names_every_missing_field_at_once(self, data):
        with pytest.raises(MissingInput) as caught:
            data.require("some_method", "team.size", "nope.one", "nope.two")

        assert caught.value.paths == ("nope.one", "nope.two")
        assert "some_method" in str(caught.value)

    def test_require_passes_when_everything_is_there(self, data):
        data.require("m", "team.size", "company.sector")

    def test_rejects_a_non_mapping(self):
        with pytest.raises(TypeError, match="must be a mapping"):
            CompanyData(["not", "a", "dict"])

    def test_empty_is_fine(self):
        assert CompanyData().number("anything") is None
        assert CompanyData(None).raw == {}


class TestCoerce:
    def test_passes_company_data_through(self):
        original = CompanyData({"a": 1})

        assert coerce(original) is original

    def test_wraps_a_dict(self):
        assert isinstance(coerce({"a": 1}), CompanyData)

    def test_wraps_none(self):
        assert coerce(None).raw == {}
