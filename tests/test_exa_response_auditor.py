"""Offline tests for exa-response-auditor against synthetic calls with planted answers."""

from __future__ import annotations

import importlib.util
import json
from collections import Counter
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/exa-pack/skills/exa-response-auditor"
SPEC = importlib.util.spec_from_file_location("exa_audit_responses", SKILL / "scripts/audit_responses.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
TRUTH = json.loads((SKILL / "fixtures/ground-truth.json").read_text())


@pytest.fixture(scope="module")
def report():
    return audit.run([SKILL / "fixtures/calls"])


def contents(urls, statuses, results, **request):
    call = {
        "endpoint": "/contents",
        "http_status": 200,
        "request": {"urls": urls, "text": True, **request},
        "response": {"statuses": statuses, "results": results},
    }
    return audit.audit_call(call)


def test_url_states_and_freshness_match_ground_truth(report):
    rows = [r for c in report["calls"] if c["endpoint"] == "/contents" for r in c["rows"]]
    assert len(rows) == TRUTH["contents_urls"]
    assert Counter(r["state"] for r in rows) == TRUTH["contents_states"]
    assert Counter(r["freshness"] for r in rows if r["state"] == "usable") == TRUTH["contents_freshness"]


def test_call_outcomes_match_ground_truth(report):
    assert report["outcomes"] == TRUTH["outcomes"]
    retry = {c["file"]: c["retry"] for c in report["calls"]}
    assert {name: retry[name] for name in TRUTH["retry"]} == TRUTH["retry"]


@pytest.mark.parametrize("render", [audit.markdown, json.dumps])
def test_page_text_and_url_secrets_never_reach_output(report, render):
    text = render(report)
    assert not [secret for secret in TRUTH["never_in_output"] if secret in text]


def test_url_credentials_are_dropped():
    assert audit.shown("https://user:pw@example.com/a?k=v#f") == "https://example.com/a?…"


@pytest.mark.parametrize(
    "max_age,source,expected",
    [
        (None, "cached", "cached, any age"),
        (-1, "cached", "cached, any age"),
        (0, "cached", "unconfirmed"),
        (24, "cached", "unconfirmed"),
        (0, "crawled", "live"),
        (0, None, "not reported"),
    ],
)
def test_freshness_is_never_overstated(max_age, source, expected):
    url = "https://example.com/a"
    out = contents(
        [url],
        [{"id": url, "status": "success", "source": source}],
        [{"id": url, "url": url, "text": "x"}],
        maxAgeHours=max_age,
    )
    assert out["rows"][0]["freshness"] == expected


def test_result_with_a_different_url_is_matched_by_id():
    url = "http://example.com/a"
    out = contents(
        [url], [{"id": url, "status": "success"}], [{"id": url, "url": "https://example.com/a/", "text": "x"}]
    )
    assert out["rows"][0]["state"] == "usable"


@pytest.mark.parametrize(
    "status,tag,retry",
    [
        (402, "NO_MORE_CREDITS", False),
        (429, "RATE_LIMIT_EXCEEDED", True),
        (403, "PROHIBITED_CONTENT", False),
        (418, "NEW_TAG", None),
    ],
)
def test_errors_say_whether_to_retry(status, tag, retry):
    out = audit.audit_call({"endpoint": "/search", "http_status": status, "response": {"tag": tag}})
    assert out["outcome"] == "failed" and out["retry"] is retry


def test_page_that_mentions_rate_limits_is_not_a_throttle():
    out = audit.audit_call(
        {
            "endpoint": "/search",
            "http_status": 200,
            "request": {"text": True},
            "response": {"results": [{"url": "https://example.com", "text": "Rate limit guide"}]},
        }
    )
    assert out["outcome"] == "ok" and out["rows"][0]["state"] == "usable"


@pytest.mark.parametrize("body", ["[]", "{}", "not json", '{"endpoint": "/search"}'])
def test_unusable_input_is_never_called_usable(tmp_path, body, capsys):
    file = tmp_path / "a.json"
    file.write_text(body)
    assert audit.main([str(file)]) == 2
    capsys.readouterr()


def test_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(
        json.dumps(
            {
                "endpoint": "/search",
                "http_status": 200,
                "request": {},
                "response": {"results": [{"url": "https://example.com"}]},
            }
        )
    )
    assert audit.main([str(good)]) == 0
    assert audit.main([str(SKILL / "fixtures/calls")]) == 1
    assert audit.main([str(tmp_path / "missing.json")]) == 2
    capsys.readouterr()
