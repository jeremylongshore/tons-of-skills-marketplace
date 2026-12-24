"""Offline tests for the prompt release guardian's read-only capture script."""

from __future__ import annotations

import contextlib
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

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/langfuse-pack/skills/langfuse-prompt-release-guardian"
SPEC = importlib.util.spec_from_file_location("langfuse_prompt_release_capture", SKILL / "scripts/capture-release.py")
CAPTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAPTURE)
INSPECT = SKILL / "scripts/inspect-release.py"

SECRET = "sk-lf-secret-canary"
PROMPT_TEXT = "Hello {{user}}, SECRET-PROMPT-BODY"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}
NAME = "support/reply"


def prompt(version, labels, text=PROMPT_TEXT):
    return {
        "name": NAME,
        "version": version,
        "type": "text",
        "labels": labels,
        "tags": ["support"],
        "prompt": text,
        "config": {"model": "synthetic-model"},
        "commitMessage": None,
        "resolutionGraph": None,
    }


class Router:
    """Fake transport answering by path and query, recording every request."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        url = urllib.parse.urlsplit(request.full_url)
        query = dict(urllib.parse.parse_qsl(url.query))
        for matcher, status, body in self.routes:
            if matcher(url.path, query):
                return status, {}, json.dumps(body).encode()
        return 404, {}, b'{"message":"not found"}'


def projects(path, query):
    return path == "/api/public/projects"


def index(path, query):
    return path == "/api/public/v3/prompts"


def by_label(label):
    return lambda path, query: path.startswith("/api/public/v2/prompts/") and query.get("label") == label


def by_version(version):
    return lambda path, query: path.startswith("/api/public/v2/prompts/") and query.get("version") == str(version)


def happy_routes():
    return [
        (projects, 200, {"data": [{"id": "proj-1", "name": "synthetic"}]}),
        (
            index,
            200,
            {
                "data": [{"name": NAME, "type": "text", "tags": [], "latestVersion": 3, "productionVersion": 2}],
                "meta": {"limit": 100},
            },
        ),
        (by_label("production"), 200, prompt(2, ["production"])),
        (by_version(3), 200, prompt(3, ["staging", "latest"], "Welcome {{user}}, SECRET-PROMPT-BODY")),
    ]


def run(argv, routes, env=None):
    transport = Router(routes)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = CAPTURE.main(argv, transport=transport, sleep=lambda s: None, env=env or ENV)
    return code, out.getvalue(), transport


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = os.path.join(self.tmp.name, "receipt.json")

    def tearDown(self):
        self.tmp.cleanup()

    def args(self, *extra):
        return [
            "--name",
            NAME,
            "--candidate-version",
            "3",
            "--out",
            self.out,
            "--runtime-variables",
            "user",
            "--runtime-placeholders",
            "",
            *extra,
        ]

    def test_capture_writes_receipt_with_get_only_requests(self):
        code, stdout, transport = run(self.args(), happy_routes())
        self.assertEqual(code, 0, stdout)
        self.assertEqual({r.get_method() for r in transport.requests}, {"GET"})
        self.assertEqual(urllib.parse.urlsplit(transport.requests[0].full_url).path, "/api/public/projects")
        self.assertIn("/api/public/v2/prompts/support%2Freply", transport.requests[2].full_url)
        receipt = json.loads(Path(self.out).read_text())
        self.assertEqual(receipt["current"]["request"], {"label": "production", "resolve": True})
        self.assertEqual(receipt["candidate"]["request"], {"version": 3, "resolve": True})
        self.assertEqual(receipt["policy"]["current_version"], 2)
        self.assertEqual(receipt["policy"]["project_id"], "proj-1")
        self.assertTrue(receipt["current"]["captured_at"].endswith("Z"))
        summary = json.loads(stdout)
        self.assertEqual(summary["direction"], "promotion")
        self.assertEqual(summary["production_version"], 2)
        self.assertNotIn("policy.runtime_variables", summary["still_to_supply"])

    def test_file_mode_is_0600(self):
        run(self.args(), happy_routes())
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_stdout_never_contains_prompt_text_or_secret(self):
        code, stdout, _ = run(self.args(), happy_routes())
        self.assertEqual(code, 0)
        self.assertNotIn("SECRET-PROMPT-BODY", stdout)
        self.assertNotIn(SECRET, stdout)
        self.assertNotIn(SECRET, Path(self.out).read_text())

    def test_overwrite_is_refused_before_any_request(self):
        Path(self.out).write_text("{}")
        code, stdout, transport = run(self.args(), happy_routes())
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "output-exists")
        self.assertEqual(transport.requests, [])
        self.assertEqual(Path(self.out).read_text(), "{}")
        code, _, _ = run(self.args("--force"), happy_routes())
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_probe_failure_stops_before_prompt_reads(self):
        routes = [(projects, 401, {"message": "bad key"})]
        code, stdout, transport = run(self.args(), routes)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "unauthorized")
        self.assertEqual(len(transport.requests), 1)
        self.assertFalse(os.path.exists(self.out))
        self.assertNotIn(SECRET, stdout)

    def test_probe_only(self):
        code, stdout, transport = run(["--probe-only"], happy_routes())
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout)["status"], "probe-ok")
        self.assertEqual(len(transport.requests), 1)

    def test_prompt_not_found(self):
        routes = happy_routes()
        routes[1] = (index, 200, {"data": [], "meta": {"limit": 100}})
        code, stdout, _ = run(self.args(), routes)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "prompt-not-found")
        self.assertFalse(os.path.exists(self.out))

    def test_missing_label_is_not_replaced_by_another_label(self):
        all_routes = happy_routes()
        routes = [all_routes[0], all_routes[1], all_routes[3]]
        code, stdout, transport = run(self.args(), routes)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "label-not-found")
        self.assertFalse(any("label=latest" in r.full_url for r in transport.requests))

    def test_missing_candidate_version(self):
        routes = happy_routes()[:3]
        code, stdout, _ = run(self.args(), routes)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "candidate-version-not-found")

    def test_latest_label_and_ambiguous_project_are_refused(self):
        code, stdout, transport = run(self.args("--label", "latest"), happy_routes())
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "label-not-a-release-target"))
        self.assertEqual(transport.requests, [])
        routes = happy_routes()
        routes[0] = (projects, 200, {"data": [{"id": "a", "name": "a"}, {"id": "b", "name": "b"}]})
        code, stdout, _ = run(self.args(), routes)
        self.assertEqual((code, json.loads(stdout)["error"]), (2, "project-ambiguous"))

    def test_captured_receipt_feeds_inspect_release_end_to_end(self):
        code, _, _ = run(self.args(), happy_routes())
        self.assertEqual(code, 0)
        prep = subprocess.run(
            [sys.executable, str(INSPECT), "--fingerprints", self.out], capture_output=True, text=True
        )
        self.assertEqual(prep.returncode, 1, prep.stderr)
        hashes = json.loads(prep.stdout)
        self.assertEqual(hashes["status"], "unreviewed-fingerprints")
        receipt = json.loads(Path(self.out).read_text())
        receipt["policy"].update(
            review_ref="synthetic-review",
            current_sha256=hashes["current_sha256"],
            candidate_sha256=hashes["candidate_sha256"],
        )
        reviewed = os.path.join(self.tmp.name, "reviewed.json")
        Path(reviewed).write_text(json.dumps(receipt))
        result = subprocess.run([sys.executable, str(INSPECT), reviewed], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["proposal"]), ("reviewable-proposal", "promotion"))
        self.assertNotIn("SECRET-PROMPT-BODY", result.stdout)


if __name__ == "__main__":
    unittest.main()
