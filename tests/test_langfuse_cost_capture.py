"""Offline tests for the Langfuse cost-forensics capture script (fake transport, no network)."""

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

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/langfuse-pack/skills/langfuse-cost-forensics"
CAPTURE = SKILL / "scripts/capture-costs.py"
INSPECT = SKILL / "scripts/inspect-costs.py"
SPEC = importlib.util.spec_from_file_location("langfuse_cost_capture", CAPTURE)
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)

SECRET = "sk-lf-secret-canary"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}
NOW = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone.utc)
WINDOW = ["--from", "2026-12-01T00:00:00Z", "--to", "2026-12-02T00:00:00Z"]
PROJECTS = (200, {}, {"data": [{"id": "proj-1", "name": "synthetic", "organization": {}}]})


def observation(obs_id, cost, start="2026-12-01T10:00:00Z"):
    return {
        "id": obs_id,
        "traceId": "trace-1",
        "projectId": "proj-1",
        "type": "GENERATION",
        "startTime": start,
        "endTime": start.replace(":00Z", ":02Z"),
        "model": "synthetic-model",
        "totalCost": cost,
        "usageDetails": {"input": 100, "output": 20, "total": 120},
    }


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.urls = []

    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        assert request.get_method() == "GET"
        status, headers, body = self.responses.pop(0)
        return status, headers, json.dumps(body).encode()


class Clock:
    def __init__(self):
        self.ticks = 0

    def __call__(self):
        self.ticks += 1
        return NOW + dt.timedelta(seconds=self.ticks)


