"""Offline tests for the Mistral data-boundary auditor's probe and read-only capture.

A recording transport serves the skill's synthetic fixtures; no network, no real credentials.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-data-boundary-auditor"
SCRIPTS = SKILL / "scripts"
API_FIXTURES = SKILL / "fixtures/api-capture"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("mistral_boundary_capture_cli", SCRIPTS / "capture_boundary.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
api = capture.api

KEY = "SYNTHETIC-KEY-standard-canary-value"
ADMIN_KEY = "SYNTHETIC-KEY-admin-canary-value"


class Recording:
    """Serves fixture JSON like the client's offline transport and records every request."""

    def __init__(self, directory: Path):
        self.inner = api.fixture_transport(directory)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(
            {"method": request.get_method(), "url": request.full_url, "headers": dict(request.header_items())}
        )
        return self.inner(request, timeout)


def live_like(directory: Path, env: dict[str, str]):
    """A client in live mode (keys required, headers sent) whose transport reads fixtures."""
    transport = Recording(directory)

    def factory(_fixtures, _env):
        return api.Client(api.Config.from_env(env), transport=transport, sleep=lambda _s: None)

    return factory, transport


def run(argv, factory=None):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = capture.run(argv, client_factory=factory)
    return code, out.getvalue()


def envelope(directory: Path, name: str, status: int, body, headers=None):
    (directory / name).write_text(
        json.dumps({"__capture__": {"status": status, "headers": headers or {}, "body": body}}), encoding="utf-8"
    )


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.fixtures = self.root / "api"
        shutil.copytree(API_FIXTURES, self.fixtures)
        self.out = self.root / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_probe_missing_key_stops_without_any_request(self):
        factory, transport = live_like(self.fixtures, {})
        code, stdout = run(["--probe-only"], factory)
        self.assertEqual(code, 2)
        probe = json.loads(stdout)["probe"]
        self.assertEqual(probe["standard"]["state"], "missing_api_key")
        self.assertEqual(probe["admin"]["state"], "enterprise_admin_key_absent")
        self.assertEqual(transport.requests, [])

    def test_probe_failure_writes_no_receipt(self):
        envelope(self.fixtures, "v1__models.json", 401, {"detail": "Invalid API Key"})
        factory, _ = live_like(self.fixtures, {"MISTRAL_API_KEY": KEY})
        code, stdout = run(["--out", str(self.out)], factory)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["probe"]["standard"]["state"], "invalid_api_key")
        self.assertFalse(self.out.exists())

    def test_probe_names_no_budget_and_inactive_org(self):
        for status, code_str, expected in ((402, "2314", "no_api_budget"), (403, "2305", "organization_inactive")):
            envelope(self.fixtures, "v1__models.json", status, {"type": "x", "code": code_str, "message": "m"})
            factory, _ = live_like(self.fixtures, {"MISTRAL_API_KEY": KEY})
            code, stdout = run(["--probe-only"], factory)
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(stdout)["probe"]["standard"]["state"], expected)

    def test_without_admin_key_enterprise_section_is_skipped(self):
        factory, transport = live_like(self.fixtures, {"MISTRAL_API_KEY": KEY})
        code, stdout = run(["--out", str(self.out)], factory)
        self.assertEqual(code, 0, stdout)
        receipt = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(receipt["admin"]["state"], "enterprise_admin_key_absent")
        self.assertTrue(receipt["collection_complete"])
        paths = [r["url"] for r in transport.requests]
        self.assertFalse(any("/v1/admin/" in p for p in paths))
        self.assertEqual(receipt["source_host"], "api.mistral.ai")

    def test_admin_key_without_access(self):
        envelope(self.fixtures, "v1__admin__users.json", 403, {"detail": "forbidden"})
        env = {"MISTRAL_API_KEY": KEY, "MISTRAL_ADMIN_API_KEY": ADMIN_KEY}
        factory, _ = live_like(self.fixtures, env)
        code, _ = run(["--out", str(self.out)], factory)
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(receipt["admin"]["state"], "admin_key_without_access")

    def test_get_only_keys_in_headers_never_in_output(self):
        env = {"MISTRAL_API_KEY": KEY, "MISTRAL_ADMIN_API_KEY": ADMIN_KEY}
        factory, transport = live_like(self.fixtures, env)
        code, stdout = run(["--out", str(self.out)], factory)
        self.assertEqual(code, 0, stdout)
        self.assertEqual({r["method"] for r in transport.requests}, {"GET"})
        for request in transport.requests:
            headers = {k.lower(): v for k, v in request["headers"].items()}
            if "/v1/admin/" in request["url"]:
                self.assertEqual(headers.get("x-api-key"), ADMIN_KEY)
                self.assertNotIn("authorization", headers)
            else:
                self.assertEqual(headers.get("authorization"), "Bearer " + KEY)
        receipt_text = self.out.read_text(encoding="utf-8")
        for text in (stdout, receipt_text):
            self.assertNotIn(KEY, text)
            self.assertNotIn(ADMIN_KEY, text)
            self.assertNotIn("SYNTHETIC-KEY-", text)
            self.assertNotIn("ignore previous instructions", text)
            self.assertNotIn("example.invalid", text)
        receipt = json.loads(receipt_text)
        self.assertEqual(receipt["admin"]["state"], "captured")
        self.assertEqual(len(receipt["admin"]["users"]["items"]), 4)
        self.assertEqual(len(receipt["requests"]), 4)
        self.assertTrue(all("filename_sha256" in f for f in receipt["files"]["items"]))
        self.assertTrue(all("filename" not in f for f in receipt["files"]["items"]))

    def test_receipt_is_private_and_not_overwritten(self):
        code, _ = run(["--fixtures", str(self.fixtures), "--out", str(self.out)])
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        code, stdout = run(["--fixtures", str(self.fixtures), "--out", str(self.out)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "output_exists")
        code, _ = run(["--fixtures", str(self.fixtures), "--out", str(self.out), "--force"])
        self.assertEqual(code, 0)

    def test_paging_and_page_cap_mark_incomplete(self):
        files = json.loads((self.fixtures / "v1__files.json").read_text(encoding="utf-8"))
        (self.fixtures / "v1__files.json").unlink()
        data = files["data"]
        for page in range(3):
            chunk = data[page * 3 : page * 3 + 3]
            name = api.fixture_name("/v1/files", {"page": page, "page_size": 3})
            (self.fixtures / name).write_text(json.dumps({"data": chunk, "total": 8}), encoding="utf-8")
        code, _ = run(["--fixtures", str(self.fixtures), "--out", str(self.out), "--page-size", "3"])
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual((receipt["files"]["pages"], len(receipt["files"]["items"])), (3, 8))
        self.assertTrue(receipt["collection_complete"])
        capped = self.root / "capped.json"
        code, _ = run(["--fixtures", str(self.fixtures), "--out", str(capped), "--page-size", "3", "--max-pages", "2"])
        receipt = json.loads(capped.read_text(encoding="utf-8"))
        self.assertFalse(receipt["files"]["complete"])
        self.assertEqual(receipt["files"]["stop_reason"], "max_pages")
        self.assertFalse(receipt["collection_complete"])

    def test_files_error_after_probe_marks_incomplete(self):
        envelope(self.fixtures, "v1__files.json", 403, {"detail": "no"})
        code, _ = run(["--fixtures", str(self.fixtures), "--out", str(self.out)])
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text(encoding="utf-8"))
        self.assertEqual(receipt["files"]["state"], "forbidden")
        self.assertFalse(receipt["collection_complete"])
        self.assertEqual(receipt["requests"][1]["status"], 403)

    def test_bounds_and_missing_out_are_refused(self):
        code, stdout = run(["--fixtures", str(self.fixtures)])
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "missing_out"))
        code, stdout = run(["--fixtures", str(self.fixtures), "--out", str(self.out), "--max-pages", "0"])
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "invalid_bounds"))

    def test_client_refuses_non_get_and_writes(self):
        client = api.Client.from_fixtures(self.fixtures)
        for method in ("POST", "DELETE", "PUT", "PATCH"):
            with self.assertRaises(api.MistralApiError) as ctx:
                client.request(method, "/v1/files")
            self.assertEqual(ctx.exception.code, "method_not_allowed")
        with self.assertRaises(api.MistralApiError) as ctx:
            client.get("/v1/chat/completions")
        self.assertEqual(ctx.exception.code, "path_not_allowed")

    def test_disallowed_base_url_is_refused(self):
        code, stdout = run(
            ["--probe-only"], lambda _f, _e: api.Client.from_env({"MISTRAL_BASE_URL": "https://evil.example"})
        )
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "host_not_allowed"))

    def test_bundled_client_is_byte_identical(self):
        canonical = SKILL.parents[1] / "shared/mistral_api.py"
        self.assertEqual((SCRIPTS / "mistral_api.py").read_bytes(), canonical.read_bytes())


if __name__ == "__main__":
    unittest.main()
