"""Offline tests for the data boundary auditor's read-only capture script.

A fake transport stands in for Langfuse; no network, no credentials. The end-to-end cases feed
the captured receipt into audit-boundary.py to prove the two scripts agree on the contract.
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

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/langfuse-pack/skills/langfuse-data-boundary-auditor"
CAPTURE = SKILL / "scripts/capture-boundary.py"
AUDIT = SKILL / "scripts/audit-boundary.py"
SPEC = importlib.util.spec_from_file_location("langfuse_capture_boundary", CAPTURE)
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)

SECRET = "sk-lf-secret-canary"
CANARY = "CANARY-PAYLOAD-VALUE"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}
NOW = dt.datetime(2026, 12, 1, 12, 0, tzinfo=dt.timezone.utc)
WINDOW = ["--from", "2026-11-30T00:00:00Z", "--to", "2026-12-01T00:00:00Z"]
CORE_PATHS = ["/data/*/" + key for key in ("id", "traceId", "projectId", "startTime", "endTime", "type")]
CORE_PATHS += ["/data/*/parentObservationId", "/meta", "/meta/cursor"]
IO_PATHS = ["/data/*/input", "/data/*/output", "/data/*/metadata/team"]
COVERAGE = {
    key: "private-review-ref"
    for key in ("access_permissions", "dataset_items", "audit_logs", "external_copies", "retention_execution")
}


def observation(index):
    return {
        "id": f"obs-{index}",
        "traceId": f"trace-{index}",
        "projectId": "proj-1",
        "startTime": "2026-11-30T06:00:00Z",
        "endTime": "2026-11-30T06:00:01Z",
        "type": "GENERATION",
        "parentObservationId": None,
        "input": f"{CANARY} prompt {index}",
        "output": f"{CANARY} answer {index}",
        "metadata": {"team": CANARY},
    }


PROJECTS = {"data": [{"id": "proj-1", "name": "prod", "organization": {"id": "org"}, "retentionDays": 30}]}


class Router:
    """Answers /projects and a cursor chain of /v2/observations pages."""

    def __init__(self, pages=3, projects_status=200, projects=PROJECTS, terminal_meta=None):
        self.pages = pages
        self.projects_status = projects_status
        self.projects = projects
        self.terminal_meta = {} if terminal_meta is None else terminal_meta
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        url = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(url.query))
        if url.path == "/api/public/projects":
            return self.projects_status, {}, json.dumps(self.projects).encode()
        assert url.path == "/api/public/v2/observations", url.path
        index = int(query.get("cursor", "c0")[1:])
        meta = {"cursor": f"c{index + 1}"} if index + 1 < self.pages else dict(self.terminal_meta)
        return 200, {}, json.dumps({"data": [observation(index)], "meta": meta}).encode()

    def observation_calls(self):
        return [r for r in self.requests if "/v2/observations" in r.full_url]


class CaptureCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.out = self.dir / "receipt.json"
        self.policy_path = self.dir / "policy.json"
        self.write_policy(CORE_PATHS + IO_PATHS)
        self.coverage_path = self.dir / "coverage.json"
        self.coverage_path.write_text(json.dumps(COVERAGE))

    def tearDown(self):
        self.tmp.cleanup()

    def write_policy(self, paths, project="proj-1"):
        policy = {
            "project_id": project,
            "review_ref": "private-policy-review",
            "maximum_age_seconds": 3600,
            "maximum_retention_days": 30,
            "allowed_field_paths": paths,
        }
        self.policy_path.write_text(json.dumps(policy))

    def run_capture(self, extra=(), router=None, coverage=True):
        router = router or Router()
        argv = [*WINDOW, "--policy", str(self.policy_path), "--out", str(self.out), *extra]
        if coverage:
            argv += ["--coverage-reviews", str(self.coverage_path)]
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = capture.run(argv, env=ENV, transport=router, sleep=lambda s: None, now=lambda: NOW)
        return code, stdout.getvalue(), router

    def audit(self, *extra):
        return subprocess.run(
            [sys.executable, str(AUDIT), str(self.out), *extra], capture_output=True, text=True, check=False
        )


class CaptureTests(CaptureCase):
    def test_full_capture_writes_private_receipt_and_prints_no_payload(self):
        code, stdout, router = self.run_capture()
        self.assertEqual(code, 0)
        summary = json.loads(stdout)
        self.assertEqual(summary["status"], "captured")
        self.assertEqual((summary["page_count"], summary["observation_count"]), (3, 3))
        self.assertTrue(summary["collection_complete"])
        self.assertEqual(summary["stop_reason"], "cursor-exhausted")
        self.assertIn("RAW", summary["warning"])
        self.assertNotIn(CANARY, stdout)
        self.assertNotIn(SECRET, stdout)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        receipt = json.loads(self.out.read_text())
        self.assertEqual(receipt["context"]["captured_at"], "2026-12-01T12:00:00Z")
        self.assertEqual(receipt["project_lookup"], PROJECTS)
        self.assertNotIn("cursor", receipt["pages"][0]["request"])
        self.assertEqual(receipt["pages"][1]["request"]["cursor"], "c1")
        self.assertEqual(receipt["pages"][0]["request"]["fields"], "core,basic,io,metadata")
        self.assertNotIn(SECRET, self.out.read_text())
        for request in router.requests:
            self.assertEqual(request.get_method(), "GET")

    def test_probe_failure_stops_before_any_observation_read(self):
        router = Router(projects_status=401)
        code, stdout, _ = self.run_capture(router=router)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "unauthorized")
        self.assertEqual(router.observation_calls(), [])
        self.assertFalse(self.out.exists())
        self.assertNotIn(SECRET, stdout)

    def test_probe_only_reports_access_without_writing(self):
        stdout = io.StringIO()
        router = Router()
        with contextlib.redirect_stdout(stdout):
            code = capture.run(["--probe-only"], env=ENV, transport=router, now=lambda: NOW)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "probe-ok")
        self.assertEqual(router.observation_calls(), [])

    def test_page_cap_marks_capture_incomplete(self):
        code, stdout, router = self.run_capture(["--max-pages", "2"], router=Router(pages=5))
        self.assertEqual(code, 0)
        summary = json.loads(stdout)
        self.assertFalse(summary["collection_complete"])
        self.assertEqual(summary["stop_reason"], "max-pages")
        self.assertEqual(len(router.observation_calls()), 2)
        self.assertFalse(json.loads(self.out.read_text())["context"]["collection_complete"])

    def test_receipt_size_bound_drops_the_overflowing_page_and_marks_incomplete(self):
        original = capture.RECEIPT_LIMIT_BYTES
        receipt_without_pages = 4096 + 2000
        capture.RECEIPT_LIMIT_BYTES = receipt_without_pages + 1200
        try:
            code, stdout, _ = self.run_capture(["--max-pages", "5"], router=Router(pages=5))
        finally:
            capture.RECEIPT_LIMIT_BYTES = original
        self.assertEqual(code, 0, stdout)
        summary = json.loads(stdout)
        self.assertEqual(summary["stop_reason"], "receipt-bound")
        self.assertFalse(summary["collection_complete"])
        self.assertGreaterEqual(summary["page_count"], 1)

    def test_existing_output_is_refused_before_network_and_force_resets_mode(self):
        self.out.write_text("keep me")
        os.chmod(self.out, 0o700)
        code, stdout, router = self.run_capture()
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "output-exists")
        self.assertEqual(router.requests, [])
        self.assertEqual(self.out.read_text(), "keep me")
        code, _, _ = self.run_capture(["--force"])
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_invalid_local_inputs_fail_before_network(self):
        cases = (
            (["--from", "2026-11-30T00:00:00Z", "--to", "2026-12-02T00:00:00Z"], "invalid-window"),
            (["--from", "2026-11-30T00:00:00", "--to", "2026-12-01T00:00:00Z"], "invalid-window"),
            (["--from", "2026-08-01T00:00:00Z", "--to", "2026-12-01T00:00:00Z"], "invalid-window"),
            ([*WINDOW, "--fields", "basic,io"], "invalid-fields"),
            ([*WINDOW, "--limit", "5000"], "invalid-paging"),
        )
        for window, expected in cases:
            router = Router()
            argv = [*window, "--policy", str(self.policy_path), "--out", str(self.out)]
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = capture.run(argv, env=ENV, transport=router, now=lambda: NOW)
            self.assertEqual((code, json.loads(stdout.getvalue())["error"]), (2, expected))
            self.assertEqual(router.requests, [])

    def test_policy_for_another_project_or_multi_project_key_is_refused(self):
        self.write_policy(CORE_PATHS, project="other-project")
        code, stdout, _ = self.run_capture()
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "policy-project-mismatch"))
        self.write_policy(CORE_PATHS)
        two = {"data": PROJECTS["data"] + [{"id": "proj-2", "name": "x", "organization": {}}]}
        code, stdout, _ = self.run_capture(router=Router(projects=two))
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "ambiguous-project-lookup"))
        self.assertFalse(self.out.exists())


class CaptureToAuditTests(CaptureCase):
    def test_captured_receipt_matches_a_policy_that_approves_every_returned_field(self):
        self.assertEqual(self.run_capture()[0], 0)
        result = self.audit()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "matches-supplied-policy")
        self.assertEqual(report["observation_count"], 3)
        self.assertNotIn(CANARY, result.stdout)

    def test_unapproved_io_and_metadata_paths_become_findings(self):
        self.write_policy(CORE_PATHS)
        self.assertEqual(self.run_capture()[0], 0)
        result = self.audit()
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["findings"]["unapproved-payload-leaf"], 9)
        self.assertEqual(report["unapproved_path_count"], 3)
        self.assertNotIn(CANARY, result.stdout)

    def test_truncated_capture_and_missing_coverage_stay_findings(self):
        code, _, _ = self.run_capture(["--max-pages", "1"], router=Router(pages=3), coverage=False)
        self.assertEqual(code, 0)
        findings = json.loads(self.audit().stdout)["findings"]
        self.assertIn("cursor-not-exhausted", findings)
        self.assertIn("collection-declared-incomplete", findings)
        self.assertIn("dataset_items-review-unavailable", findings)

    def test_null_terminal_cursor_and_late_review_are_handled(self):
        self.assertEqual(self.run_capture(router=Router(pages=2, terminal_meta={"cursor": None}))[0], 0)
        result = self.audit("--reviewed-at", "2026-12-02T12:00:00Z")
        report = json.loads(result.stdout)
        self.assertEqual(report["findings"], {"stale-capture": 1})
        self.assertEqual(report["reviewed_at_source"], "command-line")
        self.assertEqual(self.audit("--reviewed-at", "now").returncode, 1)

    def test_missing_retention_field_is_reported_not_invented(self):
        projects = {"data": [{"id": "proj-1", "name": "prod", "organization": {}}]}
        code, stdout, _ = self.run_capture(router=Router(projects=projects))
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(stdout)["retention_field_present"])
        report = json.loads(self.audit().stdout)
        self.assertIn("configured-retention-not-established", report["findings"])
        self.assertIsNone(report["configured_retention_days"])


if __name__ == "__main__":
    unittest.main()
