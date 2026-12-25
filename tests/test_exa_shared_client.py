"""Offline tests for the shared Exa client, the capture script and the two read-only fetches."""

from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal

import pytest

from tests.exa_loader import PACK, load_script

capture = load_script("exa-response-auditor", "capture_calls")
auditor = load_script("exa-response-auditor", "audit_responses")
spend = load_script("exa-spend-reconciler", "reconcile_spend")
verifier = load_script("exa-agent-run-verifier", "verify_run")
api = capture.exa_api
KEY = "SYNTHETIC-EXA-KEY"
PAGE = "SYNTHETIC PAGE TEXT"


@pytest.fixture(autouse=True)
def keys(monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", KEY)
    monkeypatch.setenv("EXA_SERVICE_KEY", KEY)


class Wire:
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, request):
        self.sent.append(request)
        status, body = self.replies.pop(0)
        return status, body if isinstance(body, bytes) else json.dumps(body).encode()


def plan(tmp_path, *rows):
    file = tmp_path / "requests.json"
    file.write_text(json.dumps([{"endpoint": e, "request": r} for e, r in rows]))
    return str(file)


def contents_reply(url):
    return 200, {
        "requestId": "syn",
        "results": [{"id": url, "url": url, "title": PAGE, "text": PAGE}],
        "statuses": [{"id": url, "status": "success", "source": "crawled"}],
        "costDollars": {"total": 0.001},
        "surprise": PAGE,
    }


