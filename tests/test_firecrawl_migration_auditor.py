"""Offline tests for the Firecrawl migration auditor on planted v1 code."""

import datetime as dt
import json
import re

import pytest

from tests.firecrawl_loader import fixtures, load_script

audit = load_script("firecrawl-migration-auditor", "audit_migration")
TABLE = json.loads(audit.RULES.read_text())
DAY = dt.date(2026, 12, 26)
PROJECT = fixtures("firecrawl-migration-auditor") / "project"


def rules_in(tmp_path, name, text):
    file = tmp_path / name
    file.write_text(text)
    return [(f["rule"], f["status"]) for f in audit.run([file], TABLE, DAY)["findings"]]


def test_planted_project_gives_exactly_the_planted_findings():
    report = audit.run([PROJECT], TABLE, DAY)
    got = {(f["file"].rsplit("/", 1)[-1], f["line"], f["rule"], f["status"]) for f in report["findings"]}
    assert got == {
        ("ingest.py", 3, "old-class", "review"),
        ("ingest.py", 6, "old-class", "review"),
        ("ingest.py", 7, "v1-method", "breaks"),
        ("ingest.py", 7, "parse-pdf", "breaks"),
        ("ingest.py", 8, "v1-method", "breaks"),
        ("ingest.py", 8, "max-depth", "breaks"),
        ("ingest.py", 8, "ignore-sitemap", "breaks"),
        ("ingest.py", 9, "extract-method", "dead"),
        ("search.mjs", 2, "v1-search-url", "dead"),
        ("search.mjs", 6, "v1-credit-usage", "dead"),
        ("package.json", 4, "sdk-version", "dead"),
        ("requirements.txt", 2, "sdk-version", "dead"),
        ("mcp.json", 3, "mcp-extract-version", "review"),
    }
    assert report["counts"] == {"dead": 5, "breaks": 5, "review": 3}
    assert len(report["silent_changes"]) == 4


def test_current_code_and_other_libraries_are_not_flagged():
    assert audit.main([str(PROJECT / "current.mjs")]) == 0
    assert audit.main([str(PROJECT / "unrelated.py")]) == 2


@pytest.mark.parametrize(
    "pin, rule",
    [
        ("firecrawl-py>=2.0.0", "sdk-version"),
        ("firecrawl-py~=1.17", "sdk-version"),
        ("firecrawl-py==4.54.0", None),
        ("firecrawl-py<5.0.0", None),
        ("firecrawl-py[async]==1.0.0", "sdk-version"),
    ],
)
def test_python_pins(tmp_path, pin, rule):
    assert [r for r, _ in rules_in(tmp_path, "requirements.txt", pin + "\n")] == ([rule] if rule else [])


@pytest.mark.parametrize("route", ["v1/extract", "v2/extract"])
def test_both_extract_routes_are_dead(tmp_path, route):
    text = f'requests.post("https://api.firecrawl.dev/{route}")\n'
    assert rules_in(tmp_path, "a.py", text) == [("extract-url", "dead")]


def test_comments_are_ignored_but_urls_in_strings_are_not(tmp_path):
    text = '# https://api.firecrawl.dev/v1/map\nurl = "https://api.firecrawl.dev/v1/map"  # firecrawl .scrape_url(\n'
    report = audit.run([tmp_path / "a.py"], TABLE, DAY) if (tmp_path / "a.py").write_text(text) else None
    assert [(f["line"], f["rule"]) for f in report["findings"]] == [(2, "v1-map-url")]


def test_typescript_is_read(tmp_path):
    text = 'const firecrawl: Client = make();\nconst u: string = "https://api.firecrawl.dev/v1/map";\n'
    assert rules_in(tmp_path, "a.ts", text) == [("v1-map-url", "dead")]


def test_unreadable_file_is_never_reported_clean(tmp_path):
    (tmp_path / "a.py").write_bytes(b"firecrawl \xff\xfe")
    assert audit.main([str(tmp_path)]) == 2


def test_rule_table_is_valid_and_its_age_is_reported():
    for rule in TABLE["rules"]:
        re.compile(rule["pattern"])
        assert rule["status"] in audit.ORDER and rule["source"].startswith("https://docs.firecrawl.dev/")
    known = {rule["id"] for rule in TABLE["rules"]} | {"sdk-version", "mcp-extract-version"}
    assert all(set(change["when"]) <= known for change in TABLE["silent_changes"])
    old = audit.run([PROJECT], TABLE, DAY + dt.timedelta(days=91))
    assert old["rules"]["stale"] and "STALE" in audit.markdown(old)
