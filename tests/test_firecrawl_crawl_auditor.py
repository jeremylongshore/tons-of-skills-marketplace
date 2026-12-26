"""Offline tests for the Firecrawl crawl auditor, its capture script and the shared read-only client."""

import json
import stat
import subprocess
import sys

import pytest

from tests.firecrawl_loader import PACK, fixtures, load_script, run_json

audit = load_script("firecrawl-crawl-auditor", "audit_crawl")
capture = load_script("firecrawl-crawl-auditor", "capture_job")
api = capture.api
DATA = fixtures("firecrawl-crawl-auditor")
JOB = "00000000-0000-4000-8000-000000000000"
KEY = "fc-SYNTHETIC-KEY"
TEXT = "SYNTHETIC PRIVATE PAGE TEXT"


@pytest.fixture(autouse=True)
def key(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", KEY)


class Wire:
    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []

    def __call__(self, request):
        self.sent.append(request)
        status, body = self.replies.pop(0)
        return status, json.dumps(body).encode()


BALANCE = (200, {"success": True, "data": {"remainingCredits": 5}})
NO_ERRORS = (200, {"errors": [], "robotsBlocked": []})


def page(path, text=TEXT):
    return {"markdown": text, "metadata": {"sourceURL": f"https://example.com{path}", "statusCode": 200}}


def test_job_that_looks_perfect_is_not(capsys):
    code, report = run_json(audit, capsys, DATA / "looks-perfect.json")
    assert code == 1 and report["job"]["completed"] == report["job"]["total"] == 14
    assert report["states"] == {
        "usable": 8, "error-page": 1, "blocked": 1, "empty": 1, "duplicate": 1, "suspect": 1, "truncated": 1,
        "failed": 2, "robots": 1,
    }  # fmt: skip
    assert "SYNTHETIC-SECRET" not in json.dumps(report)


def test_clean_job_passes(capsys):
    assert run_json(audit, capsys, DATA / "clean.json")[0] == 0


def test_first_page_of_a_long_result_is_caught(capsys):
    code, report = run_json(audit, capsys, DATA / "first-page-only.json")
    assert code == 1 and len(report["warnings"]) == 3


def test_failed_job_is_partial_even_when_its_pages_are_good(capsys):
    code, report = run_json(audit, capsys, DATA / "failed-job.json")
    assert code == 1 and "partial result" in report["warnings"][0]


def test_reaching_the_limit_is_reported(capsys):
    code, report = run_json(audit, capsys, DATA / "clean.json", "--limit", "7")
    assert code == 1 and "limit of 7" in report["warnings"][0]


def test_external_links_skipped_on_purpose_are_not_failures():
    body = {
        "status": "completed",
        "data": [page("/")],
        "errors_response": {"errors": [{"url": "https://o.example", "code": "EXTERNAL_LINK"}]},
    }
    report = audit.audit(body, None)
    assert report["verdict"] == "usable" and report["states"] == {"usable": 1, "skipped": 1}


def test_other_files_are_refused(tmp_path):
    (tmp_path / "a.json").write_text('{"hello": 1}')
    assert audit.main([str(tmp_path / "a.json")]) == 2


def test_capture_pages_through_results_and_keeps_no_text(tmp_path, capsys):
    base = f"https://api.firecrawl.dev/v2/crawl/{JOB}"
    first = {
        "status": "completed",
        "total": 2,
        "completed": 2,
        "data": [page("/a?token=SECRET")],
        "next": base + "?skip=1",
    }
    wire = Wire(BALANCE, (200, first), (200, {"status": "completed", "data": [page("/b", TEXT + " 2")]}), NO_ERRORS)
    out = tmp_path / "receipt.json"
    assert capture.main(["crawl", JOB, "--out", str(out)], wire) == 0
    saved = out.read_text()
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert not any(secret in saved + capsys.readouterr().out for secret in (KEY, TEXT, "SECRET"))
    assert all(request.get_method() == "GET" for request in wire.sent)
    assert audit.main([str(out)]) == 0


@pytest.mark.parametrize("link", ["https://evil.example/v2/crawl/x", "https://api.firecrawl.dev/v2/team/credit-usage"])
def test_a_next_link_elsewhere_is_never_followed(link):
    wire = Wire((200, {"status": "completed", "data": [page("/a")], "next": link}), NO_ERRORS)
    receipt = api.capture_job("crawl", JOB, wire)
    assert receipt["complete"] is False and len(wire.sent) == 2
    assert audit.audit(receipt, None)["verdict"] == "attention"


def test_endless_next_on_a_failed_job_stops():
    base = f"https://api.firecrawl.dev/v2/crawl/{JOB}"
    wire = Wire((200, {"status": "failed", "data": [page("/a")], "next": base + "?skip=1"}),
                (200, {"status": "failed", "data": [], "next": base + "?skip=1"}), NO_ERRORS)  # fmt: skip
    assert len(api.capture_job("crawl", JOB, wire)["data"]) == 1 and not wire.replies


def test_missing_key_and_bad_job_stop_before_any_request(tmp_path, monkeypatch, capsys):
    wire = Wire()
    assert capture.main(["crawl", "../team", "--out", str(tmp_path / "a")], wire) == 2
    monkeypatch.delenv("FIRECRAWL_API_KEY")
    assert capture.main(["crawl", JOB, "--out", str(tmp_path / "a")], wire) == 2
    assert "FIRECRAWL_API_KEY is not set" in capsys.readouterr().err and not wire.sent


def test_refusal_names_the_cause_without_the_key(tmp_path, capsys):
    assert capture.main(["batch", JOB, "--out", str(tmp_path / "a")], Wire((401, {}))) == 2
    error = capsys.readouterr().err
    assert "401" in error and KEY not in error


def test_receipt_is_never_overwritten(tmp_path):
    (tmp_path / "a").write_text("mine")
    wire = Wire(BALANCE, (200, {"status": "completed", "data": []}), NO_ERRORS)
    assert capture.main(["crawl", JOB, "--out", str(tmp_path / "a")], wire) == 2
    assert (tmp_path / "a").read_text() == "mine"


def test_bundled_copies_match_the_canonical_client():
    result = subprocess.run([sys.executable, str(PACK / "shared/sync_bundled.py")], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
