"""Offline tests for mistral-batch-file-reconciler's capture script (fake transport, no network).

Covers the probe's named stops, GET-only and allowlisted reads, bounded paging, the private
receipt, and that no key reaches any output. All data is SYNTHETIC.
"""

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

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-batch-file-reconciler"
SPEC = importlib.util.spec_from_file_location(
    "mistral_reconciler_capture_state_cap", SKILL / "scripts/capture_state.py"
)
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)

SECRET = "SYNTHETIC-KEY-reconciler-canary-0001"
ENV = {"MISTRAL_API_KEY": SECRET}
NOW = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone.utc)
MODELS = (200, {"x-ratelimit-remaining-req-minute": "59"}, {"object": "list", "data": [{"id": "mistral-small-latest"}]})


def jobs_page(ids, total=None, **extra):
    data = [
        {"id": i, "status": "SUCCESS", "created_at": 1797000000, "input_files": [], "failed_requests": 0, **extra}
        for i in ids
    ]
    body = {"object": "list", "data": data}
    if total is not None:
        body["total"] = total
    return (200, {}, body)


def files_page(ids):
    return (
        200,
        {},
        {"object": "list", "data": [{"id": i, "purpose": "batch", "bytes": 1, "filename": f"name-{i}"} for i in ids]},
    )


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        status, headers, body = self.responses.pop(0)
        return status, headers, json.dumps(body).encode()


def run(argv, responses, env=ENV):
    transport = FakeTransport(responses)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = capture.run(argv, env=env, transport=transport, sleep=lambda s: None, now=lambda: NOW)
    return code, out.getvalue(), transport


