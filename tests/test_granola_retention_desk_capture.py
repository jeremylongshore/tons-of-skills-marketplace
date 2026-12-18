"""granola-retention-desk capture: probe states, key routing, read-only requests, private receipts.

A fake transport answers from the SYNTHETIC fixtures (and from fixtures/errors for probe failures);
no test touches the network, and the only keys are planted canaries.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-retention-desk"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_retention as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402
import retention_lib as LIB  # noqa: E402

KEY = "SYNTHETIC-KEY-retention-canary-capture-0001"
EKEY = "SYNTHETIC-KEY-retention-canary-enterprise-0002"
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
DIRS = [PACK / "fixtures/retention", SKILL / "fixtures/subject-notes", PACK / "fixtures/notes"]
CONTEXT = str(PACK / "fixtures/retention/context.json")
ERRORS = PACK / "fixtures/errors"


def envelope(name):
    capture = json.loads((ERRORS / name).read_text())["__capture__"]
    return capture["status"], capture.get("headers") or {}, json.dumps(capture["body"]).encode()


class FakeTransport:
    """Fixture replay plus per-path overrides; records method, path and Authorization of every request."""

    def __init__(self, overrides=None):
        self.fixtures = LIB.multi_fixture_transport(DIRS)
        self.overrides = overrides or {}
        self.seen = []

    def __call__(self, request, timeout):
        parts = urllib.parse.urlsplit(request.full_url)
        path = parts.path[len("/v1") :]
        self.seen.append((request.get_method(), path, request.get_header("Authorization")))
        for (method, prefix), answer in self.overrides.items():
            if request.get_method() == method and path == prefix:
                return answer
        return self.fixtures(request, timeout)


def client(transport, key=KEY, enterprise=""):
    return API.Client(
        API.Config(api_key=key, enterprise_api_key=enterprise),
        transport=transport,
        sleep=lambda _s: None,
        throttle=API.Throttle(enabled=False),
    )


def run(argv, transport, key=KEY, enterprise=""):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = CAPTURE.main(argv, client=client(transport, key, enterprise), now=NOW)
    return code, buffer.getvalue()


class ProbeTests(unittest.TestCase):
    def probe(self, overrides=None, key=KEY, enterprise=""):
        transport = FakeTransport(overrides)
        code, out = run(["--probe-only"], transport, key, enterprise)
        return code, json.loads(out), transport

    def test_ok_reports_deletion_permission_as_unknown(self):
        code, out, _t = self.probe()
        self.assertEqual((code, out["status"], out["notes"]), (0, "probe-ok", "ok"))
        self.assertTrue(out["deletion_permission"].startswith("unknown"))
        self.assertIn("off by default", out["deletion_permission"])
        self.assertIn("403", out["deletion_permission"])

    def test_without_an_enterprise_key_holds_are_not_checked_and_not_requested(self):
        _code, out, transport = self.probe()
        self.assertTrue(out["legal_holds"].startswith("not-checked"))
        self.assertFalse(any(path.startswith("/legal-holds") for _m, path, _a in transport.seen))

    def test_enterprise_key_goes_to_holds_only(self):
        _code, out, transport = self.probe(enterprise=EKEY)
        self.assertEqual(out["legal_holds"], "ok")
        auth = {path: header for _m, path, header in transport.seen}
        self.assertEqual(auth["/legal-holds"], "Bearer " + EKEY)
        self.assertEqual(auth["/notes"], "Bearer " + KEY)

    def test_error_fixtures_map_to_named_missing_pieces(self):
        cases = {
            "notes__err-401.json": ("unauthorized", "GRANOLA_API_KEY"),
            "notes__err-403.json": ("forbidden", "admin"),
            "notes__err-plan.json": ("plan-required", "MCP"),
            "notes__err-429-bare.json": ("rate-limited", "could not be checked"),
        }
        for name, (state, words) in cases.items():
            with self.subTest(fixture=name):
                code, out, _t = self.probe({("GET", "/notes"): envelope(name)})
                self.assertEqual(
                    (code, out["status"], out["notes"], out["error"]), (2, "probe-failed", state, "probe-failed")
                )
                self.assertIn(words, out["missing"][0]["missing"])

    def test_missing_key_sends_nothing(self):
        code, out, transport = self.probe(key="")
        self.assertEqual((code, out["notes"]), (2, "missing-api-key"))
        self.assertEqual(transport.seen, [])

    def test_probe_never_prints_a_key(self):
        _code, _out, _t = self.probe(enterprise=EKEY)
        code, text = run(
            ["--probe-only"], FakeTransport({("GET", "/notes"): envelope("notes__err-401.json")}), KEY, EKEY
        )
        self.assertEqual(code, 2)
        self.assertNotIn(KEY, text)
        self.assertNotIn(EKEY, text)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def capture(self, *extra, overrides=None, enterprise=EKEY, name="receipt.json"):
        transport = FakeTransport(overrides)
        out = self.dir / name
        code, text = run(["--context", CONTEXT, "--out", str(out), *extra], transport, KEY, enterprise)
        return code, text, out, transport

    def test_offline_replay_writes_a_private_complete_receipt(self):
        tmp = self.dir / "offline.json"
        argv = [a for d in DIRS for a in ("--fixtures", str(d))] + ["--context", CONTEXT, "--out", str(tmp)]
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = CAPTURE.main(argv, now=NOW)
        out = json.loads(buffer.getvalue())
        self.assertEqual((code, out["notes_in_scope"], out["notes_search_hits"], out["transcript_hits"]), (1, 5, 4, 7))
        self.assertEqual(os.stat(tmp).st_mode & 0o777, 0o600)
        receipt = json.loads(tmp.read_text())
        self.assertEqual((receipt["source"], receipt["legal_holds"]["state"]), ("api", "read"))
        self.assertTrue(receipt["capture"]["offline_replay"])
        self.assertTrue(receipt["completeness"]["complete"])

    def test_receipt_records_source_window_filters_plan_and_every_request(self):
        code, _text, out, transport = self.capture()
        receipt = json.loads(out.read_text())
        self.assertEqual(code, 1)
        self.assertIsNone(receipt["window"])
        self.assertEqual(receipt["filters"]["subject"], "Wren Halloway")
        self.assertEqual(receipt["plan"]["stated"], "enterprise")
        self.assertEqual(receipt["context"]["key_may_delete"], False)
        self.assertEqual(len(receipt["requests"]), len(transport.seen))
        self.assertEqual(receipt["capture"]["base_host"], "public-api.granola.ai")

    def test_only_reads_are_sent(self):
        _code, _text, _out, transport = self.capture()
        methods = {(m, p) for m, p, _a in transport.seen if m != "GET"}
        self.assertEqual(methods, {("POST", "/notes/search"), ("POST", "/notes/transcripts/search")})
        self.assertFalse(any(m == "DELETE" for m, _p, _a in transport.seen))

    def test_no_key_or_transcript_text_reaches_stdout_or_the_receipt_keys(self):
        _code, text, out, _t = self.capture()
        for needle in (KEY, EKEY, "Wren", "look at that", "Brindlewood"):
            self.assertNotIn(needle, text)
        receipt = out.read_text()
        self.assertNotIn(KEY, receipt)
        self.assertNotIn(EKEY, receipt)

    def test_existing_receipt_is_never_overwritten_without_force(self):
        self.capture()
        code, text, _out, transport = self.capture()
        self.assertEqual((code, json.loads(text)["error"]), (2, "output-exists"))
        self.assertEqual(transport.seen, [])
        code, _text, out, _t = self.capture("--force")
        self.assertEqual(code, 1)
        self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)

    def test_open_window_is_refused_before_any_request(self):
        code, text, _out, transport = self.capture(
            "--window-start", "2026-12-01T00:00:00Z", "--window-end", "2026-12-18T00:00:00Z"
        )
        self.assertEqual((code, json.loads(text)["error"]), (2, "open-window"))
        self.assertEqual(transport.seen, [])

    def test_half_or_backwards_windows_are_invalid(self):
        for extra in (
            ["--window-start", "2026-12-01T00:00:00Z"],
            ["--window-start", "2026-12-10T00:00:00Z", "--window-end", "2026-12-01T00:00:00Z"],
        ):
            with self.subTest(extra=extra):
                code, text, _out, _t = self.capture(*extra)
                self.assertEqual((code, json.loads(text)["error"]), (2, "invalid-window"))

    def test_closed_window_keeps_only_notes_inside_it(self):
        code, text, out, _t = self.capture(
            "--window-start", "2026-12-01T00:00:00Z", "--window-end", "2026-12-10T00:00:00Z"
        )
        receipt = json.loads(out.read_text())
        self.assertEqual((code, json.loads(text)["notes_in_scope"]), (1, 2))
        self.assertEqual(sorted(receipt["notes"]), ["not_SYNR02", "not_SYNR03"])
        self.assertEqual(receipt["filters"]["notes_outside_window"], 3)

    def test_failed_probe_stops_before_any_search(self):
        code, text, out, transport = self.capture(overrides={("GET", "/notes"): envelope("notes__err-401.json")})
        self.assertEqual((code, json.loads(text)["error"]), (2, "probe-failed"))
        self.assertEqual([p for _m, p, _a in transport.seen], ["/notes", "/legal-holds"])
        self.assertFalse(out.exists())

    def test_transcript_search_switched_off_is_a_recorded_gap(self):
        body = json.dumps({"error": {"message": "Transcript access is disabled"}}).encode()
        code, text, out, _t = self.capture(overrides={("POST", "/notes/transcripts/search"): (403, {}, body)})
        receipt = json.loads(out.read_text())
        self.assertEqual((code, json.loads(text)["notes_in_scope"]), (1, 4))
        self.assertEqual(receipt["transcript_search"]["state"], "forbidden")
        self.assertIn("transcript-search-forbidden", receipt["completeness"]["reasons"])
        self.assertIn("transcript reading", receipt["transcript_search"]["error"]["hint"])

    def test_unreadable_note_is_recorded_not_guessed(self):
        _code, _text, out, _t = self.capture(overrides={("GET", "/notes/not_SYNR04"): envelope("notes__err-404.json")})
        receipt = json.loads(out.read_text())
        self.assertEqual(receipt["notes"]["not_SYNR04"], {"read": "not-found", "sha256": None})
        self.assertIn("note-read-failed", receipt["completeness"]["reasons"])

    def test_more_search_results_mark_the_capture_incomplete(self):
        page = json.loads((PACK / "fixtures/retention/post__notes__search@query=wren-halloway.json").read_text())
        page.update({"hasMore": True, "cursor": "s2"})
        _code, _text, out, _t = self.capture(
            overrides={("POST", "/notes/search"): (200, {}, json.dumps(page).encode())}
        )
        self.assertIn("notes-search-incomplete", json.loads(out.read_text())["completeness"]["reasons"])

    def test_key_shaped_text_in_a_hit_is_redacted(self):
        page = json.loads((PACK / "fixtures/retention/post__notes__search@query=wren-halloway.json").read_text())
        page["results"][0]["snippet"] = "Wren Halloway pasted grn_SYNTHETICleak0099 into the chat."
        _code, _text, out, _t = self.capture(
            overrides={("POST", "/notes/search"): (200, {}, json.dumps(page).encode())}
        )
        text = out.read_text()
        self.assertNotIn("grn_SYNTHETICleak0099", text)
        self.assertIn("[REDACTED]", text)

    def test_subject_and_context_are_validated(self):
        code, text = run(["--subject", "   ", "--out", str(self.dir / "x.json")], FakeTransport())
        self.assertEqual((code, json.loads(text)["error"]), (2, "invalid-subject"))
        bad = self.dir / "ctx.json"
        bad.write_text(json.dumps({"subject": "Wren Halloway", "key_may_delete": "maybe"}))
        code, text = run(["--context", str(bad), "--out", str(self.dir / "y.json")], FakeTransport())
        self.assertEqual((code, json.loads(text)["error"]), (2, "invalid-context"))


class McpCaptureTests(unittest.TestCase):
    def test_tools_list_must_be_recorded_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "mcp.json"
            src.write_text(json.dumps({"hits": [{"note_id": "not_SYNR01"}]}))
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = CAPTURE.main(
                    ["--mcp-capture", str(src), "--subject", "Wren Halloway", "--out", str(Path(tmp) / "r.json")],
                    now=NOW,
                )
            self.assertEqual((code, json.loads(buffer.getvalue())["error"]), (2, "mcp-tools-not-listed"))

    def test_mcp_receipt_has_source_mcp_and_no_holds(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "r.json"
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = CAPTURE.main(
                    [
                        "--mcp-capture",
                        str(SKILL / "fixtures/mcp/mcp-capture.json"),
                        "--subject",
                        "Wren Halloway",
                        "--out",
                        str(out),
                    ],
                    now=NOW,
                )
            receipt = json.loads(out.read_text())
            self.assertEqual((code, receipt["source"], receipt["legal_holds"]["state"]), (1, "mcp", "not-checked"))
            self.assertEqual(
                receipt["probe"]["tools_listed"], ["search_meetings", "get_meetings", "list_meeting_folders"]
            )
            self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)
            self.assertFalse(receipt["completeness"]["complete"])


if __name__ == "__main__":
    unittest.main()
