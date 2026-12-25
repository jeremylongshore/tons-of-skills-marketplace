"""Offline tests for exa-spend-reconciler against synthetic calls with known totals."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/exa-pack/skills/exa-spend-reconciler"
SPEC = importlib.util.spec_from_file_location("exa_reconcile_spend", SKILL / "scripts/reconcile_spend.py")
spend = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(spend)
PRICES = json.loads((SKILL / "references/prices.json").read_text())
TRUTH = json.loads((SKILL / "fixtures/ground-truth.json").read_text())
CALLS, USAGE = SKILL / "fixtures/calls", SKILL / "fixtures/usage.json"
TODAY = dt.date(2026, 12, 26)


def test_totals_match_ground_truth():
    report = spend.run([CALLS], PRICES, spend.read_usage(USAGE), None, TODAY)
    assert report["calls"] == TRUTH["calls"]
    assert report["list"] == Decimal(TRUTH["list"])
    assert report["estimate"] == Decimal(TRUTH["estimate"])
    assert report["usage"]["total"] == Decimal(TRUTH["billed"])
    assert {k: report[k] for k in ("unpriced", "unestimated", "failed")} == {
        k: TRUTH[k] for k in ("unpriced", "unestimated", "failed")
    }


def test_key_secret_never_reaches_output(capsys):
    for extra in ([], ["--json"]):
        spend.main([str(CALLS), "--usage", str(USAGE), *extra])
        captured = capsys.readouterr()
        assert not [s for s in TRUTH["never_in_output"] if s in captured.out + captured.err]


def test_without_usage_the_report_says_not_reconciled():
    text = spend.markdown(spend.run([CALLS], PRICES, None, None, TODAY))
    assert "not reconciled to billing" in text


def test_forecast_uses_only_calls_with_an_estimate():
    report = spend.run([CALLS], PRICES, None, 1000, TODAY)
    assert report["forecast"]["total"] == Decimal(TRUTH["estimate"]) / 8 * 1000


@pytest.mark.parametrize("cost", [True, -1, "nan", "inf", None, [], "x"])
def test_bad_costs_are_missing_not_zero(tmp_path, cost):
    file = tmp_path / "a.json"
    file.write_text(
        json.dumps({"endpoint": "/answer", "http_status": 200, "response": {"costDollars": {"total": cost}}})
    )
    assert spend.run([file], PRICES, None, None, TODAY)["unestimated"] == ["a.json"]


def test_json_lines_and_invalid_rows(tmp_path):
    file = tmp_path / "log.jsonl"
    file.write_text(
        '{"endpoint": "/answer", "http_status": 200, "response": {"costDollars": {"total": 0.005}}}\nbroken\n'
    )
    report = spend.run([file], PRICES, None, None, TODAY)
    assert report["calls"] == 1 and report["invalid"] == ["log.jsonl:2"]


def test_old_prices_are_called_stale():
    assert "STALE" in spend.markdown(spend.run([CALLS], PRICES, None, None, dt.date(2027, 6, 1)))


def test_exit_codes(tmp_path, capsys):
    assert spend.main([str(CALLS / "answer.json")]) == 0
    assert spend.main([str(CALLS)]) == 1
    assert spend.main([str(tmp_path)]) == 2
    assert spend.main([str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()


def test_a_group_without_a_price_shows_no_zero():
    text = spend.markdown(spend.run([CALLS / "agent-auto.json"], PRICES, None, None, TODAY))
    assert "| /agent/runs auto (default) | 1 | - | $1.4000 | 1 | 0 |" in text
