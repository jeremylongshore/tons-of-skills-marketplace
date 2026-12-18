"""granola-workspace-exposure-auditor capture: probe states, Enterprise key routing, closed windows, private receipts.

All data is SYNTHETIC. Offline replay and a fake transport stand in for the network; no real key exists.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/granola-pack"
SKILL = PACK / "skills/granola-workspace-exposure-auditor"
FIX = PACK / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_exposure as CAPTURE  # noqa: E402
import granola_api as API  # noqa: E402

NOW = dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)
NOTES_KEY = "SYNTHETIC-KEY-granola-notes-canary-0101"
ENTERPRISE_KEY = "SYNTHETIC-KEY-granola-enterprise-canary-0102"
WINDOW = ["--window-start", "2026-11-17T00:00:00Z", "--window-end", "2026-12-17T00:00:00Z"]
PAGES = {
    "": json.loads((FIX / "audit/audit.json").read_text()),
    "a2": json.loads((FIX / "audit/audit@cursor=a2.json").read_text()),
}


def run(argv, client=None):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = CAPTURE.main(argv, client=client, now=NOW)
    return code, buffer.getvalue()


def error_dir(tmp: Path, error_file: str) -> Path:
    """A capture folder whose /audit answers with one of the shared error envelopes."""
    folder = tmp / error_file
    folder.mkdir()
    shutil.copyfile(FIX / "errors" / error_file, folder / "audit.json")
    return folder


class FakeTransport:
    """Serves the audit pages, 404 for analytics; records method, path and Authorization."""

    def __init__(self, audit_status=200):
        self.audit_status = audit_status
        self.seen = []

    def __call__(self, request, timeout):
        url = request.full_url
        self.seen.append((request.get_method(), url, request.get_header("Authorization")))
        path, _, query = url.partition("?")
        if path.endswith("/v1/audit"):
            if self.audit_status != 200:
                return (
                    self.audit_status,
                    {},
                    json.dumps({"error": {"message": "This key type cannot read audit"}}).encode(),
                )
            cursor = dict(p.split("=", 1) for p in query.split("&") if "=" in p).get("cursor", "")
            return 200, {}, json.dumps(PAGES[cursor]).encode()
        if path.endswith("/v1/analytics"):
            return 404, {}, b'{"error": {"message": "not found"}}'
        raise AssertionError("unexpected URL " + url)


def live_client(transport, notes=NOTES_KEY, enterprise=""):
    config = API.Config(api_key=notes, enterprise_api_key=enterprise)
    return API.Client(config, transport=transport, sleep=lambda _s: None, throttle=API.Throttle(enabled=False))


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_probe_ok_offline(self):
        code, out = run(["--probe-only", "--fixtures", str(FIX / "audit")])
        result = json.loads(out)
        self.assertEqual((code, result["status"], result["audit_state"]), (0, "probe-ok", "ok"))
        self.assertTrue(result["plan"].startswith("enterprise"))

    def test_probe_states_from_error_fixtures(self):
        cases = {
            "notes__err-401.json": "unauthorized",
            "notes__err-403.json": "forbidden",
            "notes__err-plan.json": "plan-required",
            "notes__err-404.json": "not-found",
            "notes__err-429-retry.json": "rate-limited",
            "notes__err-429-bare.json": "rate-limited",
        }
        for name, state in cases.items():
            with self.subTest(fixture=name):
                code, out = run(["--probe-only", "--skip-analytics", "--fixtures", str(error_dir(self.dir, name))])
                result = json.loads(out)
                self.assertEqual((code, result["status"], result["audit_state"]), (2, "probe-failed", state))
                self.assertTrue(result["missing"])

    def test_notes_key_alone_is_named(self):
        transport = FakeTransport(audit_status=403)
        code, out = run(["--probe-only", "--skip-analytics"], client=live_client(transport))
        result = json.loads(out)
        self.assertEqual((code, result["audit_state"]), (2, "forbidden"))
        self.assertEqual(result["missing"][0]["state"], "enterprise-key-absent")
        self.assertIn("a notes key (GRANOLA_API_KEY) alone cannot read the Audit API", result["missing"][0]["missing"])
        self.assertIn("GRANOLA_ENTERPRISE_API_KEY", out)
        self.assertNotIn(NOTES_KEY, out)

    def test_no_key_at_all_sends_nothing(self):
        transport = FakeTransport()
        code, out = run(["--probe-only", "--skip-analytics"], client=live_client(transport, notes=""))
        self.assertEqual((code, json.loads(out)["audit_state"]), (2, "missing-api-key"))
        self.assertEqual(transport.seen, [])

    def test_enterprise_key_goes_to_audit_only_and_is_never_printed(self):
        transport = FakeTransport()
        code, out = run(["--probe-only"], client=live_client(transport, enterprise=ENTERPRISE_KEY))
        self.assertEqual(code, 0)
        for method, url, auth in transport.seen:
            self.assertEqual(method, "GET")
            self.assertEqual(auth, "Bearer " + ENTERPRISE_KEY, url)
        self.assertNotIn(ENTERPRISE_KEY, out)
        self.assertNotIn(NOTES_KEY, out)
        self.assertEqual(json.loads(out)["analytics_state"], "not-found")


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.out = self.dir / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_offline_capture_writes_private_receipt(self):
        code, out = run(["--fixtures", str(FIX / "audit"), *WINDOW, "--out", str(self.out)])
        self.assertEqual(code, 0)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["source"], "api")
        self.assertEqual(receipt["window"]["start"], "2026-11-17T00:00:00Z")
        self.assertEqual(receipt["audit"]["pages"], 2)
        self.assertTrue(receipt["collection_complete"])
        self.assertEqual(receipt["audit"]["events_in_window"], 37)
        self.assertEqual({r["method"] for r in receipt["requests"]}, {"GET"})
        self.assertEqual(receipt["probe"]["status"], "probe-ok")
        self.assertIn("analytics_not_read", receipt["gaps"])
        self.assertEqual(receipt["audit_retention"]["days"], 365)
        self.assertEqual(json.loads(out)["events_in_window"], 37)

    def test_stdout_has_no_key_or_member_addresses(self):
        transport = FakeTransport()
        code, out = run([*WINDOW, "--out", str(self.out)], client=live_client(transport, enterprise=ENTERPRISE_KEY))
        self.assertEqual(code, 0)
        for secret in (NOTES_KEY, ENTERPRISE_KEY, "@example.com"):
            self.assertNotIn(secret, out)
        receipt_text = self.out.read_text()
        self.assertNotIn(NOTES_KEY, receipt_text)
        self.assertNotIn(ENTERPRISE_KEY, receipt_text)
        self.assertTrue(all(m == "GET" for m, _u, _a in transport.seen))

    def test_no_overwrite_without_force(self):
        self.out.write_text("keep me")
        code, out = run(["--fixtures", str(FIX / "audit"), *WINDOW, "--out", str(self.out)])
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        self.assertEqual(self.out.read_text(), "keep me")
        code, _ = run(["--fixtures", str(FIX / "audit"), *WINDOW, "--out", str(self.out), "--force"])
        self.assertEqual(code, 0)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)

    def test_window_must_be_given_closed_and_ordered(self):
        cases = {
            "window_required": [],
            "open_window": ["--window-start", "2026-12-01T00:00:00Z", "--window-end", "2026-12-18T00:00:00Z"],
            "invalid_window": ["--window-start", "2026-12-10T00:00:00Z", "--window-end", "2026-12-01T00:00:00Z"],
        }
        for error, window in cases.items():
            with self.subTest(error=error):
                code, out = run(["--fixtures", str(FIX / "audit"), *window, "--out", str(self.out)])
                self.assertEqual((code, json.loads(out)["error"]), (2, error))
                self.assertFalse(self.out.exists())
        code, out = run(["--fixtures", str(FIX / "audit"), *WINDOW, "--window-start", "2026-12-01"])
        self.assertEqual(code, 2)

    def test_failed_probe_writes_no_receipt(self):
        folder = error_dir(self.dir, "notes__err-403.json")
        code, out = run(["--fixtures", str(folder), *WINDOW, "--out", str(self.out)])
        self.assertEqual((code, json.loads(out)["status"]), (2, "probe-failed"))
        self.assertFalse(self.out.exists())

    def test_truncated_paging_is_marked_incomplete(self):
        code, _ = run(["--fixtures", str(FIX / "audit"), *WINDOW, "--max-pages", "1", "--out", str(self.out)])
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["collection_complete"])
        self.assertIn("audit_pages_incomplete", receipt["gaps"])

    def test_mcp_events_file(self):
        code, _ = run(["--events-file", str(FIX / "audit/audit.json"), *WINDOW, "--out", str(self.out)])
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertEqual((receipt["source"], receipt["requests"]), ("mcp", []))
        self.assertIn("mcp_source_completeness_unknown", receipt["gaps"])
        self.assertFalse(receipt["collection_complete"])

    def test_settings_are_copied_as_user_supplied(self):
        argv = [
            "--fixtures",
            str(FIX / "audit"),
            *WINDOW,
            "--out",
            str(self.out),
            "--settings",
            str(FIX / "settings/settings-checklist.json"),
            "--policy",
            str(FIX / "settings/policy.json"),
        ]
        self.assertEqual(run(argv)[0], 0)
        receipt = json.loads(self.out.read_text())
        self.assertEqual((receipt["settings"]["source"], len(receipt["settings"]["rows"])), ("user-supplied", 8))
        self.assertEqual(len(receipt["policy"]["rules"]), 6)

    def test_bad_arguments_exit_2(self):
        for argv in (
            ["--bogus"],
            ["--fixtures", str(FIX / "audit"), *WINDOW],
            ["--source", "mcp", *WINDOW, "--out", str(self.out)],
        ):
            with self.subTest(argv=argv[0]):
                code, out = run(argv)
                self.assertEqual(code, 2)
                self.assertIn("error", json.loads(out))


if __name__ == "__main__":
    unittest.main()
