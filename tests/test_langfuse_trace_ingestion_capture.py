"""Offline tests for the trace ingestion medic's readback capture script.

A fake transport stands in for Langfuse; no network, credentials or SDK are used.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

SKILL = (
    Path(__file__).resolve().parents[1]
    / "plugins/saas-packs/langfuse-pack/skills/langfuse-trace-ingestion-medic"
)
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
SPEC = importlib.util.spec_from_file_location("ingestion_capture", SCRIPTS / "capture-readbacks.py")
CAPTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAPTURE)
API = sys.modules["langfuse_api"]

SECRET = "sk-lf-capture-canary"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}
TRACE = "a" * 32
ROOT_SPAN = "b" * 16
CHILD_SPAN = "c" * 16
PROJECT = "synthetic-project"
NOW = dt.datetime(2026, 10, 1, 12, 1, 0, tzinfo=dt.timezone.utc)
PROJECTS = {"data": [{"id": PROJECT, "name": "synthetic", "organization": {"id": "o"}}]}


def batch():
    return {
        "resourceSpans": [
            {
                "scopeSpans": [
                    {
                        "spans": [
                            {
                                "traceId": TRACE,
                                "spanId": ROOT_SPAN,
                                "name": "synthetic checkout",
                                "startTimeUnixNano": "1790856000000000000",
                                "endTimeUnixNano": "1790856001000000000",
                            },
                            {
                                "traceId": TRACE,
                                "spanId": CHILD_SPAN,
                                "parentSpanId": ROOT_SPAN,
                                "name": "synthetic llm call",
                                "startTimeUnixNano": "1790856000200000000",
                                "endTimeUnixNano": "1790856000800000000",
                            },
                        ]
                    }
                ]
            }
        ]
    }


def row(span_id, parent, start, end):
    return {
        "id": span_id,
        "traceId": TRACE,
        "projectId": PROJECT,
        "parentObservationId": parent,
        "startTime": start,
        "endTime": end,
        "type": "SPAN",
    }


ROOT_ROW = row(ROOT_SPAN, None, "2026-10-01T12:00:00.000Z", "2026-10-01T12:00:01.000Z")
CHILD_ROW = row(CHILD_SPAN, ROOT_SPAN, "2026-10-01T12:00:00.200Z", "2026-10-01T12:00:00.800Z")


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        status, body = self.responses.pop(0)
        return status, {}, json.dumps(body).encode()

    def queries(self):
        out = []
        for request in self.requests:
            parts = urllib.parse.urlsplit(request.full_url)
            out.append((parts.path, dict(urllib.parse.parse_qsl(parts.query))))
        return out


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.batch = self.dir / "batch.json"
        self.batch.write_text(json.dumps(batch()))
        self.out = self.dir / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_capture(self, responses, *extra, env=None):
        transport = FakeTransport(responses)
        argv = [str(self.batch), "--out", str(self.out), "--export-finished-at", "2026-10-01T12:00:02Z", *extra]
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = CAPTURE.run(
                argv,
                env=env or ENV,
                client_factory=lambda config: API.Client(config, transport=transport, sleep=lambda s: None),
                now=lambda: NOW,
            )
        return code, stdout.getvalue(), transport

    def test_capture_writes_contract_receipt_with_only_allowed_params(self):
        code, output, transport = self.run_capture(
            [(200, PROJECTS), (200, {"data": [ROOT_ROW, CHILD_ROW], "meta": {}})]
        )
        self.assertEqual(code, 0, output)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["receipt_kind"], "otlp-v2-readback")
        self.assertEqual(receipt["context"]["project_id"], PROJECT)
        self.assertEqual(receipt["context"]["export_finished_at"], "2026-10-01T12:00:02.000Z")
        self.assertEqual(receipt["context"]["readback_finished_at"], "2026-10-01T12:01:00.000Z")
        self.assertTrue(receipt["context"]["capture_complete"])
        self.assertEqual(receipt["otlp_request"], batch())
        paths = transport.queries()
        self.assertEqual(paths[0][0], "/api/public/projects")
        path, params = paths[1]
        self.assertEqual(path, "/api/public/v2/observations")
        self.assertEqual(set(params), {"traceId", "fields", "fromStartTime", "toStartTime", "limit"})
        self.assertEqual(params["fields"], "core,basic,time")
        self.assertEqual(params["fromStartTime"], "2026-10-01T11:59:00.000Z")
        self.assertEqual(params["toStartTime"], "2026-10-01T12:01:00.000Z")
        self.assertTrue(all(r.get_method() == "GET" for r in transport.requests))
        summary = json.loads(output)
        self.assertEqual(summary["status"], "captured")
        self.assertEqual(summary["pages"], 1)
        self.assertNotIn(SECRET, output + self.out.read_text())

    def test_receipt_file_is_private(self):
        self.run_capture([(200, PROJECTS), (200, {"data": [], "meta": {}})])
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_force_replacement_stays_private(self):
        self.out.write_text("old")
        os.chmod(self.out, 0o644)
        code, _, _ = self.run_capture([(200, PROJECTS), (200, {"data": [], "meta": {}})], "--force")
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        self.assertIn("otlp-v2-readback", self.out.read_text())

    def test_existing_output_is_refused_before_any_request(self):
        self.out.write_text("keep me")
        code, output, transport = self.run_capture([])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output)["error"], "output-exists")
        self.assertEqual(self.out.read_text(), "keep me")
        self.assertEqual(transport.requests, [])

    def test_probe_failure_stops_before_observations(self):
        for status, expected in ((401, "unauthorized"), (403, "forbidden"), (404, "not-found")):
            with self.subTest(status=status):
                code, output, transport = self.run_capture([(status, {"message": "private"})])
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(output)["error"], expected)
                self.assertEqual(len(transport.requests), 1)
                self.assertFalse(self.out.exists())
                self.assertNotIn(SECRET, output)

    def test_missing_credentials_name_the_variable_and_send_nothing(self):
        env = {"LANGFUSE_BASE_URL": "https://cloud.langfuse.com"}
        code, output, transport = self.run_capture([], env=env)
        self.assertEqual(code, 2)
        error = json.loads(output)
        self.assertEqual(error["error"], "missing-configuration")
        self.assertIn("LANGFUSE_SECRET_KEY", error["hint"])
        self.assertEqual(transport.requests, [])

    def test_ambiguous_project_is_held(self):
        two = {"data": [{"id": "p1"}, {"id": "p2"}]}
        code, output, _ = self.run_capture([(200, two)])
        self.assertEqual((code, json.loads(output)["error"]), (2, "ambiguous-project"))
        code, output, _ = self.run_capture([(200, two)], env=dict(ENV, LANGFUSE_PROJECT_ID="p3"))
        self.assertEqual((code, json.loads(output)["error"]), (2, "project-not-visible"))

    def test_truncated_cursor_walk_marks_capture_incomplete(self):
        code, output, transport = self.run_capture(
            [(200, PROJECTS), (200, {"data": [ROOT_ROW], "meta": {"cursor": "next-page"}})], "--max-pages", "1"
        )
        self.assertEqual(code, 0)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["context"]["capture_complete"])
        self.assertFalse(json.loads(output)["capture_complete"])
        self.assertEqual(len(transport.requests), 2)

    def test_cursor_walk_follows_meta_cursor(self):
        code, _, transport = self.run_capture(
            [
                (200, PROJECTS),
                (200, {"data": [ROOT_ROW], "meta": {"cursor": "next-page"}}),
                (200, {"data": [CHILD_ROW], "meta": {}}),
            ],
            "--limit",
            "1",
        )
        self.assertEqual(code, 0)
        self.assertEqual(transport.queries()[2][1]["cursor"], "next-page")
        self.assertTrue(json.loads(self.out.read_text())["context"]["capture_complete"])

    def test_probe_only_needs_no_batch(self):
        transport = FakeTransport([(200, PROJECTS)])
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = CAPTURE.run(
                ["--probe-only"],
                env=ENV,
                client_factory=lambda config: API.Client(config, transport=transport, sleep=lambda s: None),
            )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue()), {"status": "probe-ok", "auth": "basic", "projects_visible": 1})

    def test_invalid_batch_is_held_before_network(self):
        for content in ("not json", json.dumps({"resourceSpans": [{"scopeSpans": [{"spans": [{"traceId": "xyz"}]}]}]})):
            with self.subTest(content=content[:10]):
                self.batch.write_text(content)
                code, output, transport = self.run_capture([])
                self.assertEqual((code, json.loads(output)["error"]), (2, "invalid-otlp-batch"))
                self.assertEqual(transport.requests, [])

    def test_future_span_start_is_refused(self):
        data = batch()
        data["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["startTimeUnixNano"] = "1890000000000000000"
        self.batch.write_text(json.dumps(data))
        code, output, _ = self.run_capture([(200, PROJECTS)])
        self.assertEqual((code, json.loads(output)["error"]), (2, "span-start-in-future"))

    def test_end_to_end_capture_feeds_the_analyzer(self):
        http = self.dir / "export-http.json"
        http.write_text(json.dumps({"status": 200, "response": {}}))
        code, _, _ = self.run_capture(
            [(200, PROJECTS), (200, {"data": [ROOT_ROW, CHILD_ROW], "meta": {}})], "--export-http", str(http)
        )
        self.assertEqual(code, 0)
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "inspect-ingestion.py"), str(self.out)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "observed-supplied-batch")
        self.assertEqual((report["expected_spans"], report["matched_span_ids"]), (2, 2))

    def test_end_to_end_missing_child_needs_investigation(self):
        code, _, _ = self.run_capture([(200, PROJECTS), (200, {"data": [ROOT_ROW], "meta": {"cursor": None}})])
        self.assertEqual(code, 0)
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "inspect-ingestion.py"), str(self.out)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(
            report["findings"], {"expected-span-not-observed": 1, "export-response-unavailable": 1}
        )

    def test_cli_entrypoint_reports_missing_configuration(self):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("LANGFUSE_")}
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "capture-readbacks.py"), "--probe-only"],
            capture_output=True,
            text=True,
            env=clean,
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"], "missing-configuration")


if __name__ == "__main__":
    unittest.main()
