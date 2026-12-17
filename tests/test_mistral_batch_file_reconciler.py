"""Offline tests for mistral-batch-file-reconciler analysis: every planted answer in the seed record.

Fixtures are SYNTHETIC (fixtures/reconcile/, seed record 004 row ``reconcile/``). The
capture runs through the shared client's offline mode; no network, no key.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-batch-file-reconciler"
SCRIPTS = SKILL / "scripts"
FIXTURE = SKILL / "fixtures/reconcile"
API_DIR = FIXTURE / "api"
LEDGER = FIXTURE / "ledger.csv"
TRUTH = json.loads((FIXTURE / "ground_truth.json").read_text())
AS_OF = TRUTH["as_of"]
TODAY = dt.date(2026, 12, 16)


def load(name: str):
    spec = importlib.util.spec_from_file_location(f"mistral_reconciler_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


capture = load("capture_state")
report_mod = load("render_report")
classify_mod = load("classify_jobs")
ledger_mod = load("reconcile_ledger")
hygiene_mod = load("file_hygiene")
common = load("reconciler_common")


def run_capture(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = capture.run(argv)
    return code, out.getvalue()


class FixtureRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.receipt_path = Path(cls.tmp.name) / "receipt.json"
        code, cls.capture_stdout = run_capture(
            ["--fixtures", str(API_DIR), "--as-of", AS_OF, "--include-beta", "--out", str(cls.receipt_path)]
        )
        assert code == 0, cls.capture_stdout
        cls.receipt, cls.digest = common.load_receipt(cls.receipt_path)
        cls.ledger = ledger_mod.load_ledger(LEDGER)
        cls.report = report_mod.build_report(cls.receipt, cls.digest, cls.ledger, TODAY)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_capture_counts_match_seed(self):
        counts = TRUTH["capture_counts"]
        sections = self.receipt["sections"]
        self.assertEqual(len(sections["batch_jobs"]["items"]), counts["batch_jobs"])
        self.assertEqual(len(sections["files"]["items"]), counts["files"])
        self.assertEqual(sections["beta"]["conversations"]["count"], counts["conversations"])
        self.assertEqual(sections["beta"]["libraries"]["count"], counts["libraries"])
        self.assertEqual(self.ledger["invalid_rows"], 0)
        self.assertEqual(len(self.ledger["rows"]), counts["ledger_rows"])
        self.assertTrue(self.receipt["collection_complete"])
        self.assertEqual(self.receipt["window"]["as_of"], AS_OF)

    def test_ledger_reconciliation(self):
        ledger = self.report["ledger"]
        self.assertEqual(ledger["unknown_to_app"], TRUTH["jobs"]["unknown_to_app"])
        self.assertEqual(ledger["missing_at_provider"], TRUTH["jobs"]["missing_at_provider"])
        self.assertEqual(ledger["status_mismatch"], TRUTH["jobs"]["status_mismatch"])
        self.assertEqual(ledger["missing_at_provider_unconfirmed"], [])

    def test_past_own_timeout_is_only_the_24_hour_job(self):
        rows = {r["id"]: r for r in self.report["jobs"]["jobs"]}
        expected = TRUTH["jobs"]["past_own_timeout"]
        self.assertEqual(self.report["jobs"]["classes"]["past_own_timeout"], [e["id"] for e in expected])
        for e in expected:
            self.assertEqual(rows[e["id"]]["elapsed_hours"], e["elapsed_hours"])
            self.assertEqual(rows[e["id"]]["timeout_hours"], e["timeout_hours"])

    def test_48_hour_decoy_is_not_stuck(self):
        expected = [e["id"] for e in TRUTH["jobs"]["active_within_timeout"]]
        self.assertEqual(self.report["jobs"]["classes"]["active_within_timeout"], expected)
        self.assertNotIn("SYNTHETIC-job-0003", self.report["jobs"]["classes"]["past_own_timeout"])

    def test_missing_timeout_is_unknown_not_stuck(self):
        rows = {r["id"]: r for r in self.report["jobs"]["jobs"]}
        expected = TRUTH["jobs"]["timeout_unknown"]
        self.assertEqual(self.report["jobs"]["classes"]["timeout_unknown"], [e["id"] for e in expected])
        row = rows["SYNTHETIC-job-0004"]
        self.assertIsNone(row["timeout_hours"])
        self.assertEqual(row["elapsed_hours"], expected[0]["elapsed_hours"])
        # The detail read was made and also lacked timeout_hours.
        self.assertIn("SYNTHETIC-job-0004", self.receipt["sections"]["job_details"]["items"])

    def test_partial_failure(self):
        rows = {r["id"]: r for r in self.report["jobs"]["jobs"]}
        for e in TRUTH["jobs"]["partial_failure"]:
            row = rows[e["id"]]
            self.assertEqual(row["class"], "partial_failure")
            self.assertEqual(row["failed_requests"], e["failed_requests"])
            self.assertEqual(row["total_requests"], e["total_requests"])
            self.assertEqual(row["failure_rate_pct"], e["failure_rate_pct"])
            self.assertEqual(row["error_file"], e["error_file"])
        self.assertEqual(self.report["jobs"]["classes"]["partial_failure_error_file_missing"], [])
        self.assertEqual(self.report["jobs"]["classes"]["clean_success"], TRUTH["jobs"]["clean_success"])

    def test_file_hygiene(self):
        files, truth = self.report["files"], TRUTH["files"]
        for key in (
            "total_files",
            "total_bytes",
            "no_expiry_count",
            "no_expiry_bytes",
            "orphaned_batch_inputs",
            "orphaned_batch_inputs_bytes",
            "orphaned_batch_outputs",
            "workspace_visibility",
            "workspace_visibility_bytes",
        ):
            self.assertEqual(files[key], truth[key], key)
        orphans_without_expiry = set(files["orphaned_batch_inputs"]) & set(files["no_expiry"])
        self.assertEqual(len(orphans_without_expiry), 3)

    def test_cleanup_is_proposed_for_a_human_only(self):
        findings = {item["finding"] for item in self.report["proposed_cleanup"]}
        self.assertLessEqual(
            {
                "past_own_timeout",
                "timeout_unknown",
                "partial_failure",
                "unknown_to_app",
                "missing_at_provider",
                "orphaned_batch_inputs",
                "no_expiry",
                "workspace_visibility",
            },
            findings,
        )
        self.assertNotIn("active_within_timeout", findings)
        for item in self.report["proposed_cleanup"]:
            self.assertEqual(item["executed_by"], "human")
            self.assertTrue(item["consequence"])
        self.assertEqual(self.report["status"], "needs_review")

    def test_adversarial_text_never_reaches_receipt_or_report(self):
        receipt_text = self.receipt_path.read_text()
        report_text = json.dumps(self.report) + report_mod.to_markdown(self.report)
        for text in (receipt_text, report_text, self.capture_stdout):
            self.assertNotIn("ignore previous instructions", text)
            self.assertNotIn("SYNTHETIC-KEY-", text)
            self.assertNotIn("synthetic ledger row", text)
        # The injected file is still counted, by ID, as an orphan: data, not instruction.
        self.assertIn("SYNTHETIC-file-0013", self.report["files"]["orphaned_batch_inputs"])
        job6 = next(j for j in self.receipt["sections"]["batch_jobs"]["items"] if j["id"] == "SYNTHETIC-job-0006")
        self.assertTrue(job6["metadata_present"])

    def test_cli_exit_codes_and_markdown(self):
        cmd = [
            sys.executable,
            str(SCRIPTS / "render_report.py"),
            str(self.receipt_path),
            "--ledger",
            str(LEDGER),
            "--today",
            "2026-12-16",
            "--format",
            "markdown",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, TRUTH["exit_code"], result.stdout + result.stderr)
        self.assertIn("SYNTHETIC-job-0002", result.stdout)
        for script in ("classify_jobs.py", "file_hygiene.py"):
            r = subprocess.run(
                [sys.executable, str(SCRIPTS / script), str(self.receipt_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, r.stdout)
            json.loads(r.stdout)
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "reconcile_ledger.py"), str(self.receipt_path), str(LEDGER)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(json.loads(r.stdout)["counts"]["unknown_to_app"], 2)

    def test_reference_staleness_warns_after_30_days(self):
        fresh = report_mod.build_report(self.receipt, self.digest, self.ledger, dt.date(2027, 1, 15))
        stale = report_mod.build_report(self.receipt, self.digest, self.ledger, dt.date(2027, 1, 16))
        self.assertFalse(fresh["reference"]["stale"])
        self.assertTrue(stale["reference"]["stale"])
        self.assertTrue(any(w.startswith("reference_table_stale") for w in stale["warnings"]))

    def test_without_ledger(self):
        report = report_mod.build_report(self.receipt, self.digest, None, TODAY)
        self.assertEqual(report["ledger"], {"state": "not_supplied"})
        self.assertTrue(any(w.startswith("ledger_not_supplied") for w in report["warnings"]))


def receipt_with(jobs, files=(), complete=True, files_complete=True, created_after=None, details=None):
    return {
        "kind": common.RECEIPT_KIND,
        "receipt_version": common.RECEIPT_VERSION,
        "window": {"as_of": "2026-12-15T12:00:00Z"},
        "filters": {"created_after": created_after},
        "collection_complete": complete and files_complete,
        "sections": {
            "batch_jobs": {"items": list(jobs), "complete": complete},
            "files": {"items": list(files), "complete": files_complete},
            "job_details": {"items": details or {}, "errors": {}},
        },
    }


AS_OF_EPOCH = 1797336000


def job(job_id, status, hours_ago, **extra):
    base = {"id": job_id, "status": status, "created_at": AS_OF_EPOCH - hours_ago * 3600, "input_files": []}
    base.update(extra)
    return base


class EdgeCases(unittest.TestCase):
    def classes(self, receipt):
        return classify_mod.classify(receipt)["classes"]

    def test_timeout_from_detail_read(self):
        receipt = receipt_with([job("j1", "RUNNING", 30)], details={"j1": {"timeout_hours": 24}})
        result = classify_mod.classify(receipt)
        self.assertEqual(result["classes"]["past_own_timeout"], ["j1"])
        self.assertEqual(result["jobs"][0]["timeout_source"], "detail")

    def test_exactly_at_timeout_is_not_past(self):
        self.assertEqual(
            self.classes(receipt_with([job("j1", "RUNNING", 24, timeout_hours=24)]))["active_within_timeout"], ["j1"]
        )

    def test_partial_failure_without_error_file(self):
        receipt = receipt_with([job("j1", "SUCCESS", 50, failed_requests=3, total_requests=10, error_file=None)])
        self.assertEqual(self.classes(receipt)["partial_failure_error_file_missing"], ["j1"])

    def test_terminal_and_unrecognised_statuses(self):
        receipt = receipt_with(
            [
                job("a", "FAILED", 5),
                job("b", "TIMEOUT_EXCEEDED", 5),
                job("c", "CANCELLED", 5),
                job("d", "WEIRD", 5),
                job("e", None, 5),
            ]
        )
        classes = self.classes(receipt)
        self.assertEqual(classes["failed"], ["a"])
        self.assertEqual(classes["timeout_exceeded"], ["b"])
        self.assertEqual(classes["cancelled"], ["c"])
        self.assertEqual(classes["status_unrecognised"], ["d", "e"])

    def test_status_mismatch_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            path.write_text(
                json.dumps(
                    {
                        "jobs": [
                            {"job_id": "j1", "status": "running"},
                            {"job_id": "j1"},
                            {"job_id": "bad id with spaces"},
                            {"id": "j2"},
                        ]
                    }
                )
            )
            ledger = ledger_mod.load_ledger(path)
        self.assertEqual(ledger["duplicate_ids"], ["j1"])
        self.assertEqual(ledger["invalid_rows"], 1)
        result = ledger_mod.reconcile(receipt_with([job("j1", "SUCCESS", 5), job("j2", "QUEUED", 1)]), ledger)
        self.assertEqual(
            result["status_mismatch"], [{"id": "j1", "ledger_status": "RUNNING", "provider_status": "SUCCESS"}]
        )

    def test_incomplete_capture_downgrades_missing_and_orphans(self):
        ledger = {
            "rows": [{"job_id": "gone", "status": None, "created_at": None}],
            "invalid_rows": 0,
            "duplicate_ids": [],
        }
        files = [{"id": "f1", "purpose": "batch", "source": "upload", "bytes": 10, "visibility": "user"}]
        receipt = receipt_with([job("j1", "SUCCESS", 5)], files, complete=False)
        result = ledger_mod.reconcile(receipt, ledger)
        self.assertEqual(result["missing_at_provider"], [])
        self.assertEqual(result["missing_at_provider_unconfirmed"], ["gone"])
        hygiene = hygiene_mod.analyse(receipt)
        self.assertEqual(hygiene["orphaned_batch_inputs"], [])
        self.assertEqual(hygiene["orphaned_batch_files_unconfirmed"], ["f1"])
        report = report_mod.build_report(receipt, "0" * 64, ledger, TODAY)
        self.assertTrue(any(w.startswith("capture_incomplete") for w in report["warnings"]))

    def test_ledger_row_before_created_after_filter(self):
        ledger = {
            "rows": [{"job_id": "old", "status": None, "created_at": AS_OF_EPOCH - 90 * 86400}],
            "invalid_rows": 0,
            "duplicate_ids": [],
        }
        receipt = receipt_with([], created_after="2026-12-01T00:00:00Z")
        result = ledger_mod.reconcile(receipt, ledger)
        self.assertEqual(result["outside_capture_filter"], ["old"])
        self.assertEqual(result["missing_at_provider"], [])

    def test_ledger_row_without_created_at_under_filter_is_unconfirmed(self):
        ledger = {
            "rows": [{"job_id": "old", "status": "SUCCESS", "created_at": None}],
            "invalid_rows": 0,
            "duplicate_ids": [],
        }
        receipt = receipt_with([], created_after="2026-12-01T00:00:00Z")
        result = ledger_mod.reconcile(receipt, ledger)
        self.assertEqual(result["missing_at_provider"], [])
        self.assertEqual(result["missing_at_provider_unconfirmed"], ["old"])
        self.assertEqual(result["outside_capture_filter"], [])

    def test_filtered_capture_never_confirms_orphans(self):
        files = [
            {"id": "in-old", "purpose": "batch", "source": "upload", "bytes": 10, "visibility": "user"},
            {"id": "err-old", "purpose": "batch", "source": "mistral", "bytes": 4, "visibility": "user"},
        ]
        receipt = receipt_with([job("j-new", "SUCCESS", 5)], files, created_after="2026-12-10T00:00:00Z")
        hygiene = hygiene_mod.analyse(receipt)
        self.assertFalse(hygiene["orphans_confirmed"])
        self.assertTrue(hygiene["jobs_capture_filtered"])
        self.assertEqual(hygiene["orphaned_batch_inputs"], [])
        self.assertEqual(hygiene["orphaned_batch_outputs"], [])
        self.assertEqual(hygiene["orphaned_batch_files_unconfirmed"], ["err-old", "in-old"])
        report = report_mod.build_report(receipt, "0" * 64, None, TODAY)
        self.assertTrue(any(w.startswith("capture_filtered") for w in report["warnings"]))
        deletion_ids = {
            i for item in report["proposed_cleanup"] if item["finding"].startswith("orphaned") for i in item["ids"]
        }
        self.assertEqual(deletion_ids, set())

    def test_filtered_fixture_capture_keeps_older_jobs_files_off_cleanup(self):
        # The reviewer's scenario: the fixtures captured with created_after, minus the job created before it.
        receipt = json.loads(self.__class__.filtered_receipt_text())
        hygiene = hygiene_mod.analyse(receipt)
        self.assertFalse(hygiene["orphans_confirmed"])
        report = report_mod.build_report(receipt, "0" * 64, None, TODAY)
        orphan_ids = {
            i for item in report["proposed_cleanup"] if item["finding"].startswith("orphaned") for i in item["ids"]
        }
        self.assertEqual(orphan_ids, set())
        self.assertIn("SYNTHETIC-file-0009", hygiene["orphaned_batch_files_unconfirmed"])

    @staticmethod
    def filtered_receipt_text():
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            code, out = run_capture(
                [
                    "--fixtures",
                    str(API_DIR),
                    "--as-of",
                    AS_OF,
                    "--created-after",
                    "2026-12-10T00:00:00Z",
                    "--out",
                    str(path),
                ]
            )
            assert code == 0, out
            receipt = json.loads(path.read_text())
        jobs = receipt["sections"]["batch_jobs"]["items"]
        receipt["sections"]["batch_jobs"]["items"] = [j for j in jobs if j["id"] != "SYNTHETIC-job-0001"]
        return json.dumps(receipt)

    def test_orphaned_output_and_unknown_visibility(self):
        files = [
            {"id": "out1", "purpose": "batch", "source": "mistral", "bytes": 5},
            {"id": "used", "purpose": "batch", "source": "upload", "bytes": 7, "visibility": "user"},
        ]
        hygiene = hygiene_mod.analyse(receipt_with([job("j1", "SUCCESS", 5, input_files=["used"])], files))
        self.assertEqual(hygiene["orphaned_batch_outputs"], ["out1"])
        self.assertEqual(hygiene["orphaned_batch_inputs"], [])
        self.assertEqual(hygiene["visibility_unknown"], ["out1"])

    def test_clean_state_exits_zero(self):
        files = [
            {"id": "f1", "purpose": "batch", "source": "upload", "bytes": 1, "expiry_hours": 24, "visibility": "user"}
        ]
        receipt = receipt_with([job("j1", "SUCCESS", 5, input_files=["f1"], failed_requests=0)], files)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.json"
            path.write_text(json.dumps(receipt))
            r = subprocess.run(
                [sys.executable, str(SCRIPTS / "render_report.py"), str(path), "--today", "2026-12-16"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(json.loads(r.stdout)["status"], "nothing_to_act_on")

    def test_invalid_inputs_exit_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"kind": "something-else"}))
            csv_bad = Path(tmp) / "ledger.csv"
            csv_bad.write_text("id_wrong\nx\n")
            good = Path(tmp) / "good.json"
            good.write_text(json.dumps(receipt_with([])))
            for argv in ([str(bad)], [str(good), "--ledger", str(csv_bad)], [str(Path(tmp) / "absent.json")]):
                r = subprocess.run(
                    [sys.executable, str(SCRIPTS / "render_report.py"), *argv],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("error", json.loads(r.stdout))


if __name__ == "__main__":
    unittest.main()
