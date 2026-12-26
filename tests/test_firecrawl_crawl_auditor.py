"""Offline tests for the Firecrawl crawl auditor, its capture script and the shared read-only client."""

import csv
import json
import stat

import pytest

from tests.firecrawl_loader import fixtures, load_script, run_json

audit = load_script("firecrawl-crawl-auditor", "audit_crawl")
capture = load_script("firecrawl-crawl-auditor", "capture_job")
api = capture.api
DATA = fixtures("firecrawl-crawl-auditor")
JOB = "00000000-0000-4000-8000-000000000000"
KEY = "fc-SYNTHETIC-KEY"
TEXT = "SYNTHETIC PRIVATE PAGE TEXT " * 10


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
        "data": [page("/"), page("/2", TEXT + "2")],
        "errors_response": {"errors": [{"url": "https://o.example", "code": "EXTERNAL_LINK"}]},
    }
    report = audit.audit(body, None)
    assert report["verdict"] == "usable" and report["states"] == {"usable": 2, "skipped": 1}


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
    saved, printed = out.read_text(), capsys.readouterr().out
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    assert not any(secret in saved + printed for secret in (KEY, TEXT.strip()))
    # The receipt keeps the exact URL, because a retry needs it. The report never shows the query.
    assert "token=SECRET" in saved and "token=SECRET" not in printed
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


def job(*pages, **extra):
    return {"status": "completed", "data": list(pages), "errors_response": {"errors": []}, **extra}


def states(body, **kwargs):
    return [row["state"] for row in audit.audit(body, **kwargs)["rows"]]


def test_one_login_page_on_every_url_is_never_usable(capsys):
    code, report = run_json(audit, capsys, DATA / "login-wall.json")
    assert code == 1 and report["states"] == {"repeated": 12} and report["credits_on_unusable_pages"] == 12


def test_redirects_to_one_page_are_caught_when_the_text_varies():
    pages = [page(f"/{n}", TEXT + str(n)) for n in range(5)]
    for item in pages:
        item["metadata"]["url"] = "https://example.com/login"
    assert set(states(job(*pages))) == {"repeated"}


@pytest.mark.parametrize(
    "change, state",
    [
        ({"markdown": "Page not found"}, "suspect"),
        ({"markdown": "", "html": "<div></div>"}, "empty"),
        ({"json": {"jobs": [], "name": None}}, "empty"),
        ({"json": {"count": 0}}, "usable"),
        ({"metadata": {"statusCode": 200, "partial": True}}, "suspect"),
        ({"metadata": {"statusCode": 503}}, "temporary"),
        ({"metadata": {"statusCode": 429}}, "temporary"),
        ({"metadata": {"statusCode": 403}}, "blocked"),
        ({"markdown": None, "branding": {"color": "red"}}, "usable"),
    ],
)
def test_page_states(change, state):
    assert states(job(page("/a") | change, page("/b", TEXT + "b")))[0] == state


def test_python_sdk_files_read_like_the_api():
    item = {"markdown": TEXT, "raw_html": None, "metadata": {"source_url": "https://example.com/a", "status_code": 404}}
    report = audit.audit(job(item, credits_used=3))
    assert report["rows"][0]["state"] == "error-page" and report["job"]["creditsUsed"] == 3


def test_a_single_scrape_and_a_bare_list_are_accepted():
    assert states({"success": True, "data": page("/a")}) == ["usable"]
    assert audit.audit({"success": True, "data": page("/a")})["verdict"] == "usable"
    assert "bare list" in " ".join(audit.audit([page("/a")])["warnings"])


def test_a_job_that_found_too_little_is_not_clean():
    assert "No pages" in audit.audit(job())["warnings"][0]
    assert "Only one page" in audit.audit(job(page("/")))["warnings"][0]


@pytest.mark.parametrize(
    "text",
    [
        "https://example.com/a/\nhttps://example.com/lost?id=1\n",
        "<urlset><url><loc>https://example.com/a</loc></url><url><loc>https://example.com/lost?id=1</loc></url></urlset>",
        '{"links": [{"url": "https://example.com/a"}, {"url": "https://example.com/lost?id=1"}]}',
    ],
)
def test_expected_pages_that_never_came_back_are_listed(tmp_path, text):
    (tmp_path / "list").write_text(text)
    report = audit.audit(job(page("/a"), page("/b", TEXT + "b")), expected=audit.expected_urls(tmp_path / "list"))
    assert [row["url"] for row in report["rows"] if row["state"] == "missing"] == ["https://example.com/lost?id=1"]


def test_the_files_say_what_to_do_and_a_retry_keeps_the_settings(tmp_path, capsys):
    bad = page("/busy?id=7") | {"metadata": {"sourceURL": "https://user:pw@example.com/busy?id=7", "statusCode": 503}}
    (tmp_path / "job.json").write_text(json.dumps(job(page("/a"), bad)))
    request = {
        "url": "https://example.com",
        "limit": 9,
        "zeroDataRetention": True,
        "scrapeOptions": {"formats": ["html"]},
    }
    (tmp_path / "request.json").write_text(json.dumps(request))
    out = tmp_path / "out"
    args = [str(tmp_path / "job.json"), "--request", str(tmp_path / "request.json"), "--out-dir", str(out)]
    assert audit.main(args) == 1
    rows = list(csv.DictReader((out / "pages.csv").open()))
    assert [(row["url"], row["action"]) for row in rows] == [
        ("https://example.com/a", "keep"),
        ("https://example.com/busy?id=7", "retry"),
    ]
    assert json.loads((out / "retry-request.json").read_text()) == {
        "urls": ["https://example.com/busy?id=7"],
        "formats": ["html"],
        "zeroDataRetention": True,
    }
    assert all(stat.S_IMODE(file.stat().st_mode) == 0o600 for file in out.iterdir())
    printed = capsys.readouterr().out
    assert "id=7" not in printed and printed == (out / "audit.md").read_text()
    assert audit.main(args) == 2


