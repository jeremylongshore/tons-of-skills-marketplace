"""Offline tests for the Firecrawl spend reconciler."""

import json

import pytest

from tests.firecrawl_loader import fixtures, load_script, run_json

spend = load_script("firecrawl-spend-reconciler", "reconcile_spend")
PRICES = json.loads(spend.PRICES.read_text())
DATA = fixtures("firecrawl-spend-reconciler")
CRAWLS = fixtures("firecrawl-crawl-auditor")


@pytest.mark.parametrize(
    "request_, ceiling",
    [
        ({"endpoint": "scrape"}, 1),
        ({"endpoint": "scrape", "formats": [{"type": "json"}], "zeroDataRetention": True}, 6),
        ({"endpoint": "scrape", "formats": ["json"], "redactPII": True}, 9),
        ({"endpoint": "search", "limit": 11}, 4),
        ({"endpoint": "search", "limit": 10, "scrapeOptions": {"formats": ["markdown"]}}, 12),
        ({"endpoint": "crawl"}, 10_000),
        ({"endpoint": "crawl", "limit": 100}, 100),
        ({"endpoint": "map", "runs": 3}, 3),
        ({"endpoint": "agent"}, 2_500),
        ({"endpoint": "agent", "maxCredits": 50}, 50),
        ({"endpoint": "interact", "minutes": 0, "prompt": True}, 7),
        ({"endpoint": "interact", "minutes": 2, "zeroDataRetention": True}, 8),
        ({"endpoint": "batch", "pages": 2, "pdf_pages": 10}, 12),
        ({"endpoint": "scrape", "pdf_pages": 10, "redactPII": True}, 51),
    ],
)
def test_ceilings_follow_the_billing_page(request_, ceiling):
    assert spend.estimate_one(request_, PRICES)["ceiling"] == ceiling


@pytest.mark.parametrize(
    "bad",
    [
        {"endpoint": "monitor"},
        {"endpoint": "scrape", "formats": ["hologram"]},
        {"endpoint": "batch"},
        {"endpoint": "crawl", "limit": -1},
    ],
)
def test_unknown_prices_are_refused(bad):
    with pytest.raises(spend.Refused):
        spend.estimate_one(bad, PRICES)


def test_planned_work_without_caps_needs_attention(capsys):
    code, report = run_json(spend, capsys, "estimate", DATA / "plan.json", "--rate", "hobby")
    assert code == 1 and report["ceiling"] == 92_516 and report["expected"] is None


def test_finished_jobs_are_compared_only_when_complete(capsys):
    code, report = run_json(
        spend,
        capsys,
        "jobs",
        *(CRAWLS / f"{name}.json" for name in ("clean", "failed-job", "first-page-only", "looks-perfect")),
    )
    assert code == 1
    assert {row["file"]: row["result"] for row in report["rows"]} == {
        "clean.json": "matches",
        "failed-job.json": "not comparable",
        "first-page-only.json": "not comparable",
        "looks-perfect.json": "matches",
    }


def test_blocked_pages_are_free_and_error_pages_are_not():
    def job(status, reported):
        return {
            "status": "completed",
            "creditsUsed": reported,
            "data": [{"metadata": {"statusCode": status, "sourceURL": "https://example.com"}}],
        }

    assert spend.audit_job(job(403, 0), PRICES, {})["result"] == "matches"
    assert spend.audit_job(job(404, 1), PRICES, {})["on_error_pages"] == 1
    assert spend.audit_job(job(200, 5), PRICES, {})["result"] == "higher than expected"
    assert spend.audit_job(job(200, 5), PRICES, {"formats": ["json"]})["result"] == "matches"


def test_redacted_pdfs_cost_more_for_each_page_after_the_first():
    meta = {"statusCode": 200, "sourceURL": "https://example.com/a.pdf", "numPages": 10, "totalPages": 10}
    body = {"status": "completed", "creditsUsed": 51, "data": [{"metadata": meta}]}
    assert spend.audit_job(body, PRICES, {"redactPII": True})["result"] == "matches"


def test_provider_priced_sites_are_not_guessed():
    body = {
        "status": "completed",
        "creditsUsed": 30,
        "data": [{"metadata": {"statusCode": 200, "sourceURL": "https://www.linkedin.com/in/x"}}],
    }
    assert spend.audit_job(body, PRICES, {})["result"] == "not comparable"


def test_usage_ranks_keys_and_reads_the_account_without_showing_the_key(capsys, monkeypatch):
    code, report = run_json(spend, capsys, "usage", "--saved", DATA / "usage.json")
    assert code == 0 and report["total"] == 5_255 and report["rows"][0]["credits"] == 4_055
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-SYNTHETIC-KEY")
    replies = [
        {"data": {"remainingCredits": 945, "billingPeriodEnd": "2026-12-31T00:00:00Z"}},
        json.loads((DATA / "usage.json").read_text()),
    ]
    sent = []

    def wire(request):
        sent.append(request.full_url)
        return 200, json.dumps(replies.pop(0)).encode()

    assert spend.main(["usage"], wire) == 0
    out = capsys.readouterr().out
    assert "945" in out and "SYNTHETIC-KEY" not in out and sent[1].endswith("byApiKey=true")


def test_missing_key_is_named(monkeypatch, capsys):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    assert spend.main(["usage"]) == 2 and "FIRECRAWL_API_KEY is not set" in capsys.readouterr().err


def test_old_prices_say_so(capsys):
    assert spend.main(["--today", "2027-06-01", "usage", "--saved", str(DATA / "usage.json")]) == 1
    assert "STALE" in capsys.readouterr().out
