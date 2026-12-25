"""Offline tests for exa-agent-run-verifier against synthetic runs with planted answers."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/exa-pack/skills/exa-agent-run-verifier"
SPEC = importlib.util.spec_from_file_location("exa_verify_run", SKILL / "scripts/verify_run.py")
verifier = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verifier)
FIXTURES = SKILL / "fixtures"
TRUTH = json.loads((FIXTURES / "ground-truth.json").read_text())


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


@pytest.mark.parametrize("name,verdict", TRUTH["verdicts"].items())
def test_verdicts(name, verdict):
    assert verifier.verify(load(name), {})["verdict"] == verdict


def test_field_states_match_ground_truth():
    report = verifier.verify(load("gaps"), {})
    assert {f["field"]: f["state"] for f in report["fields"]} == TRUTH["gaps"]
    assert report["schema_problems"] == [{"field": "companies.2.employees", "problem": "is not integer or null"}]


def test_completed_at_its_budget_is_not_accepted():
    report = verifier.verify(load("budget-stop"), {})
    assert report["status"] == "completed" and "cost cap" in report["reason"]


def test_too_few_records_is_partial():
    assert verifier.verify(load("clean"), {"companies": 2})["verdict"] == "accept"
    assert verifier.verify(load("clean"), {"companies": 20})["verdict"] == "partial"


@pytest.mark.parametrize("name", TRUTH["verdicts"])
@pytest.mark.parametrize("extra", [[], ["--json"]])
def test_values_never_reach_output(name, extra, capsys):
    verifier.main([str(FIXTURES / f"{name}.json"), *extra])
    assert not [v for v in TRUTH["never_in_output"] if v in capsys.readouterr().out]


@pytest.mark.parametrize("stop", ["something_new", None])
def test_unknown_stop_reason_is_not_accepted(stop):
    assert verifier.verify(load("clean") | {"stopReason": stop}, {})["verdict"] == "partial"


@pytest.mark.parametrize(
    "path", ["companies[0].name", "$.companies[0].name", "companies.0.name", "structured.companies[0].name"]
)
def test_field_path_styles_are_equal(path):
    assert verifier.normal(path) == "companies.0.name"


def test_unsupported_schema_rules_are_reported():
    run = load("clean")
    run["request"]["outputSchema"]["patternProperties"] = {}
    report = verifier.verify(run, {})
    assert report["schema_not_checked"] == ["patternProperties"]
    assert "patternProperties" in verifier.markdown(report)


def test_exit_codes(tmp_path, capsys):
    other = tmp_path / "a.json"
    other.write_text('{"object": "list"}')
    assert verifier.main([str(FIXTURES / "clean.json")]) == 0
    assert verifier.main([str(FIXTURES / "gaps.json")]) == 1
    assert verifier.main([str(other)]) == 2
    capsys.readouterr()