def run(argv, responses, env=None):
    transport = FakeTransport(responses)
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        code = capture.main(argv, env=env or ENV, transport=transport, sleep=lambda s: None, clock=Clock())
    return code, stdout.getvalue(), transport


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "receipt.json"

    def tearDown(self):
        self.tmp.cleanup()

    def two_pages(self):
        return [
            PROJECTS,
            (200, {}, {"data": [observation("obs-1", 0.25)], "meta": {"cursor": "c-2"}}),
            (200, {}, {"data": [observation("obs-2", 0.5, "2026-12-01T11:00:00Z")], "meta": {}}),
        ]

    def test_capture_writes_contract_receipt_with_probe_first(self):
        code, stdout, transport = run([*WINDOW, "--out", str(self.out), "--environment", "production"],
                                      self.two_pages())
        self.assertEqual(code, 0, stdout)
        self.assertTrue(transport.urls[0].endswith("/api/public/projects"))
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(transport.urls[1]).query)
        self.assertEqual(query["fields"], ["core,basic,model,usage"])
        self.assertEqual(query["environment"], ["production"])
        self.assertIn("cursor=c-2", transport.urls[2])
        self.assertTrue(all("/api/public/traces" not in url and "/metrics" not in url for url in transport.urls))
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["receipt_kind"], "observations-v2")
        context = receipt["context"]
        self.assertEqual(context["project_id"], "proj-1")
        self.assertTrue(context["collection_complete"])
        self.assertEqual(context["from_start_time"], "2026-12-01T00:00:00.000Z")
        self.assertLess(context["collection_started_at"], context["collection_finished_at"])
        self.assertEqual([p["request"].get("cursor") for p in receipt["pages"]], [None, "c-2"])
        summary = json.loads(stdout)
        self.assertEqual((summary["status"], summary["rows"], summary["pages"]), ("captured", 2, 2))
        self.assertNotIn(SECRET, stdout + self.out.read_text())
        self.assertNotIn("c-2", stdout)

    def test_output_file_is_private(self):
        run([*WINDOW, "--out", str(self.out)], self.two_pages())
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_refuses_to_overwrite_without_force(self):
        self.out.write_text("keep me")
        code, stdout, transport = run([*WINDOW, "--out", str(self.out)], self.two_pages())
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "output-exists")
        self.assertEqual(self.out.read_text(), "keep me")
        self.assertEqual(transport.urls, [])
        code, _, _ = run([*WINDOW, "--out", str(self.out), "--force"], self.two_pages())
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_probe_failure_stops_before_any_observation_read(self):
        for status, code_name in ((401, "unauthorized"), (403, "forbidden"), (404, "not-found")):
            with self.subTest(status=status):
                code, stdout, transport = run([*WINDOW, "--out", str(self.out)], [(status, {}, {"message": "x"})])
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(stdout)["error"], code_name)
                self.assertEqual(len(transport.urls), 1)
                self.assertFalse(self.out.exists())
                self.assertNotIn(SECRET, stdout)

    def test_missing_credentials_named_without_network(self):
        code, stdout, transport = run([*WINDOW, "--out", str(self.out)], [], env={"LANGFUSE_BASE_URL": "https://x.io"})
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "missing-configuration")
        self.assertEqual(transport.urls, [])

    def test_probe_only(self):
        code, stdout, transport = run(["--probe-only"], [PROJECTS])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout), {"auth": "basic", "probe": "ok", "project_id": "proj-1",
                                              "projects_visible": 1})
        self.assertEqual(len(transport.urls), 1)

    def test_ambiguous_or_wrong_project_is_refused(self):
        two = (200, {}, {"data": [{"id": "a"}, {"id": "b"}]})
        code, stdout, _ = run(["--probe-only"], [two])
        self.assertEqual(json.loads(stdout)["error"], "ambiguous-project")
        code, stdout, _ = run(["--probe-only"], [PROJECTS], env=dict(ENV, LANGFUSE_PROJECT_ID="other"))
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "project-not-visible"))

    def test_bad_windows_are_rejected_before_network(self):
        cases = {
            "open-window": ["--from", "2026-12-01T00:00:00Z"],
            "invalid-window": ["--from", "2026-12-01T00:00:00", "--to", "2026-12-02T00:00:00Z"],
            "future-window": ["--from", "2026-12-15T00:00:00Z", "--to", "2026-12-16T00:00:00Z"],
        }
        cases_reversed = ["--from", "2026-12-02T00:00:00Z", "--to", "2026-12-01T00:00:00Z"]
        cases_long = ["--from", "2025-01-01T00:00:00Z", "--to", "2026-12-01T00:00:00Z"]
        for expected, window in [*cases.items(), ("invalid-window", cases_reversed), ("invalid-window", cases_long)]:
            with self.subTest(window=window):
                code, stdout, transport = run([*window, "--out", str(self.out)], [])
                self.assertEqual(code, 2)
                self.assertEqual(json.loads(stdout)["error"], expected)
                self.assertEqual(transport.urls, [])

    def test_page_budget_is_bounded_by_analyzer_limits(self):
        for extra in (["--limit", "1001"], ["--max-pages", "101"], ["--limit", "1000", "--max-pages", "11"]):
            with self.subTest(extra=extra):
                code, _, transport = run([*WINDOW, "--out", str(self.out), *extra], [])
                self.assertEqual(code, 2)
                self.assertEqual(transport.urls, [])

    def test_max_pages_truncation_marks_capture_incomplete(self):
        code, stdout, transport = run([*WINDOW, "--out", str(self.out), "--max-pages", "1"], self.two_pages())
        self.assertEqual(code, 0)
        self.assertEqual(len(transport.urls), 2)
        receipt = json.loads(self.out.read_text())
        self.assertFalse(receipt["context"]["collection_complete"])
        self.assertTrue(receipt["capture"]["truncated_by_max_pages"])
        self.assertEqual(json.loads(stdout)["status"], "captured-incomplete")

    def test_rate_limit_is_retried_then_capture_continues(self):
        responses = self.two_pages()
        responses.insert(1, (429, {"retry-after": "1"}, {}))
        code, _, _ = run([*WINDOW, "--out", str(self.out)], responses)
        self.assertEqual(code, 0)

    def test_end_to_end_receipt_feeds_the_analyzer(self):
        run([*WINDOW, "--out", str(self.out)], self.two_pages())
        result = subprocess.run([sys.executable, str(INSPECT), str(self.out)], capture_output=True, text=True,
                                timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "reviewable-retrieved-set")
        self.assertEqual(report["retrieved_set_recorded_cost_usd"], "0.75")

        truncated = Path(self.tmp.name) / "truncated.json"
        run([*WINDOW, "--out", str(truncated), "--max-pages", "1"], self.two_pages())
        result = subprocess.run([sys.executable, str(INSPECT), str(truncated)], capture_output=True, text=True,
                                timeout=10)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["known_rows_recorded_cost_usd"], "0.25")
        self.assertIsNone(report["retrieved_set_recorded_cost_usd"])
        codes = {row["code"] for row in report["findings"]}
        self.assertTrue({"collection-not-declared-complete", "next-page-not-retained"} <= codes)


if __name__ == "__main__":
    unittest.main()
