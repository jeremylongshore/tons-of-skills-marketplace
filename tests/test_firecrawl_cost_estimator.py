"""Offline tests for the Firecrawl cost estimator."""

import json

import pytest

from tests.firecrawl_loader import fixtures, load_script, run_json

cost = load_script("firecrawl-cost-estimator", "estimate_cost")
PRICES = json.loads(cost.PRICES.read_text())
DATA = fixtures("firecrawl-cost-estimator")
ONE_PAGE_PDFS = [{"type": "pdf", "maxPages": 1}]


@pytest.mark.parametrize(
    "request_, ceiling",
    [
        ({"endpoint": "scrape"}, 1),
        ({"endpoint": "scrape", "formats": [{"type": "json"}], "zeroDataRetention": True}, 6),
        ({"endpoint": "scrape", "formats": ["json"], "redactPII": True}, 9),
        ({"endpoint": "scrape", "formats": ["markdown", "changeTracking"]}, 1),
        ({"endpoint": "scrape", "formats": [{"type": "changeTracking", "modes": ["json"]}]}, 5),
        ({"endpoint": "search", "limit": 11}, 4),
        ({"endpoint": "search", "limit": 10, "scrapeOptions": {"formats": ["markdown"]}}, 12),
        ({"endpoint": "search", "limit": 10, "sources": ["web", "news"]}, 4),
        ({"endpoint": "crawl"}, 10_000),
        ({"endpoint": "crawl", "limit": 100}, 100),
        ({"endpoint": "crawl", "limit": 500, "scrape_options": {"formats": ["markdown", "json"], "redact_pii": True}}, 4_500),
        ({"endpoint": "crawl", "limit": 10, "zeroDataRetention": True, "scrapeOptions": {}}, 20),
        ({"endpoint": "crawl", "limit": 10, "scrapeOptions": {"parsers": [{"type": "pdf", "maxPages": 5}]}}, 50),
        ({"endpoint": "map", "runs": 3}, 3),
        ({"endpoint": "agent"}, 2_500),
        ({"endpoint": "agent", "max_credits": 50}, 50),
        ({"endpoint": "interact", "minutes": 0, "prompt": True}, 7),
        ({"endpoint": "interact", "minutes": 2, "zeroDataRetention": True}, 8),
        ({"endpoint": "batch", "urls": ["https://a.example", "https://b.example"], "options": {"formats": ["json"]}}, 10),
        ({"endpoint": "scrape", "pdf_pages": 46}, 46),
        ({"endpoint": "scrape", "pdf_pages": 10, "redactPII": True}, 50),
    ],
)  # fmt: skip
def test_ceilings_follow_the_billing_rules(request_, ceiling):
    assert cost.estimate_one(request_, PRICES)["ceiling"] == ceiling


@pytest.mark.parametrize(
    "bad",
    [
        {"endpoint": "monitor"},
        {"endpoint": "scrape", "formats": ["hologram"]},
        {"endpoint": "batch"},
        {"endpoint": "crawl", "limit": -1},
        {"endpoint": "scrape", "url": "https://www.linkedin.com/in/x"},
    ],
)
def test_unknown_prices_are_refused(bad):
    with pytest.raises(cost.Refused):
        cost.estimate_one(bad, PRICES)


def plan(tmp_path, body):
    (tmp_path / "plan.json").write_text(json.dumps(body))
    return tmp_path / "plan.json"


def test_planned_work_without_caps_needs_attention(capsys):
    code, report = run_json(cost, capsys, DATA / "plan.json", "--rate", "hobby")
    assert code == 1 and report["ceiling"] == 92_516 and report["expected"] is None and report["pdf_pages_uncapped"]


def test_a_field_without_a_known_price_is_named_and_never_exits_clean(tmp_path, capsys):
    code, report = run_json(cost, capsys, plan(tmp_path, {"endpoint": "crawl", "limit": 5, "Limit": 9}))
    assert code == 1 and "NOT PRICED" in report["rows"][0]["notes"][0] and "Limit" in report["rows"][0]["notes"][0]


