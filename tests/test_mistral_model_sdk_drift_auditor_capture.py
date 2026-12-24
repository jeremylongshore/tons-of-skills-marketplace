"""Offline tests for the drift auditor's probe and GET /v1/models capture.

A fake transport or saved captures stand in for Mistral; no network, no real key.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-model-sdk-drift-auditor"
SCRIPTS = SKILL / "scripts"
CAPTURES = SKILL / "fixtures/drift/captures"
KEY = "SYNTHETIC-KEY-drift-capture-canary-0001"

sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("drift_capture_models", SCRIPTS / "capture_models.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)


class FakeTransport:
    def __init__(self, status=200, body=None, headers=None):
        self.status = status
        self.body = body if body is not None else json.loads((CAPTURES / "v1__models.json").read_text())
        self.headers = headers or {}
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        return self.status, dict(self.headers), json.dumps(self.body).encode()


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def run_main(self, argv, env=None, transport=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = capture.main(argv, env=env, transport=transport)
        return code, out.getvalue()

    def test_probe_without_key_names_the_missing_piece_and_sends_nothing(self):
        transport = FakeTransport()
        code, stdout = self.run_main(["--probe-only"], env={}, transport=transport)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["probe"], "missing_api_key")
        self.assertEqual(transport.requests, [])

    def test_probe_invalid_key_and_no_budget(self):
        for status, body, expected in (
            (401, {"detail": "Invalid API Key"}, "invalid_api_key"),
            (
                402,
                {"message": "You need a subscription", "type": "billing_no_api_budget_configured", "code": "2314"},
                "no_api_budget",
            ),
            (
                403,
                {"message": "inactive", "type": "billing_organization_inactive", "code": "2305"},
                "organization_inactive",
            ),
        ):
            transport = FakeTransport(status, body)
            code, stdout = self.run_main(["--probe-only"], env={"MISTRAL_API_KEY": KEY}, transport=transport)
            self.assertEqual(code, 2, expected)
            self.assertEqual(json.loads(stdout)["probe"], expected)
            self.assertNotIn(KEY, stdout)

    def test_probe_ok_records_rate_limit_state(self):
        transport = FakeTransport(headers={"x-ratelimit-remaining-req-minute": "59"})
        code, stdout = self.run_main(["--probe-only"], env={"MISTRAL_API_KEY": KEY}, transport=transport)
        self.assertEqual(code, 0)
        result = json.loads(stdout)
        self.assertEqual(result["probe"], "ok")
        self.assertEqual(result["standard"]["rate_limit"]["state"], "observed")
        self.assertEqual(result["standard"]["model_count"], 6)

    def test_capture_writes_private_receipt_with_get_only_and_no_key(self):
        transport = FakeTransport()
        out = self.tmp / "models.json"
        code, stdout = self.run_main(["--out", str(out)], env={"MISTRAL_API_KEY": KEY}, transport=transport)
        self.assertEqual(code, 0, stdout)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        self.assertEqual({r.get_method() for r in transport.requests}, {"GET"})
        self.assertEqual({r.full_url for r in transport.requests}, {"https://api.mistral.ai/v1/models"})
        text = out.read_text()
        self.assertNotIn(KEY, text)
        self.assertNotIn(KEY, stdout)
        receipt = json.loads(text)
        self.assertEqual(receipt["receipt_kind"], "mistral-models")
        self.assertEqual(receipt["context"]["source_host"], "api.mistral.ai")
        self.assertTrue(receipt["context"]["collection_complete"])
        self.assertEqual(receipt["context"]["requests"][1]["rate_limit"]["state"], "no_rate_limit_headers_observed")
        self.assertEqual(json.loads(stdout)["models_with_deprecation"], 2)
        code, stdout = self.run_main(["--out", str(out)], env={"MISTRAL_API_KEY": KEY}, transport=FakeTransport())
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "output_exists"))

    def test_offline_fixtures_need_no_key(self):
        out = self.tmp / "models.json"
        code, stdout = self.run_main(["--fixtures", str(CAPTURES), "--out", str(out)], env={})
        self.assertEqual(code, 0, stdout)
        receipt = json.loads(out.read_text())
        self.assertTrue(receipt["context"]["offline"])
        self.assertEqual(len(receipt["response"]["data"]), 6)

    def test_bundled_client_refuses_non_get(self):
        import mistral_api

        client = mistral_api.Client.from_fixtures(CAPTURES)
        for method in ("POST", "DELETE", "PATCH", "PUT"):
            with self.assertRaises(mistral_api.MistralApiError) as ctx:
                client.request(method, "/v1/models")
            self.assertEqual(ctx.exception.code, "method_not_allowed")

    def test_rejects_non_mistral_base_url(self):
        code, stdout = self.run_main(
            ["--probe-only"],
            env={"MISTRAL_API_KEY": KEY, "MISTRAL_BASE_URL": "https://evil.example"},
            transport=FakeTransport(),
        )
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "host_not_allowed"))


if __name__ == "__main__":
    unittest.main()
