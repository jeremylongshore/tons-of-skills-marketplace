"""mistral-failure-triage capture: probe states, GET-only reads, closed windows, private receipts.

A fake transport stands in for the network; no key exists and nothing leaves the machine.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/saas-packs/mistral-pack/skills/mistral-failure-triage"
FIXTURES = SKILL / "fixtures"
sys.path.insert(0, str(SKILL / "scripts"))

import capture_triage as CAPTURE  # noqa: E402
import mistral_api as API  # noqa: E402

PLANTED = "SYNTHETIC-KEY-placeholder-capture-0004"
NOW = dt.datetime(2026, 12, 16, 12, 0, tzinfo=dt.timezone.utc)
SUMMARY = json.loads((FIXTURES / "triage/captures/status-summary.json").read_text())
INCIDENTS = json.loads((FIXTURES / "triage/captures/status-incidents.json").read_text())
MODELS = json.loads((FIXTURES / "triage/captures/v1__models.json").read_text())


class FakeTransport:
    """Answers by path; records every request so tests can prove method and headers."""

    def __init__(self, models_status=200, models_body=None, models_headers=None, status_error=False):
        self.models = (models_status, models_headers or {}, models_body if models_body is not None else MODELS)
        self.status_error = status_error
        self.seen = []

    def __call__(self, request, timeout):
        self.seen.append((request.get_method(), request.full_url, dict(request.header_items())))
        path = request.full_url.split("?")[0]
        if path.endswith("/v1/models"):
            status, headers, body = self.models
            return status, headers, json.dumps(body).encode()
        if path.endswith("/api/v2/summary.json"):
            if self.status_error:
                return 503, {}, b"<html>unavailable</html>"
            return 200, {}, json.dumps(SUMMARY).encode()
        if path.endswith("/api/v2/incidents.json"):
            return 200, {}, json.dumps(INCIDENTS).encode()
        raise AssertionError("unexpected URL " + request.full_url)


def client(transport, key=PLANTED):
    return API.Client(API.Config(api_key=key), transport=transport, sleep=lambda _s: None)


def run(argv, transport, key=PLANTED):
    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = CAPTURE.main(argv, client=client(transport, key), now=NOW)
    return code, buffer.getvalue()


def capture_args(out, log="triage/app-log-window.jsonl", start="2026-12-15T14:00:00Z", end="2026-12-15T15:00:00Z"):
    return ["--log", str(FIXTURES / log), "--window-start", start, "--window-end", end, "--out", str(out)]


class ProbeTests(unittest.TestCase):
    def probe(self, transport, key=PLANTED):
        code, out = run(["--probe-only"], transport, key)
        return code, json.loads(out)

    def test_ok(self):
        code, out = self.probe(FakeTransport(models_headers={"x-ratelimit-limit-req-minute": "120"}))
        self.assertEqual((code, out["status"], out["key_state"]), (0, "probe-ok", "ok"))
        self.assertEqual(out["rate_limit_headers"], "observed")

    def test_missing_key_stops_before_any_request(self):
        transport = FakeTransport()
        code, out = self.probe(transport, key="")
        self.assertEqual((code, out["key_state"]), (2, "missing_api_key"))
        self.assertEqual(transport.seen, [])

    def test_named_failures(self):
        cases = {
            "invalid_api_key": (401, {"detail": "Invalid API Key"}),
            "no_api_budget": (402, {"type": "billing_no_api_budget_configured", "code": "2314", "message": "x"}),
            "organization_inactive": (403, {"type": "billing_organization_inactive", "code": "2305", "message": "x"}),
        }
        for state, (status, body) in cases.items():
            with self.subTest(state=state):
                code, out = self.probe(FakeTransport(models_status=status, models_body=body))
                self.assertEqual((code, out["key_state"], out["http_status"]), (2, state, status))

    def test_key_sent_only_as_bearer_and_never_printed(self):
        transport = FakeTransport()
        code, out = run(["--probe-only"], transport)
        self.assertEqual(code, 0)
        self.assertNotIn(PLANTED, out)
        method, url, headers = transport.seen[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith("https://api.mistral.ai/v1/models"))
        self.assertEqual(headers.get("Authorization"), "Bearer " + PLANTED)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_every_request_is_get_and_status_reads_carry_no_key(self):
        transport = FakeTransport()
        code, _ = run(capture_args(self.out), transport)
        self.assertEqual(code, 0)
        self.assertEqual({m for m, _u, _h in transport.seen}, {"GET"})
        for _method, url, headers in transport.seen:
            if "status.mistral.ai" in url:
                self.assertNotIn("Authorization", headers)
        self.assertEqual(len(transport.seen), 3)

    def test_receipt_is_0600_has_no_key_and_is_complete(self):
        code, out = run(capture_args(self.out), FakeTransport())
        self.assertEqual(code, 0)
        self.assertNotIn(PLANTED, out)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)
        text = self.out.read_text()
        self.assertNotIn(PLANTED, text)
        receipt = json.loads(text)
        self.assertTrue(receipt["collection_complete"])
        self.assertEqual(receipt["capture"]["mode"], "live")
        self.assertEqual(receipt["capture"]["http_attempts"], 3)
        self.assertEqual(receipt["log"]["records_in_window"], 500)
        self.assertEqual(len(receipt["log"]["sha256"]), 64)

    def test_missing_key_still_captures_logs_and_public_status(self):
        transport = FakeTransport()
        code, out = run(capture_args(self.out), transport, key="")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["key_state"], "missing_api_key")
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["status"]["state"], "ok")
        self.assertEqual(len(transport.seen), 2)  # status only; no authenticated call was attempted

    def test_status_failure_marks_capture_incomplete(self):
        code, _ = run(capture_args(self.out), FakeTransport(status_error=True))
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["collection_complete"])
        self.assertFalse(receipt["status"]["read"])

    def test_skip_status_is_recorded_as_not_read(self):
        transport = FakeTransport()
        code, _ = run(capture_args(self.out) + ["--skip-status"], transport)
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["status"]["state"], "not_read")
        self.assertTrue(receipt["collection_complete"])
        self.assertEqual(len(transport.seen), 1)

    def test_records_outside_window_are_counted_not_kept(self):
        code, _ = run(capture_args(self.out, start="2026-12-15T14:30:00Z", end="2026-12-15T14:45:00Z"), FakeTransport())
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        log = receipt["log"]
        self.assertEqual(log["records_in_window"] + log["records_outside_window"], 500)
        self.assertTrue(all("2026-12-15T14:30:00Z" <= r["ts"] < "2026-12-15T14:45:00Z" for r in receipt["records"]))

    def test_window_rules(self):
        cases = {
            "open_window": ("2026-12-16T11:00:00Z", "2026-12-16T13:00:00Z"),
            "invalid_window": ("2026-12-15T15:00:00Z", "2026-12-15T14:00:00Z"),
            "window_too_long": ("2026-10-01T00:00:00Z", "2026-12-15T00:00:00Z"),
        }
        for error, (start, end) in cases.items():
            with self.subTest(error=error):
                code, out = run(capture_args(self.out, start=start, end=end), FakeTransport())
                self.assertEqual((code, json.loads(out)["error"]), (2, error))
                self.assertFalse(self.out.exists())
        code, out = run(capture_args(self.out, start="yesterday"), FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "invalid_window"))

    def test_refuses_overwrite_without_force(self):
        self.assertEqual(run(capture_args(self.out), FakeTransport())[0], 0)
        code, out = run(capture_args(self.out), FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        self.assertEqual(run(capture_args(self.out) + ["--force"], FakeTransport())[0], 0)
        self.assertEqual(self.out.stat().st_mode & 0o777, 0o600)

    def test_missing_arguments_are_named(self):
        code, out = run(["--log", str(FIXTURES / "triage/free-mode-headers.json")], FakeTransport())
        self.assertEqual((code, json.loads(out)["error"]), (2, "missing_argument"))

    def test_key_in_log_is_redacted_from_receipt(self):
        log = Path(self.tmp.name) / "log.jsonl"
        log.write_text(
            json.dumps(
                {
                    "ts": "2026-12-15T14:10:00Z",
                    "status": 401,
                    "model": "mistral-small-latest",
                    "request_id": PLANTED,
                    "headers": {"x-ratelimit-limit-req-minute": PLANTED, "authorization": "Bearer " + PLANTED},
                    "body": {"detail": "bad key " + PLANTED},
                }
            )
            + "\n"
        )
        argv = ["--log", str(log), "--window-start", "2026-12-15T14:00:00Z", "--window-end", "2026-12-15T15:00:00Z"]
        code, out = run(argv + ["--out", str(self.out)], FakeTransport())
        self.assertEqual(code, 0)
        self.assertNotIn(PLANTED, self.out.read_text())
        self.assertNotIn(PLANTED, out)
        record = json.loads(self.out.read_text())["records"][0]
        self.assertEqual(record["request_id"], "[redacted]")
        self.assertEqual(record["rate_limit_headers"], {"x-ratelimit-limit-req-minute": "[redacted]"})


class ReadOnlyClientTests(unittest.TestCase):
    def test_bundled_client_refuses_non_get(self):
        c = client(FakeTransport())
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                with self.assertRaises(API.MistralApiError) as ctx:
                    c.request(method, "/v1/models")
                self.assertEqual(ctx.exception.code, "method_not_allowed")

    def test_scripts_make_no_other_network_calls(self):
        for name in ("classify_errors.py", "window_stats.py", "redact_bundle.py", "render_packet.py"):
            text = (SKILL / "scripts" / name).read_text()
            for forbidden in ("urllib.request", "http.client", "socket", "requests", ".request(", "get_status("):
                self.assertNotIn(forbidden, text, f"{name} contains {forbidden}")
        capture = (SKILL / "scripts/capture_triage.py").read_text()
        self.assertNotIn("urllib.request", capture)
        self.assertNotIn(".request(", capture)


if __name__ == "__main__":
    unittest.main()