@pytest.mark.parametrize(
    "body, fits",
    [
        ({"endpoint": "crawl", "scrapeOptions": {"formats": ["json"], "parsers": ONE_PAGE_PDFS}}, "limit: 400"),
        ({"endpoint": "agent"}, "maxCredits: 2000"),
        ({"endpoint": "crawl", "limit": 5, "runs": 4_000}, "nothing: one page costs more than the budget"),
    ],
)
def test_budget_gives_a_limit_that_fits(tmp_path, capsys, body, fits):
    code, report = run_json(cost, capsys, plan(tmp_path, body), "--budget", "2000")
    assert code == 1 and report["rows"][0]["fits_budget"] == fits


def test_the_suggested_limit_really_fits(tmp_path, capsys):
    body = {"endpoint": "crawl", "limit": 400, "scrapeOptions": {"formats": ["json"], "parsers": ONE_PAGE_PDFS}}
    code, report = run_json(cost, capsys, plan(tmp_path, body), "--budget", "2000")
    assert code == 0 and report["ceiling"] == 2_000 and not report["pdf_pages_uncapped"]


def test_the_saved_estimate_is_the_printed_one_and_is_never_overwritten(tmp_path, capsys):
    out = tmp_path / "estimate.md"
    args = [str(plan(tmp_path, {"endpoint": "map"})), "--out", str(out)]
    assert cost.main(args) == 0 and out.read_text() == capsys.readouterr().out
    assert cost.main(args) == 2


def test_old_prices_say_so(tmp_path, capsys):
    assert cost.main([str(plan(tmp_path, {"endpoint": "map"})), "--today", "2027-06-01"]) == 1
    assert "STALE" in capsys.readouterr().out


@pytest.mark.parametrize(
    "request_, budget, fits",
    [
        ({"endpoint": "crawl", "limit": 1000, "pdf_pages": 510, "pdf_files": 10}, 2000, "limit: 1500"),
        ({"endpoint": "crawl", "limit": 2000, "pdf_pages": 5000, "pdf_files": 10}, 2000, "nothing: the further PDF"),
        ({"endpoint": "crawl", "limit": 10, "runs": 3, "pdf_pages": 11}, 90, "limit: 20"),
        ({"endpoint": "agent", "runs": 5}, 3, "nothing"),
    ],
)
def test_the_suggested_limit_really_fits_the_budget(request_, budget, fits):
    row = cost.estimate_one(request_, PRICES, budget)
    assert row["fits_budget"].startswith(fits)
    if fits.startswith("limit"):
        again = request_ | {"limit": int(row["fits_budget"].split(": ")[1])}
        assert cost.estimate_one(again, PRICES)["ceiling"] <= budget
        assert cost.estimate_one(again | {"limit": again["limit"] + 1}, PRICES)["ceiling"] > budget


def test_unparsed_pdfs_are_left_open_because_large_ones_are_billed_per_page():
    for request in ({"parsers": []}, {"formats": ["rawBase64"], "parsers": []}):
        row = cost.estimate_one({"endpoint": "scrape", **request}, PRICES)
        assert row["ceiling"] == 1 and row["pdf_pages_uncapped"] and "over 10 MB" in row["pdf_note"]


def test_free_things_are_known_to_be_free():
    fields = {"endpoint": "batch", "urls": ["https://a.example"], "proxy": "auto", "ignore_invalid_urls": True}
    row = cost.estimate_one(fields | {"formats": ["branding"]}, PRICES)
    assert row["ceiling"] == 1 and not row["look"]
    papers = {"endpoint": "search", "limit": 10, "sources": ["web", {"type": "papers"}]}
    assert cost.estimate_one(papers, PRICES)["ceiling"] == 2
    assert cost.estimate_one(papers | {"sources": ["papers"]}, PRICES)["ceiling"] == 0