class ProbeTests(unittest.TestCase):
    def test_missing_key_stops_before_any_request(self):
        code, out, transport = run(["--probe-only"], [], env={})
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["probe"]["standard"]["state"], "missing_api_key")
        self.assertEqual(transport.requests, [])

    def test_invalid_key(self):
        code, out, _ = run(["--probe-only"], [(401, {}, {"detail": "Invalid API Key"})])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["probe"]["standard"]["state"], "invalid_api_key")

    def test_no_api_budget(self):
        body = {"object": "error", "message": "No API budget", "type": "invalid_request", "code": "2314"}
        code, out, _ = run(["--probe-only"], [(402, {}, body)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["probe"]["standard"]["state"], "no_api_budget")

    def test_probe_ok_records_rate_limit_headers(self):
        code, out, transport = run(["--probe-only"], [MODELS])
        self.assertEqual(code, 0)
        probe = json.loads(out)["probe"]
        self.assertEqual(probe["standard"]["rate_limit"]["state"], "observed")
        self.assertEqual(transport.requests[0].get_header("Authorization"), "Bearer " + SECRET)
        self.assertNotIn(SECRET, out)

    def test_capture_stops_when_probe_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "r.json"
            code, out, transport = run(["--out", str(out_path)], [(401, {}, {"detail": "Invalid API Key"})])
            self.assertEqual(code, 2)
            self.assertFalse(out_path.exists())
            self.assertEqual(len(transport.requests), 1)


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_get_only_allowlisted_reads_and_private_receipt(self):
        responses = [
            MODELS,
            jobs_page(["j1"], total=1, status="RUNNING"),
            files_page(["f1"]),
            (200, {}, {"id": "j1", "status": "RUNNING", "timeout_hours": 48}),
        ]
        code, out, transport = run(["--out", str(self.out)], responses)
        self.assertEqual(code, 0, out)
        paths = []
        for request in transport.requests:
            self.assertEqual(request.get_method(), "GET")
            parts = urllib.parse.urlsplit(request.full_url)
            self.assertEqual(parts.hostname, "api.mistral.ai")
            paths.append(parts.path)
        self.assertEqual(paths, ["/v1/models", "/v1/batch/jobs", "/v1/files", "/v1/batch/jobs/j1"])
        self.assertFalse(any(p.endswith("/content") for p in paths))
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["sections"]["job_details"]["items"]["j1"]["timeout_hours"], 48)
        self.assertEqual(receipt["window"]["as_of"], "2026-12-15T12:00:00Z")
        self.assertEqual(receipt["window"]["as_of_source"], "collection_finished_at")
        self.assertEqual(len(receipt["requests"]), 3)
        for text in (out, self.out.read_text()):
            self.assertNotIn(SECRET, text)
            self.assertNotIn("name-f1", text)

    def test_page_budget_marks_capture_incomplete(self):
        responses = [MODELS, jobs_page(["j1", "j2"]), files_page(["f1"])]
        code, out, _ = run(
            ["--out", str(self.out), "--max-pages", "1", "--page-size", "2", "--no-job-details"], responses
        )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "captured_incomplete")
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["collection_complete"])
        self.assertFalse(receipt["sections"]["batch_jobs"]["complete"])

    def test_walks_multiple_pages(self):
        responses = [MODELS, jobs_page(["j1", "j2"]), jobs_page(["j3"]), files_page([])]
        code, _, transport = run(["--out", str(self.out), "--page-size", "2"], responses)
        self.assertEqual(code, 0)
        queries = [
            dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.full_url).query)) for r in transport.requests[1:3]
        ]
        self.assertEqual([q["page"] for q in queries], ["0", "1"])
        self.assertEqual(len(json.loads(self.out.read_text())["sections"]["batch_jobs"]["items"]), 3)

    def test_short_page_below_reported_total_keeps_walking(self):
        # The server may cap page_size below the request: a short page with a larger total is not the end.
        responses = [MODELS, jobs_page(["j1"], total=3), jobs_page(["j2", "j3"], total=3), files_page([])]
        code, out, transport = run(["--out", str(self.out), "--page-size", "100", "--no-job-details"], responses)
        self.assertEqual(code, 0, out)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(len(receipt["sections"]["batch_jobs"]["items"]), 3)
        self.assertTrue(receipt["sections"]["batch_jobs"]["complete"])
        self.assertEqual(len(transport.requests), 4)

    def test_list_ending_short_of_reported_total_is_incomplete(self):
        responses = [MODELS, jobs_page(["j1"], total=250), jobs_page([], total=250), files_page([])]
        code, out, _ = run(["--out", str(self.out), "--no-job-details"], responses)
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(out)["status"], "captured_incomplete")
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["sections"]["batch_jobs"]["complete"])
        self.assertFalse(receipt["collection_complete"])

    def test_created_after_filter_is_sent_and_recorded(self):
        responses = [MODELS, jobs_page([]), files_page([])]
        code, _, transport = run(["--out", str(self.out), "--created-after", "2026-12-01T00:00:00Z"], responses)
        self.assertEqual(code, 0)
        self.assertIn("created_after=2026-12-01T00%3A00%3A00Z", transport.requests[1].full_url)
        self.assertEqual(json.loads(self.out.read_text())["filters"]["created_after"], "2026-12-01T00:00:00Z")

    def test_refuses_overwrite_and_bad_arguments_before_requests(self):
        self.out.write_text("{}")
        for argv in (
            ["--out", str(self.out)],
            ["--out", str(self.out) + "2", "--as-of", "2026-12-15T00:00:00Z"],
            ["--out", str(self.out) + "3", "--max-pages", "0"],
            [],
        ):
            code, out, transport = run(argv, [])
            self.assertEqual(code, 2, argv)
            self.assertIn("error", json.loads(out))
            self.assertEqual(transport.requests, [])

    def test_list_error_mid_capture_names_the_cause(self):
        body = {"message": "Rate limit exceeded", "type": "rate_limited", "code": "1300"}
        free = (429, {"x-ratelimit-limit-req-minute": "0"}, body)
        code, out, _ = run(["--out", str(self.out)], [MODELS, free])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "free_mode_no_api_budget")
        self.assertFalse(self.out.exists())

    def test_beta_failure_is_recorded_not_fatal(self):
        responses = [
            MODELS,
            jobs_page([]),
            files_page([]),
            (403, {}, {"message": "forbidden"}),
            (200, {}, {"data": [{"id": "lib1"}]}),
        ]
        code, _, _ = run(["--out", str(self.out), "--include-beta"], responses)
        self.assertEqual(code, 0)
        beta = json.loads(self.out.read_text())["sections"]["beta"]
        self.assertEqual(beta["conversations"]["state"], "forbidden")
        self.assertEqual(beta["libraries"]["count"], 1)

    def test_client_refuses_non_get_and_file_content(self):
        api = capture.api
        client = api.Client(api.Config.from_env(ENV), transport=FakeTransport([]))
        for method in ("POST", "DELETE"):
            with self.assertRaises(api.MistralApiError) as ctx:
                client.request(method, "/v1/batch/jobs")
            self.assertEqual(ctx.exception.code, "method_not_allowed")
        with self.assertRaises(api.MistralApiError) as ctx:
            client.get("/v1/files/f1/content")
        self.assertEqual(ctx.exception.code, "path_not_allowed")
        with self.assertRaises(api.MistralApiError):
            client.get("/v1/batch/jobs/j1/cancel")


if __name__ == "__main__":
    unittest.main()
