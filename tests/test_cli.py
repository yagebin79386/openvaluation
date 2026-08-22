"""The command line entry point."""

from __future__ import annotations

import json

import pytest

from openvaluation.cli import main

COMPANY = {
    "company": {"sector": "saas", "stage": "seed", "region": "us"},
    "financials": {"revenue": {"arr": 480_000, "annual": 520_000}},
    "berkus": {"sound_idea": 1.0, "prototype": 0.8},
    "scorecard": {"management_team": 1.25},
    "exit": {"value": 50_000_000, "years": 5},
}


@pytest.fixture
def company_file(tmp_path):
    path = tmp_path / "company.json"
    path.write_text(json.dumps(COMPANY), encoding="utf-8")
    return path


class TestValuing:
    def test_runs_every_applicable_method(self, company_file, capsys):
        assert main([str(company_file)]) == 0

        out = capsys.readouterr().out
        assert "methods ran" in out
        assert "berkus" in out

    def test_runs_one_method(self, company_file, capsys):
        assert main([str(company_file), "--method", "berkus"]) == 0

        assert "USD" in capsys.readouterr().out

    def test_explains_a_derivation(self, company_file, capsys):
        main([str(company_file), "--method", "berkus", "--explain"])

        out = capsys.readouterr().out
        assert "Steps" in out
        assert "Limitations" in out
        assert "Sources" in out

    def test_reports_a_method_that_cannot_run(self, company_file, capsys):
        assert main([str(company_file), "--method", "ev_ebitda"]) == 1

        assert "financials.ebitda" in capsys.readouterr().err

    def test_narrows_to_a_stage(self, company_file, capsys):
        main([str(company_file), "--stage", "seed", "--json"])

        payload = json.loads(capsys.readouterr().out)
        assert "ev_ebitda" not in {v["method"] for v in payload["valuations"]}

    def test_sets_the_currency(self, company_file, capsys):
        main([str(company_file), "--currency", "EUR", "--json"])

        assert json.loads(capsys.readouterr().out)["currency"] == "EUR"

    def test_reports_failure_when_nothing_runs(self, tmp_path, capsys):
        path = tmp_path / "empty.json"
        path.write_text("{}", encoding="utf-8")

        assert main([str(path), "--method", "scorecard"]) == 1


class TestReadiness:
    def test_lists_ready_and_blocked(self, company_file, capsys):
        assert main([str(company_file), "--readiness"]) == 0

        out = capsys.readouterr().out
        assert "Ready to run" in out
        assert "Blocked" in out
        assert "Most useful things to find out" in out

    def test_emits_json(self, company_file, capsys):
        main([str(company_file), "--readiness", "--json"])

        payload = json.loads(capsys.readouterr().out)
        assert "ready" in payload and "unlocks" in payload


class TestJsonOutput:
    def test_a_full_run_serialises(self, company_file, capsys):
        main([str(company_file), "--json"])

        payload = json.loads(capsys.readouterr().out)
        assert payload["valuations"]
        assert payload["median"] > 0

    def test_one_method_serialises(self, company_file, capsys):
        main([str(company_file), "--method", "berkus", "--json"])

        payload = json.loads(capsys.readouterr().out)
        assert payload["method"] == "berkus"
        assert payload["steps"]


class TestArguments:
    def test_lists_methods(self, capsys):
        assert main(["--list-methods"]) == 0

        assert "berkus" in capsys.readouterr().out

    def test_a_missing_file_is_reported(self, tmp_path, capsys):
        assert main([str(tmp_path / "absent.json")]) == 2

        assert "openvaluation:" in capsys.readouterr().err

    def test_malformed_json_is_reported(self, tmp_path, capsys):
        path = tmp_path / "broken.json"
        path.write_text("{not json", encoding="utf-8")

        assert main([str(path)]) == 2

    def test_requires_a_file(self, capsys):
        with pytest.raises(SystemExit):
            main([])

    def test_rejects_an_unknown_method(self):
        with pytest.raises(SystemExit):
            main(["x.json", "--method", "astrology"])

    def test_reports_its_version(self, capsys):
        with pytest.raises(SystemExit) as exit_info:
            main(["--version"])

        assert exit_info.value.code == 0
        assert "openvaluation" in capsys.readouterr().out