def test_no_retry_file_without_the_original_request(tmp_path):
    out = tmp_path / "out"
    assert audit.main([str(DATA / "looks-perfect.json"), "--out-dir", str(out)]) == 1
    assert {file.name for file in out.iterdir()} == {"pages.csv", "audit.md"}


def test_long_tables_are_cut_and_say_so():
    pages = [page(f"/{n}", f"short {n}") for n in range(40)]
    report = audit.audit(job(*pages)) | {"input": "a", "input_sha256": "b", "checked_at": "c"}
    assert "Not shown: 30 suspect" in audit.markdown(report)


def test_cached_pages_are_counted():
    item = page("/a")
    item["metadata"] |= {"cacheState": "hit", "cachedAt": "2025-01-01T00:00:00Z"}
    assert audit.audit(job(item))["from_cache"] == {"pages": 1, "oldest": "2025-01-01T00:00:00Z"}


def test_an_error_reply_is_not_an_empty_error_list(tmp_path):
    (tmp_path / "job.json").write_text(json.dumps(job(page("/"), page("/a", TEXT + "a"))))
    (tmp_path / "errors.json").write_text('{"success": false, "error": "Job not found"}')
    assert audit.main([str(tmp_path / "job.json"), "--errors", str(tmp_path / "errors.json")]) == 2


@pytest.mark.parametrize(
    "text, urls",
    [
        ("\ufeffhttps://a.example/x\r\n\r\n# note\r\nhttps://A.example/Y\r\n", ["https://a.example/x", "https://a.example/Y"]),
        ("<urlset><url><loc><![CDATA[https://a.example/?a=1&b=2]]></loc></url></urlset>", ["https://a.example/?a=1&b=2"]),
        ("<sitemapindex><sitemap><loc>https://a.example/s.xml</loc></sitemap></sitemapindex>", None),
        ("https://a.example/x\na.example/y\n", None),
        ("/contact\n", None),
    ],
)  # fmt: skip
def test_the_expected_list_is_read_in_full_or_refused(tmp_path, text, urls):
    file = tmp_path / "list"
    file.write_text(text, encoding="utf-8")
    if urls:
        assert audit.expected_urls(file) == urls
    else:
        with pytest.raises(ValueError):
            audit.expected_urls(file)


def test_paths_that_differ_in_case_are_different_pages():
    report = audit.audit(
        job(page("/about"), page("/x", TEXT + "x")), None, ["https://example.com/About"], {"errors": []}
    )
    assert report["states"] == {"usable": 2, "missing": 1}


def test_repeated_json_is_checked_but_never_dropped():
    def item(n, value):
        return {"json": value, "metadata": {"sourceURL": f"https://example.com/{n}", "statusCode": 200}}

    wall = audit.audit(job(*[item(n, {"title": "Sign in"}) for n in range(12)]), None, None, {"errors": []})
    assert wall["states"] == {"repeated": 12} and wall["actions"] == {"check": 12}
    shop = [item(n, {"in_stock": n % 3 == 0, "sku": n if n > 3 else None}) for n in range(12)]
    assert audit.audit(job(*shop), None, None, {"errors": []})["states"] == {"usable": 12}


@pytest.mark.parametrize(
    "request_, options",
    [
        ({"url": "u", "limit": 5, "scrape_options": {"formats": ["json"], "only_main_content": False}}, {"formats": ["json"], "onlyMainContent": False}),
        ({"limit": 500, "includePaths": ["a"], "scrapeOptions": {"formats": ["html"]}}, {"formats": ["html"]}),
        ({"url": "u", "limit": 5, "sitemap": "only"}, {}),
        ({"url": "u", "formats": ["html"]}, {"formats": ["html"]}),
        ({"urls": ["u"], "ignore_invalid_urls": True, "formats": ["html"]}, {"ignoreInvalidURLs": True, "formats": ["html"]}),
    ],
)  # fmt: skip
def test_a_retry_keeps_the_page_settings_and_nothing_else(request_, options):
    report = {"rows": [{"url": "https://example.com/a", "action": "retry"}]}
    assert audit.retry_request(report, request_) == {"urls": ["https://example.com/a"], **options}


def test_no_message_repeats_a_token_from_a_url():
    address = "https://user:pw@a.example/reset?token=SECRET123"
    errors = {"errors": [{"url": "https://a.example/x", "code": f"bad {address}"}]}
    report = audit.audit(job(page("/"), warning=f"Could not scrape {address}."), None, None, errors)
    said = json.dumps(report)
    assert "SECRET123" not in said and "user:pw" not in said and "a.example/reset" in said
