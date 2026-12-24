"""granola-crm-sync-auditor capture: probe states, offline replay, closed windows, private receipts.

All data is SYNTHETIC (the pack's fixtures). No test touches the network or uses a real key.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-crm-sync-auditor"
FIX = PACK / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_crm_sync as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402

TODAY = dt.date(2026, 12, 17)
PLANTED = "SYNTHETIC-KEY-granola-crm-canary-0005"
TRANSCRIPT_TEXT = "Calling back about the warehouse process document"
PROFILE = str(FIX / "crm/profile.json")


def run(argv, client=None, today=TODAY):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = CAPTURE.main(argv, client=client, today=today)
    return code, buffer.getvalue()


def keyed_client(directory=FIX / "notes"):
    """A client holding a planted key, answering from fixtures, so leaks of the key can be checked."""
    return API.Client(
        API.Config(api_key=PLANTED), transport=API.fixture_transport(directory), sleep=lambda _s: None, offline=True
    )


class ProbeTests(unittest.TestCase):
    def probe_with(self, error_file):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(FIX / "errors" / error_file, Path(tmp) / "notes.json")
            code, out = run(["--probe-only", "--fixtures", tmp])
        return code, json.loads(out)

    def test_probe_ok_on_the_fixtures(self):
        code, out = run(["--probe-only", "--fixtures", str(FIX / "notes")])
        out = json.loads(out)
        self.assertEqual((code, out["status"], out["answered"]), (0, "probe-ok", ["notes", "folders"]))
        self.assertIn("business-or-enterprise", out["plan"])

    def test_probe_names_each_error_state(self):
        cases = {
            "notes__err-401.json": "unauthorized",
            "notes__err-403.json": "forbidden",
            "notes__err-plan.json": "plan-required",
            "notes__err-429-retry.json": "rate-limited",
        }
        for name, state in cases.items():
            with self.subTest(fixture=name):
                code, out = self.probe_with(name)
                self.assertEqual(code, 2)
                notes = [m for m in out["missing"] if m["scope"] == "notes"]
                self.assertEqual(notes[0]["state"], state)
        code, out = self.probe_with("notes__err-plan.json")
        self.assertIn("MCP", out["missing"][0]["missing"])
        self.assertIn("basic", out["plan"])

    def test_missing_key_sends_no_request(self):
        transport = mock.Mock(side_effect=AssertionError("no request may be sent"))
        client = API.Client(API.Config(), transport=transport, sleep=lambda _s: None)
        code, out = run(["--probe-only"], client=client)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["missing"][0]["state"], "missing-api-key")
        transport.assert_not_called()

    def test_failed_probe_stops_capture_without_a_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(FIX / "errors/notes__err-plan.json", Path(tmp) / "notes.json")
            out = Path(tmp) / "r.json"
            code, text = run(["--fixtures", tmp, "--profile", PROFILE, "--out", str(out)])
            self.assertEqual((code, json.loads(text)["error"]), (2, "probe-failed"))
            self.assertFalse(out.exists())


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def capture(self, *extra, client=None):
        argv = ["--profile", PROFILE, "--out", str(self.out), *extra]
        if client is None:
            argv = ["--fixtures", str(FIX / "notes"), *argv]
        return run(argv, client=client)

    def test_offline_capture_reaches_the_seven_folder_notes(self):
        code, out = self.capture("--transcript-query", "warehouse")
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual((summary["notes_in_scope"], summary["listed"], summary["found_outside_list"]), (7, 6, 1))
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["source"], "api")
        self.assertEqual(
            receipt["window"], {**receipt["window"], "from": "2026-11-25", "to": "2026-12-16", "closed": True}
        )
        unlisted = [n for n in receipt["notes"] if not n["listed"]]
        self.assertEqual([n["id"] for n in unlisted], ["not_SYN12nosummary"])
        self.assertEqual(unlisted[0]["found_by"], ["transcript-search:warehouse"])
        self.assertFalse(unlisted[0]["summary_present"])
        self.assertEqual(receipt["excluded"]["not_in_synced_folder"], 5)
        self.assertEqual(receipt["folder_automation_enabled_on"], "2026-11-30")
        self.assertIn("unsummarised-notes-not-listed", [g["code"] for g in receipt["gaps"]])

    def test_receipt_is_private_and_logs_only_reads(self):
        self.capture("--transcript-query", "warehouse")
        self.assertEqual(os.stat(self.out).st_mode & 0o777, 0o600)
        receipt = json.loads(self.out.read_text())
        methods = {(r["method"], r["path"]) for r in receipt["requests"] if r["method"] != "GET"}
        self.assertEqual(methods, {("POST", "/notes/transcripts/search")})
        self.assertEqual(len(receipt["requests"]), receipt["stats"]["requests"])

    def test_refuses_to_overwrite_without_force(self):
        self.capture()
        before = self.out.read_text()
        code, out = self.capture("--transcript-query", "warehouse")
        self.assertEqual((code, json.loads(out)["error"]), (2, "output-exists"))
        self.assertEqual(self.out.read_text(), before)
        code, _ = self.capture("--transcript-query", "warehouse", "--force")
        self.assertEqual(code, 0)
        self.assertNotEqual(self.out.read_text(), before)

    def test_no_key_or_transcript_text_on_stdout_or_in_the_receipt(self):
        code, out = self.capture("--transcript-query", "warehouse", client=keyed_client())
        self.assertEqual(code, 0)
        receipt = self.out.read_text()
        for text in (out, receipt):
            self.assertNotIn(PLANTED, text)
            self.assertNotIn(TRANSCRIPT_TEXT, text)
            self.assertNotIn("Decisions:", text)

    def test_window_must_be_explicit_and_closed(self):
        cases = {
            ("--to", "2026-12-17"): "window-not-closed",
            ("--from", "2026-12-10", "--to", "2026-12-01"): "invalid-window",
        }
        for extra, error in cases.items():
            with self.subTest(error=error):
                code, out = self.capture(*extra)
                self.assertEqual((code, json.loads(out)["error"]), (2, error))
        code, out = run(["--fixtures", str(FIX / "notes"), "--folder", "fol_SYNcustomers", "--out", str(self.out)])
        self.assertEqual((code, json.loads(out)["error"]), (2, "window-required"))
        self.assertFalse(self.out.exists())

    def test_unknown_folder_is_refused(self):
        code, out = self.capture("--folder", "fol_SYNnowhere")
        self.assertEqual((code, json.loads(out)["error"]), (2, "folder-not-found"))

    def test_without_a_search_the_unsummarised_note_is_a_named_gap(self):
        code, out = self.capture()
        self.assertEqual(json.loads(out)["notes_in_scope"], 6)
        gaps = [g["code"] for g in json.loads(self.out.read_text())["gaps"]]
        self.assertIn("unsummarised-notes-not-searched", gaps)

    def test_a_note_id_reaches_the_unsummarised_note(self):
        self.capture("--note-id", "not_SYN12nosummary")
        notes = {n["id"]: n for n in json.loads(self.out.read_text())["notes"]}
        self.assertEqual(notes["not_SYN12nosummary"]["found_by"], ["note-id"])

    def test_mcp_path_writes_the_same_receipt_with_coverage_gaps(self):
        mcp = Path(self.tmp.name) / "mcp.json"
        mcp.write_text(
            json.dumps(
                {
                    "tools_list": ["list_meetings", "get_meetings"],
                    "plan": "basic",
                    "notes": [
                        {
                            "id": "not_SYN03tessellate",
                            "title": "Tessellate Dairy: security questionnaire intake",
                            "created_at": "2026-12-01T15:30:00Z",
                        },
                        {
                            "id": "not_SYN02weekly",
                            "title": "Larkspur weekly planning",
                            "created_at": "2026-11-30T16:00:00Z",
                            "folder_ids": ["fol_SYNinternal"],
                        },
                    ],
                }
            )
        )
        code, _ = run(["--mcp-notes", str(mcp), "--profile", PROFILE, "--from", "2026-11-01", "--out", str(self.out)])
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertEqual((receipt["source"], len(receipt["notes"])), ("mcp", 1))
        gaps = [g["code"] for g in receipt["gaps"]]
        for code_name in ("mcp-no-transcripts", "basic-30-day-cap", "mcp-tool-names-from-tools-list"):
            self.assertIn(code_name, gaps)
        mcp.write_text(json.dumps({"notes": []}))
        code, out = run(["--mcp-notes", str(mcp), "--profile", PROFILE, "--out", str(self.out), "--force"])
        self.assertEqual((code, json.loads(out)["error"]), (2, "mcp-tools-list-missing"))


if __name__ == "__main__":
    unittest.main()
