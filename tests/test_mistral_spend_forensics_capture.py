"""Offline tests for the Mistral spend-forensics probe and capture (fake transport or fixtures, no network)."""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import stat
import tempfile
import unittest
import urllib.parse
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-spend-forensics"
FIXTURES = SKILL / "fixtures"
SPEC = importlib.util.spec_from_file_location("mistral_spend_capture", SKILL / "scripts/capture_spend.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
api = capture.api

API_KEY = "SYNTHETIC-KEY-standard-canary-0123456789abcdef0123"
ADMIN_KEY = "SYNTHETIC-KEY-admin-canary-0123456789abcdef01234"
NOW = dt.datetime(2026, 12, 16, 12, 0, tzinfo=dt.timezone.utc)
MONTH = ["--month", "11", "--year", "2026"]
MODELS = (200, {"x-ratelimit-limit-req-minute": "60"}, {"object": "list", "data": [{"id": "mistral-small-latest"}]})
USAGE = (200, {}, {"currency": "USD", "chat": 10.5, "ocr": 1.0, "vibe_code": 0.0, "fine_tuning": [], "vibe_usage": 0})


class FakeTransport:
    """Answers by path; records every request's method, path, query and auth headers."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, request, timeout):
        parts = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        headers = {k.lower(): v for k, v in request.header_items()}
        self.calls.append({"method": request.get_method(), "path": parts.path, "query": query, "headers": headers})
        assert request.get_method() == "GET"
        route = self.routes.get((parts.path, query.get("workspace_id"))) or self.routes.get(parts.path)
        if route is None:
            return 404, {}, b'{"detail": "not found"}'
        status, headers_out, body = route
        return status, headers_out, json.dumps(body).encode()


def run(argv, routes=None, env=None, fixtures=None):
    transport = FakeTransport(routes or {})
    stdout = io.StringIO()
    if fixtures:
        argv = [*argv, "--fixtures", str(fixtures)]
    with contextlib.redirect_stdout(stdout):
        code = capture.main(
            argv, env=env if env is not None else {}, transport=transport, sleep=lambda s: None, clock=lambda: NOW
        )
    return code, stdout.getvalue(), transport


class ProbeTests(unittest.TestCase):
    def test_missing_key_fails_cleanly_without_a_request(self):
        code, out, transport = run(["--probe-only", *MONTH], env={})
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "missing_api_key")
        self.assertEqual(transport.calls, [])

    def test_invalid_key_is_named_and_never_echoed(self):
        routes = {"/v1/models": (401, {}, {"detail": f"Invalid API Key {API_KEY}"})}
        code, out, _ = run(["--probe-only", *MONTH], routes, env={"MISTRAL_API_KEY": API_KEY})
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "invalid_api_key")
        self.assertNotIn(API_KEY, out)
        self.assertNotIn("SYNTHETIC-KEY-", out)

    def test_standard_key_without_admin_key_is_the_non_enterprise_path(self):
        code, out, transport = run(["--probe-only", *MONTH], {"/v1/models": MODELS}, env={"MISTRAL_API_KEY": API_KEY})
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result["path"], "non_enterprise")
        self.assertEqual(result["result"]["admin"]["state"], "enterprise_admin_key_absent")
        self.assertEqual([c["path"] for c in transport.calls], ["/v1/models"])

    def test_admin_key_without_access_stops(self):
        routes = {"/v1/models": MODELS, "/v1/admin/usage": (403, {}, {"detail": "forbidden"})}
        env = {"MISTRAL_API_KEY": API_KEY, "MISTRAL_ADMIN_API_KEY": ADMIN_KEY}
        code, out, transport = run(["--probe-only", *MONTH], routes, env=env)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "admin_key_without_access")
        self.assertNotIn(ADMIN_KEY, out)
        admin_call = [c for c in transport.calls if c["path"] == "/v1/admin/usage"][0]
        self.assertEqual(admin_call["headers"].get("x-api-key"), ADMIN_KEY)
        self.assertNotIn("authorization", admin_call["headers"])
        models_call = [c for c in transport.calls if c["path"] == "/v1/models"][0]
        self.assertNotIn("x-api-key", models_call["headers"])

    def test_admin_key_alone_is_enough_for_the_enterprise_path(self):
        routes = {"/v1/admin/usage": USAGE}
        code, out, _ = run(["--probe-only", *MONTH], routes, env={"MISTRAL_ADMIN_API_KEY": ADMIN_KEY})
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["path"], "enterprise_admin")

    def test_fixture_probes_match_ground_truth(self):
        truth = json.loads((FIXTURES / "ground_truth.json").read_text())["probe"]
        for folder, expected in truth.items():
            code, out, _ = run(["--probe-only", *MONTH], fixtures=FIXTURES / folder)
            self.assertEqual(code, expected["exit"], folder)
            result = json.loads(out)
            if "path" in expected:
                self.assertEqual(result["path"], expected["path"], folder)
            else:
                self.assertEqual(result["error"], expected["error"], folder)

    def test_bundled_client_refuses_any_method_but_get(self):
        client = api.Client.from_fixtures(FIXTURES / "api-enterprise")
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.assertRaises(api.MistralApiError) as ctx:
                client.request(method, "/v1/admin/usage")
            self.assertEqual(ctx.exception.code, "method_not_allowed")


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_enterprise_fixture_capture_writes_private_complete_receipt(self):
        workspaces = ["SYNTHETIC-ws-alpha", "SYNTHETIC-ws-beta", "SYNTHETIC-ws-gamma"]
        argv = [*MONTH, "--out", str(self.out)] + [x for w in workspaces for x in ("--workspace-id", w)]
        code, out, _ = run(argv, fixtures=FIXTURES / "api-enterprise")
        self.assertEqual(code, 0, out)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["context"]["path"], "enterprise_admin")
        self.assertTrue(receipt["context"]["collection_complete"])
        self.assertFalse(receipt["context"]["proven_live"])
        self.assertEqual(sorted(receipt["admin_usage"]["workspaces"]), workspaces)
        self.assertEqual(receipt["admin_usage"]["organization"]["chat"], 412.3)
        self.assertIsNotNone(receipt["admin_spend_limit"])
        self.assertTrue(any("billing" in item for item in receipt["not_read"]))

    def test_live_shaped_capture_sends_get_only_and_never_writes_keys(self):
        routes = {
            "/v1/models": MODELS,
            "/v1/admin/usage": USAGE,
            "/v1/admin/spend-limit": (200, {}, {"currency": "USD"}),
        }
        env = {"MISTRAL_API_KEY": API_KEY, "MISTRAL_ADMIN_API_KEY": ADMIN_KEY}
        code, out, transport = run([*MONTH, "--out", str(self.out), "--workspace-id", "ws-1"], routes, env=env)
        self.assertEqual(code, 0, out)
        self.assertTrue(all(c["method"] == "GET" for c in transport.calls))
        usage_calls = [c for c in transport.calls if c["path"] == "/v1/admin/usage"]
        self.assertEqual(usage_calls[-1]["query"], {"month": "11", "year": "2026", "workspace_id": "ws-1"})
        text = self.out.read_text()
        for secret in (API_KEY, ADMIN_KEY, "SYNTHETIC-KEY-"):
            self.assertNotIn(secret, text)
            self.assertNotIn(secret, out)

    def test_failed_workspace_read_marks_capture_incomplete(self):
        routes = {
            "/v1/models": MODELS,
            "/v1/admin/usage": USAGE,
            ("/v1/admin/usage", "ws-bad"): (403, {}, {"detail": "no"}),
            "/v1/admin/spend-limit": (200, {}, {}),
        }
        env = {"MISTRAL_ADMIN_API_KEY": ADMIN_KEY}
        code, out, _ = run([*MONTH, "--out", str(self.out), "--workspace-id", "ws-bad"], routes, env=env)
        self.assertEqual(code, 0, out)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["context"]["collection_complete"])
        self.assertNotIn("ws-bad", receipt["admin_usage"]["workspaces"])

    def test_non_enterprise_fixture_capture_records_probe_only(self):
        code, out, _ = run([*MONTH, "--out", str(self.out)], fixtures=FIXTURES / "api-non-enterprise")
        self.assertEqual(code, 0, out)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["context"]["path"], "non_enterprise")
        self.assertIsNone(receipt["admin_usage"])

    def test_open_month_is_refused(self):
        code, out, _ = run(
            ["--month", "12", "--year", "2026", "--out", str(self.out)], fixtures=FIXTURES / "api-enterprise"
        )
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "month_not_closed")
        self.assertFalse(self.out.exists())

    def test_existing_output_needs_force(self):
        self.out.write_text("keep")
        code, out, _ = run([*MONTH, "--out", str(self.out)], fixtures=FIXTURES / "api-non-enterprise")
        self.assertEqual((code, json.loads(out)["error"]), (2, "output_exists"))
        self.assertEqual(self.out.read_text(), "keep")
        code, _, _ = run([*MONTH, "--out", str(self.out), "--force"], fixtures=FIXTURES / "api-non-enterprise")
        self.assertEqual(code, 0)

    def test_workspace_id_with_query_characters_is_refused(self):
        code, out, _ = run(
            [*MONTH, "--out", str(self.out), "--workspace-id", "a&month=1"], fixtures=FIXTURES / "api-enterprise"
        )
        self.assertEqual((code, json.loads(out)["error"]), (2, "invalid_workspace_id"))

    def test_free_mode_capture_stops_with_no_api_budget(self):
        code, out, _ = run([*MONTH, "--out", str(self.out)], fixtures=FIXTURES / "api-free-mode")
        self.assertEqual((code, json.loads(out)["error"]), (2, "no_api_budget"))
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
