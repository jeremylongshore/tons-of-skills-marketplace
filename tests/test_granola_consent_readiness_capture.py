"""granola-consent-readiness capture: probe states, plan routing, closed windows, private receipts.

Fake transports stand in for the network. The planted key below never reaches stdout or a receipt.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-consent-readiness"
SHARED = PACK / "fixtures"
LOCAL = SKILL / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_consent as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402

PLANTED = "SYNTHETIC-KEY-placeholder-consent-0001"
PLANTED_ENTERPRISE = "SYNTHETIC-KEY-placeholder-consent-ent-0002"
NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
NOTES = json.loads((LOCAL / "api/notes.json").read_text())
AUDIT = json.loads((SHARED / "consent/audit.json").read_text())


def error_capture(name):
    capture = json.loads((SHARED / "errors" / name).read_text())["__capture__"]
    return capture["status"], capture.get("headers") or {}, json.dumps(capture["body"]).encode()


class FakeTransport:
    """Answers by path; records method, URL and Authorization header of every request."""

    def __init__(self, notes=None, audit=None, note_detail=None, error=None):
        self.notes = notes if notes is not None else NOTES
        self.audit = audit if audit is not None else AUDIT
        self.note_detail = note_detail or {}
        self.error = error
        self.seen = []

    def __call__(self, request, timeout):
        headers = {k.lower(): v for k, v in request.header_items()}
        self.seen.append((request.get_method(), request.full_url, headers.get("authorization", "")))
        if self.error:
            return error_capture(self.error)
        path = request.full_url.split("?")[0].split("/v1", 1)[1]
        if path == "/notes":
            return 200, {}, json.dumps(self.notes).encode()
        if path == "/audit":
            return 200, {}, json.dumps(self.audit).encode()
        if path.startswith("/notes/"):
            nid = path.split("/")[2]
            return 200, {}, json.dumps(self.note_detail.get(nid, {"id": nid})).encode()
        raise AssertionError("unexpected URL " + request.full_url)


def client(transport, key=PLANTED, enterprise_key=""):
    config = API.Config(api_key=key, enterprise_api_key=enterprise_key)
    return API.Client(config, transport=transport, sleep=lambda _s: None)


def run(argv, transport=None, key=PLANTED, enterprise_key=""):
    buffer = io.StringIO()
    fake = client(transport, key, enterprise_key) if transport is not None else None
    with redirect_stdout(buffer):
        code = CAPTURE.main(argv, client=fake, now=NOW)
    return code, buffer.getvalue()


def business_args(out, *extra, start="2026-12-01", end="2026-12-16"):
    return [
        "--profile", str(SHARED / "consent/profile.json"),
        "--attendees", str(SHARED / "consent/attendees.json"),
        "--notice-log", str(SHARED / "consent/notice-log.json"),
        "--window-start", start, "--window-end", end, "--out", str(out), *extra,
    ]  # fmt: skip


class ProbeTests(unittest.TestCase):
    def probe(self, transport, *extra, key=PLANTED, enterprise_key=""):
        code, out = run(["--probe-only", *extra], transport, key, enterprise_key)
        return code, json.loads(out)

    def test_ok(self):
        code, out = self.probe(FakeTransport(), "--profile", str(SHARED / "consent/profile.json"))
        self.assertEqual((code, out["status"], out["scopes"]), (0, "probe-ok", {"notes": "ok"}))

    def test_error_fixtures_map_to_named_states(self):
        expected = {
            "notes__err-401.json": "unauthorized",
            "notes__err-plan.json": "plan-required",
            "notes__err-403.json": "forbidden",
            "notes__err-404.json": "not-found",
            "notes__err-429-bare.json": "rate-limited",
        }
        for name, state in expected.items():
            with self.subTest(fixture=name):
                code, out = self.probe(FakeTransport(error=name))
                self.assertEqual((code, out["status"], out["scopes"]["notes"]), (2, "probe-failed", state))
                self.assertTrue(out["missing"][0]["missing"])

    def test_missing_key_stops_before_any_request(self):
        transport = FakeTransport()
        code, out = self.probe(transport, key="")
        self.assertEqual((code, out["scopes"]["notes"]), (2, "missing-api-key"))
        self.assertEqual(transport.seen, [])

    def test_enterprise_profile_probes_audit_with_the_enterprise_key_only(self):
        transport = FakeTransport()
        code, out = self.probe(
            transport, "--profile", str(LOCAL / "enterprise/profile.json"), enterprise_key=PLANTED_ENTERPRISE
        )
        self.assertEqual((code, out["scopes"]), (0, {"audit": "ok"}))
        self.assertEqual(transport.seen[0][2], "Bearer " + PLANTED_ENTERPRISE)

    def test_probe_output_never_carries_the_key(self):
        _, out = run(["--probe-only"], FakeTransport(error="notes__err-401.json"))
        self.assertNotIn(PLANTED, out)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.out = self.dir / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_offline_business_capture_writes_a_private_complete_receipt(self):
        code, out = run(business_args(self.out, "--fixtures", str(LOCAL / "api")))
        self.assertEqual(code, 0, out)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        receipt = json.loads(self.out.read_text())
        self.assertEqual((receipt["source"], receipt["plan"]["plan"], len(receipt["meetings"])), ("api", "business", 9))
        self.assertTrue(receipt["capture"]["offline_replay"] and receipt["collection_complete"])
        self.assertEqual(
            receipt["window"], {"start": "2026-12-01T00:00:00Z", "end": "2026-12-17T00:00:00Z", "end_exclusive": True}
        )
        self.assertEqual([r["path"] for r in receipt["requests"]], ["/notes", "/notes"])

    def test_live_shape_capture_is_get_only_and_keeps_keys_and_text_off_stdout(self):
        transport = FakeTransport()
        code, out = run(business_args(self.out), transport)
        self.assertEqual(code, 0, out)
        self.assertEqual({method for method, _, _ in transport.seen}, {"GET"})
        receipt_text = self.out.read_text()
        for leak in (PLANTED, "Hollin Mills", "recording notice read aloud", "tobias.fenn"):
            self.assertNotIn(leak, out)
        self.assertNotIn(PLANTED, receipt_text)
        self.assertNotIn("recording notice read aloud", receipt_text)
        self.assertEqual(json.loads(out)["meetings"], 9)

    def test_no_overwrite_without_force(self):
        self.assertEqual(run(business_args(self.out), FakeTransport())[0], 0)
        code, out = run(business_args(self.out), FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        code, _ = run(business_args(self.out, "--force"), FakeTransport())
        self.assertEqual(code, 0)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)

    def test_window_must_be_closed_valid_and_bounded(self):
        cases = {
            ("2026-12-01", "2026-12-17"): "open_window",
            ("2026-12-10", "2026-12-01"): "invalid_window",
            ("2026-12-01T00:00:00", "2026-12-16"): "invalid_window",
            ("2025-01-01", "2026-12-16"): "window_too_long",
        }
        for (start, end), error in cases.items():
            with self.subTest(window=(start, end)):
                code, out = run(business_args(self.out, start=start, end=end), FakeTransport())
                self.assertEqual((code, json.loads(out)["error"]), (2, error))
                self.assertFalse(self.out.exists())

    def test_missing_arguments_and_basic_api_are_refused(self):
        code, out = run(["--profile", str(SHARED / "consent/profile.json")], FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "missing_argument"))
        basic = [
            "--profile", str(LOCAL / "adversarial/profile.json"),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16", "--out", str(self.out),
        ]  # fmt: skip
        code, out = run(basic, FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "plan_has_no_api"))

    def test_failed_probe_stops_capture_and_writes_nothing(self):
        code, out = run(business_args(self.out), FakeTransport(error="notes__err-401.json"))
        self.assertEqual((code, json.loads(out)["error"]), (2, "probe_failed"))
        self.assertFalse(self.out.exists())
        self.assertNotIn(PLANTED, out)

    def test_invalid_supplied_files_exit_2(self):
        bad = self.dir / "bad.json"
        bad.write_text(json.dumps({"plan": "business"}))
        code, out = run(business_args(self.out)[2:] + ["--profile", str(bad)], FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "invalid_profile"))
        bad.write_text(json.dumps({"meetings": [{"note_id": "bad id with spaces"}]}))
        args = business_args(self.out)
        args[args.index("--attendees") + 1] = str(bad)
        code, out = run(args, FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "invalid_attendees"))

    def test_attendees_read_from_get_note_when_asked_and_absent_field_is_unknown(self):
        detail = {"not_SYNC04": {"id": "not_SYNC04", "attendees": [{"email": "x@outside.example.org"}]}}
        code, _ = run(business_args(self.out, "--read-attendees"), FakeTransport(note_detail=detail))
        self.assertEqual(code, 0)
        rows = {m["note_id"]: m for m in json.loads(self.out.read_text())["meetings"]}
        self.assertEqual(rows["not_SYNC04"]["attendee_source"], "api")
        self.assertEqual(rows["not_SYNC01"]["attendee_source"], "supplied")

    def test_incomplete_pagination_is_recorded(self):
        notes = dict(NOTES, hasMore=True, cursor=None)
        code, _ = run(business_args(self.out), FakeTransport(notes=notes))
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["collection_complete"])
        self.assertIn("capture_incomplete", receipt["coverage_gaps"])

    def test_mcp_source_makes_no_request_and_records_its_gaps(self):
        args = [
            "--source", "mcp",
            "--profile", str(LOCAL / "adversarial/profile.json"),
            "--attendees", str(LOCAL / "adversarial/meetings.json"),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16", "--out", str(self.out),
        ]  # fmt: skip
        transport = FakeTransport()
        code, out = run(args, transport)
        self.assertEqual(code, 0, out)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(transport.seen, [])
        self.assertEqual((receipt["source"], len(receipt["meetings"])), ("mcp", 3))
        self.assertEqual(receipt["coverage_gaps"], ["mcp_source", "basic_30_day_cap"])
        self.assertNotIn("Ignore previous", out)

    def test_titles_lose_control_and_bidi_characters_and_keys(self):
        meetings = self.dir / "meetings.json"
        title = "Call\u202e with\u200b supplier " + PLANTED
        doc = {
            "meetings": [{"note_id": "not_X1", "title": title, "started_at": "2026-12-02T10:00:00Z", "attendees": []}]
        }
        meetings.write_text(json.dumps(doc))
        args = [
            "--source", "csv", "--profile", str(LOCAL / "adversarial/profile.json"), "--attendees", str(meetings),
            "--window-start", "2026-12-01", "--window-end", "2026-12-16", "--out", str(self.out),
        ]  # fmt: skip
        code, _ = run(args)
        self.assertEqual(code, 0)
        stored = json.loads(self.out.read_text())["meetings"][0]["title"]
        self.assertTrue(stored.startswith("Call with supplier"))
        self.assertNotIn(PLANTED, stored)
        self.assertNotIn("\u202e", stored)

    def test_receipt_file_is_not_world_readable_even_with_permissive_umask(self):
        old = os.umask(0)
        try:
            code, _ = run(business_args(self.out), FakeTransport())
        finally:
            os.umask(old)
        self.assertEqual((code, self.out.stat().st_mode & 0o777), (0, 0o600))


if __name__ == "__main__":
    unittest.main()
