"""Offline tests for exa-contract-auditor against synthetic files with planted answers."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/exa-pack/skills/exa-contract-auditor"
SPEC = importlib.util.spec_from_file_location("exa_audit_contract", SKILL / "scripts/audit_contract.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)
TABLE = json.loads((SKILL / "references/contract-rules.json").read_text())
TODAY = dt.date(2026, 12, 26)


def scan(tmp_path, name, text):
    file = tmp_path / name
    file.write_text(text, encoding="utf-8")
    return audit.run([file], TABLE, TODAY)


def names(report):
    return {(f["status"], f["name"]) for f in report["findings"]}


def test_fixtures_match_ground_truth_exactly():
    truth = json.loads((SKILL / "fixtures/ground-truth.json").read_text())
    files = [SKILL / "fixtures" / name for name in ("search_service.py", "client.js", "saved-call.json")]
    report = audit.run(files, TABLE, TODAY)
    found = sorted([Path(f["file"]).name, f["line"], f["status"], f["name"]] for f in report["findings"])
    assert found == sorted(truth["findings"])
    assert report["exa_calls"] == truth["exa_calls"]
    assert len(report["unresolved"]) == truth["unresolved"]


def test_x_api_key_and_current_fields_are_not_flagged(tmp_path):
    report = scan(
        tmp_path,
        "a.py",
        'import requests\nrequests.post("https://api.exa.ai/contents", '
        'headers={"x-api-key": k}, json={"urls": u, "subpages": 2, "maxAgeHours": 0})\n',
    )
    assert report["findings"] == [] and report["verdict"] == "clean"


@pytest.mark.parametrize(
    "name,text",
    [
        ("a.py", 'import re\nre.search("exa", s)\nindex.search(q, include_text=["x"])\n'),
        ("a.ts", 'const exact = db.search(q, { includeText: ["x"] });\n// exa\n'),
    ],
)
def test_other_libraries_are_not_read_as_exa(tmp_path, name, text):
    if name == "a.ts":
        text = text.replace("exact", "rows")
    report = scan(tmp_path, name, text)
    assert report["exa_calls"] == 0 and report["verdict"] == "nothing-to-audit"


def test_runtime_built_request_is_partial_not_clean(tmp_path):
    report = scan(tmp_path, "a.py", "from exa_py import Exa\nexa = Exa()\nexa.search(q, **options)\n")
    assert report["verdict"] == "partial"


def test_reassigned_payload_is_not_trusted(tmp_path):
    report = scan(
        tmp_path,
        "a.py",
        'import requests\np = {"query": q}\np = other()\nrequests.post("https://api.exa.ai/search", json=p)\n',
    )
    assert report["verdict"] == "partial"


def test_js_variable_and_spread_are_reported_unresolved(tmp_path):
    report = scan(
        tmp_path, "a.js", 'const exa = new Exa();\nexa.search(q, options);\nexa.search(q, { ...base, type: "fast" });\n'
    )
    assert len(report["unresolved"]) == 2
    assert names(report) == {("legacy", 'type = "fast"')}


def test_typescript_annotations_do_not_hide_findings(tmp_path):
    report = scan(
        tmp_path,
        "a.ts",
        "const client = new Exa(process.env.KEY!);\n"
        "export async function run(urls: string[]): Promise<unknown> {\n"
        '  return client.getContents(urls, { livecrawl: "always" });\n}\n',
    )
    assert names(report) == {("deprecated", "livecrawl")}


def test_unparsable_file_is_incomplete(tmp_path):
    assert scan(tmp_path, "a.py", "import exa_py\ndef broken(:\n")["verdict"] == "incomplete"


def test_old_rules_are_reported_stale(tmp_path):
    file = tmp_path / "a.py"
    file.write_text("from exa_py import Exa\nexa = Exa()\nexa.search(q)\n")
    report = audit.run([file], TABLE, dt.date(2027, 6, 1))
    assert report["rules"]["stale"] and "STALE" in audit.markdown(report)


def test_exit_codes(tmp_path, capsys):
    clean = tmp_path / "clean.py"
    clean.write_text("from exa_py import Exa\nexa = Exa()\nexa.search(q)\n")
    assert audit.main([str(clean)]) == 0
    assert audit.main([str(SKILL / "fixtures/client.js")]) == 1
    assert audit.main([str(tmp_path / "missing")]) == 2
    capsys.readouterr()


def test_table_cells_cannot_break_the_report(tmp_path):
    folder = tmp_path / "a|b"
    folder.mkdir()
    report = scan(folder, "x.py", 'from exa_py import Exa\nexa = Exa()\nexa.search(q, type="fast")\n')
    assert "a\\|b" in audit.markdown(report)
