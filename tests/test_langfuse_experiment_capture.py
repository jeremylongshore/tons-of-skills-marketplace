"""Offline tests for the experiment guardian's read-only capture script (fake transport, no network)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/saas-packs/langfuse-pack/skills/langfuse-experiment-guardian"
sys.path.insert(0, str(SKILL / "scripts"))
SPEC = importlib.util.spec_from_file_location("capture_experiments", SKILL / "scripts/capture-experiments.py")
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)
api = sys.modules["langfuse_api"]

SECRET = "sk-lf-secret-canary"
ENV = {
    "LANGFUSE_BASE_URL": "https://cloud.langfuse.com",
    "LANGFUSE_PUBLIC_KEY": "pk-lf-public",
    "LANGFUSE_SECRET_KEY": SECRET,
}
WINDOW_FROM = "2026-12-01T00:00:00Z"
PRIVATE_TEXT = "private customer prompt text"

DATASET = {
    "case-a": {"input": {"question": PRIVATE_TEXT, "n": 0.5}, "expectedOutput": "alpha", "metadata": {"tier": 1}},
    "case-b": {"input": {"question": "b"}, "expectedOutput": "beta", "metadata": None},
}


def item_row(experiment_id, case_id, *, level="DEFAULT", end="2026-12-02T00:00:05Z", trace=None):
    content = DATASET[case_id]
    return {
        "id": f"obs-{experiment_id}-{case_id}",
        "traceId": trace or f"trace-{experiment_id}-{case_id}",
        "startTime": "2026-12-02T00:00:00Z",
        "endTime": end,
        "level": level,
        "environment": "default",
        "experimentId": experiment_id,
        "experimentName": experiment_id + "-name",
        "experimentItemId": case_id,
        "experimentDatasetId": "ds-1",
        "experimentItemVersion": "2026-11-30T00:00:00Z",
        "input": content["input"],
        "output": "model output that must not be copied",
        "expectedOutput": content["expectedOutput"],
        "experimentItemMetadata": content["metadata"],
    }


def score(experiment_id, case_id, value, name="correctness", data_type="NUMERIC", kind="trace"):
    subject = {"kind": kind, "id": f"trace-{experiment_id}-{case_id}"}
    if kind == "observation":
        subject = {"kind": kind, "id": f"obs-{experiment_id}-{case_id}", "traceId": None}
    return {
        "id": f"s-{experiment_id}-{case_id}-{name}",
        "projectId": "proj-1",
        "name": name,
        "value": value,
        "dataType": data_type,
        "source": "EVAL",
        "comment": "evaluator comment that must not be copied",
        "subject": subject,
    }


class FakeLangfuse:
    """Routes GETs by path; serves cursor pages of the given page size."""

    def __init__(self, experiments, items, scores, page_size=100, probe_status=200, projects=None):
        self.experiments, self.items, self.scores = experiments, items, scores
        self.page_size, self.probe_status = page_size, probe_status
        self.projects = projects if projects is not None else [{"id": "proj-1", "name": "prod"}]
        self.requests = []

    def _page(self, rows, query):
        start = int(query.get("cursor", ["0"])[0])
        chunk = rows[start : start + self.page_size]
        meta = {"cursor": str(start + self.page_size)} if start + self.page_size < len(rows) else {}
        return {"data": chunk, "meta": meta}

    def __call__(self, request, timeout):
        assert request.get_method() == "GET"
        parsed = urllib.parse.urlsplit(request.full_url)
        query = urllib.parse.parse_qs(parsed.query)
        self.requests.append((parsed.path, query))
        if parsed.path == "/api/public/projects":
            if self.probe_status != 200:
                return self.probe_status, {}, b'{"message":"unauthorized"}'
            body = {"data": self.projects}
        elif parsed.path == "/api/public/experiments":
            assert "fromStartTime" in query
            rows = [
                e
                for e in self.experiments
                if ("id" not in query or e["id"] == query["id"][0])
                and ("name" not in query or e["name"] == query["name"][0])
            ]
            body = self._page(rows, query)
        elif parsed.path == "/api/public/experiment-items":
            assert "fromStartTime" in query
            rows = [r for r in self.items if r["experimentId"] == query["experimentId"][0]]
            body = self._page(rows, query)
        elif parsed.path == "/api/public/v3/scores":
            names = query["name"][0].split(",")
            rows = [
                s
                for s in self.scores
                if s["subject"]["id"].split("-")[1] == query["experimentId"][0] and s["name"] in names
            ]
            body = self._page(rows, query)
        else:
            return 404, {}, b"{}"
        return 200, {}, json.dumps(body).encode()


def experiments(item_count=2):
    return [
        {
            "id": "base",
            "name": "nightly-base",
            "description": None,
            "startTime": WINDOW_FROM,
            "endTime": WINDOW_FROM,
            "itemCount": item_count,
            "datasetId": "ds-1",
            "metadata": {},
        },
        {
            "id": "cand",
            "name": "nightly-cand",
            "description": None,
            "startTime": WINDOW_FROM,
            "endTime": WINDOW_FROM,
            "itemCount": item_count,
            "datasetId": "ds-1",
            "metadata": {"application_ref": "git-abc123"},
        },
    ]


def full_items():
    return [item_row(run, case) for run in ("base", "cand") for case in ("case-a", "case-b")]


def full_scores():
    return [score(run, case, 0.9) for run in ("base", "cand") for case in ("case-a", "case-b")]


def policy():
    return {
        "project_id": "proj-1",
        "dataset_id": "ds-1",
        "dataset_version": "ds-1@2026-11-30",
        "baseline_run_id": "base",
        "baseline_review_ref": "review-17",
        "mode": "all-required",
        "expected_cases": [
            {"case_id": cid, "content_sha256": capture.case_content_sha256(content), "critical": cid == "case-a"}
            for cid, content in DATASET.items()
        ],
        "evaluators": [
            {
                "name": "correctness",
                "version": "judge-v3",
                "minimum": 0,
                "maximum": 1,
                "threshold": 0.8,
                "direction": "higher",
            }
        ],
    }


def context():
    common = {"dataset_version": "ds-1@2026-11-30", "evaluator_versions": {"correctness": "judge-v3"}}
    return {"baseline": dict(common, application_ref="git-000aaa"), "candidate": dict(common)}


class CaptureTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "policy.json").write_text(json.dumps(policy()))
        (self.dir / "context.json").write_text(json.dumps(context()))
        self.out = self.dir / "receipt.json"

    def invoke(self, fake, *extra, default_args=True):
        client = api.Client(api.Config.from_env(ENV), transport=fake, sleep=lambda s: None)
        args = list(extra)
        if default_args:
            args = [
                "--policy",
                str(self.dir / "policy.json"),
                "--context",
                str(self.dir / "context.json"),
                "--candidate-name",
                "nightly-cand",
                "--from",
                WINDOW_FROM,
                "--out",
                str(self.out),
            ] + args
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = capture.run(args, client=client)
        return code, stdout.getvalue()

    def receipt(self):
        return json.loads(self.out.read_text())


class ProbeTests(CaptureTestCase):
    def test_probe_only_reports_access_without_writing(self):
        fake = FakeLangfuse([], [], [])
        code, out = self.invoke(fake, "--probe-only", default_args=False)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "probe-ok")
        self.assertEqual([p for p, _ in fake.requests], ["/api/public/projects"])
        self.assertFalse(self.out.exists())

    def test_probe_failure_stops_before_any_capture(self):
        fake = FakeLangfuse(experiments(), full_items(), full_scores(), probe_status=401)
        code, out = self.invoke(fake)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "unauthorized")
        self.assertNotIn(SECRET, out)
        self.assertEqual({p for p, _ in fake.requests}, {"/api/public/projects"})
        self.assertFalse(self.out.exists())


class CaptureBehaviourTests(CaptureTestCase):
    def test_complete_capture_writes_private_receipt_without_raw_content(self):
        fake = FakeLangfuse(experiments(), full_items(), full_scores())
        code, out = self.invoke(fake)
        self.assertEqual(code, 0, out)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)
        data = self.receipt()
        self.assertEqual(data["policy"], policy())
        self.assertEqual(data["baseline"]["run_id"], "base")  # taken from policy.baseline_run_id
        self.assertEqual(data["candidate"]["application_ref"], "git-abc123")  # experiment metadata
        self.assertEqual(data["baseline"]["application_ref"], "git-000aaa")  # context file
        self.assertTrue(data["candidate"]["export_complete"])
        self.assertEqual(
            data["candidate"]["cases"][0]["content_sha256"], policy()["expected_cases"][0]["content_sha256"]
        )
        self.assertTrue(data["candidate"]["capture"]["collected_from"].endswith("Z"))
        text = self.out.read_text()
        for leaked in (PRIVATE_TEXT, "model output", "evaluator comment", SECRET):
            self.assertNotIn(leaked, text)
        self.assertEqual(json.loads(out)["status"], "captured")
        self.assertTrue(all(p != "/api/public/datasets" and "dataset-run" not in p for p, _ in fake.requests))

    def test_experiment_not_found(self):
        fake = FakeLangfuse(experiments(), full_items(), full_scores())
        args = [
            "--policy",
            str(self.dir / "policy.json"),
            "--candidate-id",
            "missing-run",
            "--from",
            WINDOW_FROM,
            "--out",
            str(self.out),
        ]
        code, out = self.invoke(fake, *args, default_args=False)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "experiment-not-found")
        self.assertFalse(self.out.exists())

    def test_missing_score_stays_missing_not_zero(self):
        scores = [s for s in full_scores() if not (s["subject"]["id"] == "trace-cand-case-b")]
        fake = FakeLangfuse(experiments(), full_items(), scores)
        code, _ = self.invoke(fake)
        self.assertEqual(code, 0)
        case_b = [c for c in self.receipt()["candidate"]["cases"] if c["case_id"] == "case-b"][0]
        self.assertEqual(case_b["evaluations"], [])
        self.assertEqual(self.receipt()["candidate"]["capture"]["missing_scores"], 1)

    def test_categorical_and_duplicate_scores_are_not_coerced(self):
        scores = full_scores()
        scores.append(score("cand", "case-a", 0.1))  # second score of the same name: ambiguous
        scores = [s for s in scores if s["subject"]["id"] != "trace-base-case-b"]
        scores.append(score("base", "case-b", "good", data_type="CATEGORICAL"))
        scores.append(score("base", "case-a", True, name="correctness", data_type="BOOLEAN", kind="observation"))
        fake = FakeLangfuse(experiments(), full_items(), scores)
        self.invoke(fake)
        data = self.receipt()
        cand_a = [c for c in data["candidate"]["cases"] if c["case_id"] == "case-a"][0]
        base_b = [c for c in data["baseline"]["cases"] if c["case_id"] == "case-b"][0]
        self.assertEqual(cand_a["evaluations"], [])
        self.assertEqual(base_b["evaluations"], [])
        self.assertEqual(data["candidate"]["capture"]["ambiguous_scores"], 1)
        self.assertEqual(data["baseline"]["capture"]["scores_non_numeric"], 1)
        # base case-a now has a NUMERIC trace score and a BOOLEAN observation score: ambiguous too.
        self.assertEqual(data["baseline"]["capture"]["ambiguous_scores"], 1)

    def test_truncation_marks_export_incomplete(self):
        fake = FakeLangfuse(experiments(), full_items(), full_scores(), page_size=1)
        code, out = self.invoke(fake, "--max-pages", "1")
        self.assertEqual(code, 0)
        data = self.receipt()
        self.assertFalse(data["candidate"]["export_complete"])
        self.assertTrue(data["candidate"]["capture"]["truncated"])
        self.assertTrue(json.loads(out)["candidate"]["truncated"])

    def test_item_count_mismatch_and_errors_are_preserved(self):
        items = [r for r in full_items() if not (r["experimentId"] == "cand" and r["experimentItemId"] == "case-b")]
        items.append(item_row("cand", "case-b", level="ERROR"))
        items.append(item_row("base", "case-b", end=None, trace="trace-base-case-b-retry"))
        fake = FakeLangfuse(experiments(), items, full_scores())
        self.invoke(fake)
        data = self.receipt()
        states = {c["case_id"]: c["task_state"] for c in data["candidate"]["cases"]}
        self.assertEqual(states["case-b"], "error")
        base_b = [c for c in data["baseline"]["cases"] if c["case_id"] == "case-b"][0]
        self.assertEqual(base_b["task_state"], "unknown")  # executed twice
        self.assertFalse(data["baseline"]["export_complete"])

    def test_overwrite_refused_without_force_before_any_network_read(self):
        self.out.write_text("{}")
        fake = FakeLangfuse(experiments(), full_items(), full_scores())
        code, out = self.invoke(fake)
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["error"], "output-exists")
        self.assertEqual(self.out.read_text(), "{}")
        self.assertEqual({p for p, _ in fake.requests}, {"/api/public/projects"})
        code, _ = self.invoke(FakeLangfuse(experiments(), full_items(), full_scores()), "--force")
        self.assertEqual(code, 0)
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o600)

    def test_window_is_required_and_validated(self):
        args = ["--policy", str(self.dir / "policy.json"), "--candidate-id", "cand", "--out", str(self.out)]
        code, out = self.invoke(FakeLangfuse([], [], []), *args, default_args=False)
        self.assertEqual(json.loads(out)["error"], "missing-argument")
        code, out = self.invoke(FakeLangfuse([], [], []), *args, "--from", "2026-12-01", default_args=False)
        self.assertEqual((code, json.loads(out)["error"]), (2, "invalid-window"))


class CompareEndToEndTests(CaptureTestCase):
    def compare(self):
        result = subprocess.run(
            [sys.executable, str(SKILL / "scripts/compare.py"), str(self.out)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return result.returncode, json.loads(result.stdout) if result.stdout else None

    def test_complete_capture_passes_compare(self):
        self.invoke(FakeLangfuse(experiments(), full_items(), full_scores()))
        code, result = self.compare()
        self.assertEqual((code, result["decision"]), (0, "pass"), result)

    def test_missing_candidate_score_is_inconclusive_in_compare(self):
        scores = [s for s in full_scores() if s["subject"]["id"] != "trace-cand-case-b"]
        self.invoke(FakeLangfuse(experiments(), full_items(), scores))
        code, result = self.compare()
        self.assertEqual((code, result["decision"]), (1, "inconclusive"))
        self.assertIn("required-evaluation-missing", {f["code"] for f in result["findings"]})

    def test_critical_regression_fails_compare(self):
        scores = [s for s in full_scores() if s["subject"]["id"] != "trace-cand-case-a"] + [
            score("cand", "case-a", 0.2)
        ]
        self.invoke(FakeLangfuse(experiments(), full_items(), scores))
        code, result = self.compare()
        self.assertEqual((code, result["decision"]), (1, "fail"))
        self.assertEqual(result["summaries"][0]["new_failures"], 1)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class HashParityTests(unittest.TestCase):
    def test_python_digest_matches_project_result_mjs(self):
        items = [
            {
                "input": {
                    "b": 1,
                    "a": [0.00001, 1.5e-21, 1.5, -0.0, 2.0, 123456789012, 9007199254740991, 1.7976931348623157e-300],
                    "é": "ü\n",
                },
                "expectedOutput": None,
                "metadata": {"z": True},
            },
            {"input": "plain", "expectedOutput": {"x": 2.5e-7, "😀": 1, "Ａ": 2}},
            {"metadata": {}},
        ]
        script = (
            "import { caseContentDigest } from " + json.dumps((SKILL / "scripts/project-result.mjs").as_uri()) + ";"
            "const items = JSON.parse(process.argv[1]);"
            "console.log(JSON.stringify(items.map(caseContentDigest)));"
        )
        result = subprocess.run(
            ["node", "--input-type=module", "-e", script, json.dumps(items)], capture_output=True, text=True, timeout=30
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        expected = json.loads(result.stdout)
        self.assertEqual([capture.case_content_sha256(i) for i in items], expected)

    def test_unsafe_integers_are_refused_like_the_js_digest(self):
        for value in (1e21, 2**53):
            with self.assertRaises(api.LangfuseApiError):
                capture.case_content_sha256({"input": value})


if __name__ == "__main__":
    unittest.main()
