"""granola-commitment-ledger capture: probe states, offline capture, private receipts, closed windows.

Everything runs against the pack's SYNTHETIC captures through the shared client's offline transport;
no key exists and nothing leaves the machine.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-commitment-ledger"
NOTES = PACK / "fixtures/notes"
ERRORS = PACK / "fixtures/errors"
sys.path.insert(0, str(SKILL / "scripts"))

import build_ledger as BUILD  # noqa: E402
import capture_ledger as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402

PLANTED_KEY = "SYNTHETIC-KEY-placeholder-ledger-0001"
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
WINDOW = ["--since", "2026-11-23", "--until", "2026-12-17"]


def run(argv, client=None, now=NOW):
    out = io.StringIO()
    with redirect_stdout(out):
        code = CAPTURE.main(argv, client=client, now=now)
    return code, out.getvalue()


def keyed_client(directory=NOTES, key=PLANTED_KEY):
    """A client that holds a key but answers from fixtures, so key handling is exercised offline."""
    return API.Client(
        API.Config(api_key=key), transport=API.fixture_transport(directory), sleep=lambda _s: None, offline=True
    )


def transcript_texts():
    texts = []
    for path in NOTES.glob("notes__*__transcript.json"):
        texts += [s["text"] for s in json.loads(path.read_text())["segments"]]
    return texts


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def error_dir(self, capture_name):
        """A fixture folder whose /notes answers with one of the pack's error captures."""
        target = self.dir / capture_name
        target.mkdir()
        shutil.copy(ERRORS / capture_name, target / "notes.json")
        return target

    def test_probe_ok_on_fixtures(self):
        code, out = run(["--probe-only", "--fixtures", str(NOTES)])
        result = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "probe-ok")
        self.assertEqual(result["answered"], ["notes", "folders", "spaces"])

    def test_probe_names_each_error_state(self):
        expected = {
            "notes__err-401.json": "unauthorized",
            "notes__err-403.json": "forbidden",
            "notes__err-plan.json": "plan-required",
            "notes__err-404.json": "not-found",
            "notes__err-429-retry.json": "rate-limited",
            "notes__err-429-bare.json": "rate-limited",
        }
        for name, state in expected.items():
            with self.subTest(capture=name):
                code, out = run(["--probe-only", "--fixtures", str(self.error_dir(name))])
                result = json.loads(out)
                self.assertEqual(code, 2)
                self.assertEqual(result["status"], "probe-failed")
                self.assertEqual(result["notes_state"], state)
                notes_missing = [m for m in result["missing"] if m["scope"] == "notes"]
                self.assertTrue(notes_missing and notes_missing[0]["missing"])

    def test_plan_required_points_to_the_mcp_path(self):
        code, out = run(["--probe-only", "--fixtures", str(self.error_dir("notes__err-plan.json"))])
        self.assertEqual(code, 2)
        self.assertIn("MCP", json.dumps(json.loads(out)["missing"]))

    def test_missing_key_sends_nothing(self):
        calls = []

        def transport(request, timeout):
            calls.append(request.full_url)
            raise AssertionError("no request may be sent without a key")

        client = API.Client(API.Config(), transport=transport, sleep=lambda _s: None)
        code, out = run(["--probe-only"], client=client)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["notes_state"], "missing-api-key")
        self.assertEqual(calls, [])

    def test_capture_stops_when_the_probe_fails(self):
        out_path = self.dir / "receipt.json"
        argv = ["--fixtures", str(self.error_dir("notes__err-401.json")), *WINDOW, "--out", str(out_path)]
        code, out = run(argv)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "probe_failed")
        self.assertFalse(out_path.exists())

    def test_offline_capture_writes_a_private_complete_receipt(self):
        out_path = self.dir / "receipt.json"
        code, out = run(["--fixtures", str(NOTES), *WINDOW, "--coverage-query", "warehouse", "--out", str(out_path)])
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual((summary["notes_read"], summary["transcripts_read"], summary["unlisted_notes"]), (11, 11, 1))
        self.assertEqual(stat.S_IMODE(os.stat(out_path).st_mode), 0o600)
        receipt = json.loads(out_path.read_text())
        self.assertEqual(receipt["source"], "api")
        self.assertTrue(receipt["synthetic"])
        self.assertEqual(receipt["window"], {"since": "2026-11-23T00:00:00Z", "until": "2026-12-17T00:00:00Z"})
        self.assertIn("Business or Enterprise", receipt["plan"])
        self.assertTrue(receipt["completeness"]["complete"])
        self.assertEqual(receipt["filters"]["coverage_queries"], ["warehouse"])
        methods = {(r["method"], r["path"]) for r in receipt["requests"]}
        self.assertTrue(all(m == "GET" or p in API.POST_SEARCH_PATHS for m, p in methods))
        self.assertIn(("POST", "/notes/transcripts/search"), methods)
        self.assertEqual(receipt["stats"]["attachment_urls_seen"], 1)
        self.assertNotIn("X-Amz-Signature", out_path.read_text())

    def test_no_overwrite_without_force(self):
        out_path = self.dir / "receipt.json"
        argv = ["--fixtures", str(NOTES), *WINDOW, "--out", str(out_path)]
        self.assertEqual(run(argv)[0], 0)
        code, out = run(argv)
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        self.assertEqual(run(argv + ["--force"])[0], 0)
        self.assertEqual(stat.S_IMODE(os.stat(out_path).st_mode), 0o600)

    def test_no_key_or_transcript_text_on_stdout(self):
        out_path = self.dir / "receipt.json"
        code, out = run([*WINDOW, "--out", str(out_path)], client=keyed_client())
        self.assertEqual(code, 0)
        self.assertNotIn(PLANTED_KEY, out)
        self.assertNotIn(PLANTED_KEY, out_path.read_text())
        for text in transcript_texts():
            self.assertNotIn(text, out)
        code, out = run(["--probe-only"], client=keyed_client())
        self.assertEqual(code, 0)
        self.assertNotIn(PLANTED_KEY, out)

    def test_window_must_be_closed_and_bounded(self):
        out_path = str(self.dir / "r.json")
        cases = {
            "open_window": ["--since", "2026-12-01", "--until", "2026-12-18"],
            "invalid_window": ["--since", "2026-12-10", "--until", "2026-12-01"],
            "window_too_long": ["--since", "2026-06-01", "--until", "2026-12-01"],
            "missing_window": ["--since", "2026-12-01"],
        }
        for code_name, window in cases.items():
            with self.subTest(case=code_name):
                code, out = run(["--fixtures", str(NOTES), *window, "--out", out_path])
                self.assertEqual((code, json.loads(out)["error"]), (2, code_name))
        self.assertFalse(Path(out_path).exists())

    def test_replay_clock_needs_fixtures(self):
        code, out = run(
            ["--now", "2026-12-17T12:00:00Z", *WINDOW, "--out", str(self.dir / "r.json")], client=keyed_client()
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "now_needs_fixtures"))

    def test_transcript_refusals_fall_back_to_the_summary(self):
        for capture_name, state in (
            ("notes__err-403__transcript.json", "forbidden"),
            ("notes__err-413__transcript.json", "transcript-too-large"),
        ):
            with self.subTest(state=state):
                folder = self.dir / state
                folder.mkdir()
                listing = {"notes": [json.loads((NOTES / "notes.json").read_text())["notes"][-1]], "hasMore": False}
                note_id = listing["notes"][0]["id"]
                (folder / "notes.json").write_text(json.dumps(listing))
                shutil.copy(ERRORS / capture_name, folder / f"notes__{note_id}@include=transcript.json")
                shutil.copy(NOTES / f"notes__{note_id}.json", folder / f"notes__{note_id}.json")
                (folder / "folders.json").write_text('{"folders": []}')
                (folder / "spaces.json").write_text('{"spaces": []}')
                out_path = folder / "receipt.json"
                code, _ = run(["--fixtures", str(folder), *WINDOW, "--out", str(out_path)])
                self.assertEqual(code, 0)
                receipt = json.loads(out_path.read_text())
                self.assertEqual(receipt["notes"][0]["transcript_state"], state)
                self.assertIsNone(receipt["notes"][0]["transcript"])
                ledger = BUILD.build(receipt, BUILD.as_of_date(None, receipt))
                self.assertIn("TRANSCRIPT_NOT_READ", {g["code"] for g in ledger["gaps"]})
                self.assertTrue(ledger["items"])
                self.assertTrue(all(i["evidence"] == "summary only" for i in ledger["items"]))

    def test_folder_filter_is_checked_against_folder_membership(self):
        out_path = self.dir / "receipt.json"
        code, _ = run(["--fixtures", str(NOTES), *WINDOW, "--folder-id", "fol_SYNinternal", "--out", str(out_path)])
        self.assertEqual(code, 0)
        receipt = json.loads(out_path.read_text())
        expected = sorted(
            json.loads(p.read_text())["id"]
            for p in NOTES.glob("notes__not_*@include=transcript.json")
            if "nosummary" not in p.name
            and any(f["id"] == "fol_SYNinternal" for f in json.loads(p.read_text())["folder_membership"])
        )
        self.assertEqual(sorted(n["id"] for n in receipt["notes"]), expected)
        self.assertEqual(receipt["completeness"]["notes_filtered_out_client_side"], 11 - len(expected))
        self.assertEqual(receipt["requests"][3]["params"]["folder_id"], "fol_SYNinternal")

    def test_mcp_import_needs_tools_list_and_reports_basic_gaps(self):
        note = json.loads((NOTES / "notes__not_SYN07pricing.json").read_text())
        export = self.dir / "mcp.json"
        export.write_text(json.dumps({"notes": [note]}))
        out_path = self.dir / "mcp-receipt.json"
        argv = ["--from-mcp", str(export), "--since", "2026-11-01", "--until", "2026-12-17", "--out", str(out_path)]
        code, out = run(argv)
        self.assertEqual((code, json.loads(out)["error"]), (2, "mcp_tools_not_listed"))
        export.write_text(json.dumps({"tools_listed": ["list_meetings", "get_meetings"], "notes": [note]}))
        code, out = run(argv)
        self.assertEqual(code, 0)
        receipt = json.loads(out_path.read_text())
        self.assertEqual(receipt["source"], "mcp")
        self.assertEqual(stat.S_IMODE(os.stat(out_path).st_mode), 0o600)
        self.assertTrue(receipt["completeness"]["window_older_than_mcp_history"])
        ledger = BUILD.build(receipt, BUILD.as_of_date(None, receipt))
        codes = {g["code"] for g in ledger["gaps"]}
        self.assertTrue({"MCP_30_DAY_CAP", "MCP_NO_TRANSCRIPTS", "MCP_WINDOW_BEYOND_HISTORY"} <= codes)
        self.assertEqual((ledger["counts"]["decisions"], ledger["counts"]["commitments"]), (1, 1))

    def test_csv_import_requires_known_columns(self):
        export = self.dir / "notes.csv"
        export.write_text("name,when\nx,y\n")
        argv = ["--from-csv", str(export), *WINDOW, "--out", str(self.dir / "csv.json")]
        code, out = run(argv)
        self.assertEqual((code, json.loads(out)["error"]), (2, "csv_columns_unrecognised"))
        export.write_text(
            "id,title,created_at,summary_markdown\n"
            'not_A,Acme: sync,2026-12-01T10:00:00Z,"### Next steps\n- Send Acme the plan by Fri 4 Dec."\n'
        )
        code, _ = run(argv)
        self.assertEqual(code, 0)
        receipt = json.loads((self.dir / "csv.json").read_text())
        self.assertEqual(receipt["source"], "csv")
        ledger = BUILD.build(receipt, BUILD.as_of_date(None, receipt))
        self.assertEqual(ledger["counts"]["overdue"], 1)
        self.assertIn("CSV_OWN_NOTES_ONLY", {g["code"] for g in ledger["gaps"]})


if __name__ == "__main__":
    unittest.main()
