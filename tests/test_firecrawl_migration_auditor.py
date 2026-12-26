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
        ("ingest.py", 7, "v1-method", "review"),
        ("ingest.py", 7, "parse-pdf", "breaks"),
        ("ingest.py", 8, "v1-method", "review"),
        ("ingest.py", 8, "max-depth", "breaks"),
        ("ingest.py", 8, "ignore-sitemap", "breaks"),
        ("ingest.py", 9, "extract-method", "dead"),
        ("search.mjs", 2, "v1-search-url", "dead"),
        ("search.mjs", 6, "v1-credit-usage", "dead"),
        ("package.json.example", 4, "sdk-version", "dead"),
        ("requirements.txt", 2, "sdk-version", "dead"),
        ("mcp.json", 3, "mcp-extract-version", "review"),
    }
    assert report["counts"] == {"dead": 5, "breaks": 3, "review": 3}
    assert len(report["silent_changes"]) == 8


def test_current_code_and_other_libraries_are_not_flagged():
    assert audit.main([str(PROJECT / "current.mjs")]) == 0
    assert audit.main([str(PROJECT / "unrelated.py")]) == 2


@pytest.mark.parametrize(
    "pin, rule",
    [
        ("firecrawl-py>=2.0.0", "sdk-range-version"),
        ("firecrawl-py>=1.0.0,<2.0.0", "sdk-version"),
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
    known = {rule["id"] for rule in TABLE["rules"]} | {"sdk-version", "sdk-range-version", "mcp-extract-version"}
    assert all(set(change["when"]) <= known for change in TABLE["silent_changes"])
    old = audit.run([PROJECT], TABLE, DAY + dt.timedelta(days=91))
    assert old["rules"]["stale"] and "STALE" in audit.markdown(old)


@pytest.mark.parametrize(
    "name, code, expected",
    [
        ("a.py", "client.extract(urls)  # firecrawl", [("extract-method", "dead")]),
        ("a.py", "x = firecrawl\nx.v1.scrape_url(u)", [("v1-namespace", "dead")]),
        ("a.ts", "firecrawl; app.deepResearch(q)", [("research-method", "dead")]),
        ("a.py", "firecrawl; app.generate_llms_text(u)", [("research-method", "dead")]),
        ("a.py", "class Firecrawl:\n  def go(self): self.crawl_url(u)", []),
        ("a.py", "firecrawl; from x import FirecrawlApp", []),
        ("a.py", "firecrawl\nif depth > max_depth: pass", []),
        ("a.py", "firecrawl; FireCrawlLoader(url=u)", [("framework-loader", "review")]),
        ("a.php", '// api.firecrawl.dev/v1/map\n$u = "https://api.firecrawl.dev/v1/map";', [("v1-map-url", "dead")]),
        ("a.rb", '# api.firecrawl.dev/v1/map\nu = "https://api.firecrawl.dev/v1/map"', [("v1-map-url", "dead")]),
        ("mcp.json.example", '{"x": "https://api.firecrawl.dev/v1/map"}', [("v1-map-url", "dead")]),
    ],
)
def test_shapes_found_in_public_code(tmp_path, name, code, expected):
    assert rules_in(tmp_path, name, code) == expected


@pytest.mark.parametrize(
    "host, status", [("https://api.firecrawl.dev", "dead"), ("http://firecrawl.internal", "review")]
)
def test_a_base_url_kept_apart_from_its_path(tmp_path, host, status):
    code = f'BASE = "{host}"\nrequests.post(f"{{BASE}}/v1/search")\n'
    assert rules_in(tmp_path, "a.py", code) == [("self-host-v1", status)]


def test_before_and_after_show_what_was_fixed(tmp_path, capsys):
    code = tmp_path / "a.py"
    code.write_text("client.extract(u)  # firecrawl\nclient.start_extract(u)\n")
    before, after = tmp_path / "before.json", tmp_path / "after.md"
    assert audit.main([str(code), "--json", "--out", str(before)]) == 1
    code.write_text("# firecrawl\n\nclient.start_extract(u)\n")
    assert audit.main([str(code), "--before", str(before), "--out", str(after)]) == 1
    assert "1 findings are gone and 0 are new." in after.read_text()
    assert audit.main([str(code), "--out", str(after)]) == 2


def test_a_regular_expression_does_not_hide_the_rest_of_the_line(tmp_path):
    code = r'u.replace(/^https?:\/\//, ""); fetch("https://api.firecrawl.dev/v1/scrape")'
    assert rules_in(tmp_path, "a.js", code) == [("v0-v1-url", "dead")]


@pytest.mark.parametrize(
    "code, status",
    [
        ('BASE = "https://api.firecrawl.dev/v2"\nrequests.post(BASE + "/extract")', "dead"),
        ('BASE = "https://api.firecrawl.dev/v2"\nrequests.post(f"{BASE}/extract")', "dead"),
        ('# firecrawl\nBASE = host()\nrequests.post(f"{BASE}/v2/extract")  # firecrawl\nx = "firecrawl"', "review"),
        ('HOST = "https://api.firecrawl.dev"\n@app.post("/extract")', "review"),
    ],
)
def test_the_extract_route_is_found_when_the_address_is_put_together(tmp_path, code, status):
    assert rules_in(tmp_path, "a.py", code) == [("extract-path", status)]


@pytest.mark.parametrize(
    "name, text",
    [
        ("setup.py", 'setup(install_requires=["firecrawl-py==1.2.0"])'),
        ("setup.cfg", "install_requires =\n    firecrawl-py==1.2.0\n"),
        ("Pipfile", '[packages]\nfirecrawl-py = "==1.2.0"\n'),
        ("Dockerfile", "RUN pip install firecrawl-py==1.2.0\n"),
        ("Dockerfile.worker", "RUN pip install firecrawl==2.9.0\n"),
    ],
)
def test_old_pins_are_found_in_every_common_manifest(tmp_path, name, text):
    assert rules_in(tmp_path, name, text) == [("sdk-version", "dead")]


@pytest.mark.parametrize(
    "pin, status",
    [("firecrawl-py>=2,<5", "review"), ("firecrawl-py>=2,<3", "dead"), ("firecrawl-py>=1,<=3.0.0", "review")],
)
def test_a_range_is_dead_only_when_it_stops_before_v2(tmp_path, pin, status):
    assert [found for _, found in rules_in(tmp_path, "requirements.txt", pin)] == [status]


def test_notebooks_are_read_cell_by_cell(tmp_path):
    def cell(kind, *lines):
        return {
            "cell_type": kind,
            "source": [line + "\n" for line in lines],
            "outputs": ["firecrawl formats=['extract']"],
        }

    book = {"cells": [
        cell("markdown", "firecrawl: call app.scrape_url(x)"),
        cell("code", "!pip install firecrawl-py==1.2.0", "# app.scrape_url(x)"),
        cell("code", 'params = {"maxDepth": 2}', 'app.scrape(u, formats=["extract"])'),
    ]}  # fmt: skip
    file = tmp_path / "a.ipynb"
    file.write_text(json.dumps(book))
    found = {(f["cell"], f["line"], f["rule"]) for f in audit.run([file], TABLE, DAY)["findings"]}
    assert found == {(2, 1, "sdk-version"), (3, 1, "max-depth"), (3, 2, "format-extract")}
    file.write_text("not json, firecrawl")
    assert audit.run([file], TABLE, DAY)["verdict"] == "incomplete"


def test_before_and_after_counts_only_what_was_read_again(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.js").write_text('fetch("https://api.firecrawl.dev/v1/scrape")')
    (tmp_path / "package.json").write_text('{"dependencies": {"firecrawl": "1.0.0"}}')
    assert audit.main([".", "--json", "--out", "before.json"]) == 1
    (tmp_path / "package.json").write_text('{"dependencies": {"firecrawl": "4.49.0"}}')
    capsys.readouterr()
    assert audit.main(["package.json", "--before", "before.json", "--json"]) == 0
    change = json.loads(capsys.readouterr().out)["change"]
    assert (change["fixed"], change["new"], change["not_read_again"]) == (1, 0, 1)
    (tmp_path / "a.js").write_text("export {}")  # no longer mentions the product at all
    assert audit.main([".", "--before", "before.json", "--json"]) == 0
    change = json.loads(capsys.readouterr().out)["change"]
    assert (change["fixed"], change["new"], change["not_read_again"]) == (2, 0, 0)
