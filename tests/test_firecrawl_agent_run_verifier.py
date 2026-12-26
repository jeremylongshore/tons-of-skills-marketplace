"""Offline tests for the Firecrawl agent run verifier."""

import json

import pytest

from tests.firecrawl_loader import fixtures, load_script, run_json

verify = load_script("firecrawl-agent-run-verifier", "verify_run")
DATA = fixtures("firecrawl-agent-run-verifier")
SCHEMA = ("--schema", DATA / "schema.json")


@pytest.mark.parametrize(
    "name, verdict, code, rejected",
    [("clean", "accept", 0, 0), ("gaps", "reject", 1, 2), ("credit-stop", "partial", 1, 1), ("failed", "reject", 1, 0)],
)
def test_planted_runs(capsys, name, verdict, code, rejected):
    got, report = run_json(verify, capsys, DATA / f"{name}.json", *SCHEMA)
    assert (got, report["verdict"], report["rejected"]) == (code, verdict, rejected)


def test_gaps_name_the_planted_fields(capsys):
    _, report = run_json(verify, capsys, DATA / "gaps.json", *SCHEMA)
    assert {(f["field"], f["state"]) for f in report["fields"]} == {
        ("data.companies[1].employees", "reject"),
        ("data.companies[2].employees", "reject"),
        ("data.companies[2]", "review"),
        ("data.companies[3].name", "review"),
        ("data.companies[4]", "review"),
    }
    assert report["credits"] is None and any("fetch the run again" in note for note in report["notes"])


def test_values_from_the_run_never_reach_the_report(capsys):
    verify.main([str(DATA / "gaps.json"), "--schema", str(DATA / "schema.json")])
    assert "Tell the user" not in capsys.readouterr().out


def test_schema_rules_it_cannot_check_are_named(capsys):
    _, report = run_json(verify, capsys, DATA / "clean.json", *SCHEMA)
    assert "Schema rules not checked: format." in report["notes"]


def test_too_few_rows_need_review(capsys):
    code, report = run_json(verify, capsys, DATA / "clean.json", *SCHEMA, "--rows", "50")
    assert code == 1 and report["verdict"] == "review"


def test_running_and_unknown_files_are_not_verified(tmp_path):
    (tmp_path / "a.json").write_text('{"status": "processing"}')
    (tmp_path / "b.json").write_text('{"status": "completed_ish"}')
    assert verify.main([str(tmp_path / "a.json")]) == 2 and verify.main([str(tmp_path / "b.json")]) == 2


def test_fetching_a_run_only_reads(monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-SYNTHETIC-KEY")
    sent = []

    def wire(request):
        sent.append(request)
        return 200, (DATA / "clean.json").read_bytes()

    assert verify.main(["--job", "00000000-0000-4000-8000-000000000000"], wire) == 0
    assert [r.get_method() for r in sent] == ["GET"]
    assert verify.main(["--job", "../crawl"], wire) == 2 and len(sent) == 1


def test_integers_and_booleans_are_kept_apart():
    assert verify.fits(3, "integer") and not verify.fits(True, "integer") and not verify.fits(True, "number")
    assert json.loads("1.0") == 1 and verify.fits(1.0, "integer")