def test_bundled_copies_match_the_canonical_client():
    result = subprocess.run([sys.executable, str(PACK / "shared/sync_bundled.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_ceiling_prices_match_the_spend_table():
    assert api.SEARCH_BASE == spend.json.loads(spend.PRICES.read_text())["search"]


@pytest.mark.parametrize(
    "endpoint,request_,price",
    [
        ("/search", {"query": "q"}, "0.007"),
        ("/search", {"query": "q", "numResults": 25, "contents": {"summary": True}}, "0.047"),
        ("/contents", {"urls": ["https://a.example"] * 4, "text": True, "highlights": True}, "0.008"),
    ],
)
def test_ceiling(endpoint, request_, price):
    assert api.ceiling(endpoint, request_) == Decimal(price)


@pytest.mark.parametrize(
    "endpoint,request_",
    [
        ("/agent/runs", {"query": "q"}),
        ("/answer", {"query": "q"}),
        (None, {}),
        ("/search", None),
        ("/contents", {"urls": ["https://a.example"], "subpages": 50}),
        ("/contents", {"urls": []}),
        ("/search", {"type": "new-type"}),
        ("/search", {"type": []}),
        ("/search", {"numResults": 10**9}),
        ("/search", {"contents": {"subpages": 5}}),
        ("/search", {"numResults": True}),
    ],
)
def test_requests_without_a_known_price_are_refused(endpoint, request_):
    with pytest.raises(api.ExaError):
        api.ceiling(endpoint, request_)


def test_without_a_ceiling_nothing_is_sent(tmp_path, capsys):
    wire = Wire()
    requests = plan(tmp_path, ("/search", {"query": "q"}))
    assert capture.main([requests, "--out", str(tmp_path / "out")], wire) == 0
    assert capture.main([requests, "--out", str(tmp_path / "out"), "--max-usd", "0.001"], wire) == 2
    assert not wire.sent and not (tmp_path / "out").exists()
    assert "at most $0.007" in capsys.readouterr().out


def test_receipts_are_private_and_hold_no_text_or_secrets(tmp_path, capsys):
    url = "https://user:pw@example.com/a?token=SYNTHETIC-TOKEN"
    wire = Wire(contents_reply(url), (200, {"results": []}))
    out = tmp_path / "out"
    requests = plan(tmp_path, ("/contents", {"urls": [url], "text": True}), ("/search", {"query": "private question"}))
    assert capture.main([requests, "--out", str(out), "--max-usd", "0.01"], wire) == 0
    saved = "".join(file.read_text() for file in out.iterdir()) + str(capsys.readouterr())
    for secret in (KEY, PAGE, "SYNTHETIC-TOKEN", "pw@", "private question", "surprise"):
        assert secret not in saved
    assert {file.stat().st_mode & 0o777 for file in out.iterdir()} == {0o600}
    assert [request.get_method() for request in wire.sent] == ["POST", "POST"]


def test_receipts_can_be_audited_and_priced(tmp_path):
    url = "https://example.com/a?page=2"
    wire = Wire(contents_reply(url))
    out = tmp_path / "out"
    capture.main(
        [plan(tmp_path, ("/contents", {"urls": [url], "text": True})), "--out", str(out), "--max-usd", "1"], wire
    )
    report = auditor.run([out])
    assert report["verdict"] == "usable" and report["freshness"] == {"live": 1}
    costs = spend.run([out], json.loads(spend.PRICES.read_text()), None, None, spend.dt.date(2026, 12, 26))
    assert costs["estimate"] == costs["list"] == Decimal("0.001")


def test_empty_page_stays_empty_in_a_receipt(tmp_path):
    url = "https://example.com/a"
    status, body = contents_reply(url)
    body["results"][0]["text"] = "  "
    call = api.receipt("/contents", {"urls": [url], "text": True}, status, body)
    assert auditor.audit_call(call)["rows"][0]["state"] == "empty"


def test_html_reply_is_a_false_success():
    call = api.receipt("/search", {"query": "q"}, 200, b"<html>SYNTHETIC PAGE TEXT</html>")
    assert PAGE not in json.dumps(call) and auditor.audit_call(call)["outcome"] == "false-success"


@pytest.mark.parametrize("status", [401, 402, 403, 429])
def test_capture_stops_at_a_refusal(tmp_path, status, capsys):
    wire = Wire((status, {"tag": "X", "error": KEY}))
    requests = plan(tmp_path, *[("/search", {"query": "q"})] * 3)
    assert capture.main([requests, "--out", str(tmp_path / "out"), "--max-usd", "1"], wire) == 1
    assert len(wire.sent) == 1 and KEY not in str(capsys.readouterr())


def test_run_is_fetched_with_get_and_never_with_another_path():
    wire = Wire((200, {"object": "agent_run"}))
    api.get_run("agent_run_1", wire)
    assert wire.sent[0].get_method() == "GET"
    assert wire.sent[0].full_url == "https://api.exa.ai/agent/runs/agent_run_1"
    for bad in ("a/cancel", "..", "a?x=1", ""):
        with pytest.raises(api.ExaError):
            api.get_run(bad, wire)


def test_usage_drops_the_key_secret_and_refuses_a_key_as_the_id():
    secret = "550e8400-e29b-41d4-a716-446655440000"
    wire = Wire((200, {"api_key_id": secret, "total_cost_usd": 1, "period": {}, "cost_breakdown": []}))
    assert secret not in json.dumps(api.get_usage("key_abc123", "2026-12-01", None, wire))
    assert "start_date=2026-12-01" in wire.sent[0].full_url
    with pytest.raises(api.ExaError):
        api.get_usage(secret, send=wire)


def test_error_text_from_exa_is_not_repeated():
    wire = Wire((403, {"tag": f"leak {KEY}", "error": KEY}))
    with pytest.raises(api.ExaError) as error:
        api.get_run("agent_run_1", wire)
    assert KEY not in str(error.value) and "403" in str(error.value)


def test_redirects_are_refused():
    assert api._RefuseRedirects().redirect_request(None, None, 302, "", {}, "https://evil.example") is None


def test_missing_keys_are_named(monkeypatch, capsys):
    monkeypatch.delenv("EXA_API_KEY")
    monkeypatch.delenv("EXA_SERVICE_KEY")
    assert verifier.main(["--run-id", "agent_run_1"]) == 2
    assert spend.main([str(PACK), "--fetch-usage", "key_abc123"]) == 2
    err = capsys.readouterr().err
    assert "EXA_API_KEY is not set" in err and "EXA_SERVICE_KEY is not set" in err


def test_a_capture_that_stops_early_is_reported_as_incomplete(tmp_path, capsys):
    wire = Wire((200, {"results": [{"url": "https://example.com"}]}), (429, {"tag": "RATE_LIMIT_EXCEEDED"}))
    out = tmp_path / "out"
    requests = plan(tmp_path, *[("/search", {"query": "q"})] * 3)
    assert capture.main([requests, "--out", str(out), "--max-usd", "1"], wire) == 1
    summary = json.loads((out / "capture.json").read_text())
    assert (summary["complete"], summary["saved_calls"], summary["planned_calls"]) == (False, 2, 3)
    report = auditor.run([out])
    assert report["verdict"] == "attention" and len(report["calls"]) == 2
    assert "2 of 3 planned calls saved" in auditor.markdown(report)


def test_capture_without_a_key_sends_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("EXA_API_KEY", raising=False)
    wire = Wire()
    requests = plan(tmp_path, ("/search", {"query": "q"}))
    assert capture.main([requests, "--out", str(tmp_path / "out"), "--max-usd", "1"], wire) == 2
    assert "EXA_API_KEY is not set" in capsys.readouterr().err and not wire.sent
    assert not (tmp_path / "out").exists()
