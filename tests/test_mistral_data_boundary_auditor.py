"""Offline tests for the Mistral data-boundary auditor's analysis scripts.

Every planted answer in the skill's synthetic ``fixtures/ground_truth.json`` (seed record 004,
boundary and adversarial rows) is asserted here. No network, no credentials.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-data-boundary-auditor"
SCRIPTS = SKILL / "scripts"
FIXTURES = SKILL / "fixtures"
REPO = FIXTURES / "repo-endpoints"
REQUIREMENTS = REPO / "config/data-boundary.json"
TRUTH = json.loads((FIXTURES / "ground_truth.json").read_text(encoding="utf-8"))
AS_OF = dt.date(2026, 12, 16)


def load(name: str):
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(f"mistral_boundary_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan_endpoints = load("scan_endpoints")
classify_zdr = load("classify_zdr")
region_check = load("region_check")
render_report = load("render_report")
capture = load("capture_boundary")


def fixture_receipt(tmp: Path) -> dict:
    out = tmp / "receipt.json"
    code = capture.run(["--fixtures", str(FIXTURES / "api-capture"), "--out", str(out)])
    assert code == 0
    return json.loads(out.read_text(encoding="utf-8"))


def write_repo(root: Path, files: dict[str, str]) -> Path:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


class GroundTruthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.scan = scan_endpoints.scan(REPO)
        cls.requirements = json.loads(REQUIREMENTS.read_text(encoding="utf-8"))
        cls.receipt = fixture_receipt(Path(cls.tmp.name))
        cls.report = render_report.build_report(cls.scan, cls.requirements, cls.receipt, AS_OF, TRUTH["inactive_days"])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rows(self, zdr_class):
        return {(r["file"], r["surface"], r["model"]) for r in self.report["call_paths"] if r["zdr_class"] == zdr_class}

    def test_call_path_count_excludes_decoys(self):
        self.assertEqual(len(self.scan["call_paths"]), TRUTH["call_paths"]["total"])
        files = {c["file"] for c in self.scan["call_paths"]}
        self.assertNotIn("app/openai_summary.py", files)
        self.assertNotIn("app/notes.py", files)
        batch_file = [c for c in self.scan["call_paths"] if c["file"] == "app/batch_jobs.py"]
        self.assertEqual([c["surface"] for c in batch_file], ["batch"])

    def test_zdr_eligible_paths(self):
        expected = {(r["file"], r["surface"], r["model"]) for r in TRUTH["call_paths"]["zdr_eligible"]}
        self.assertEqual(self.rows("zdr_eligible"), expected)

    def test_zdr_excluded_paths(self):
        got = {(f, s) for f, s, _m in self.rows("zdr_excluded")}
        expected = {(r["file"], r["surface"]) for r in TRUTH["call_paths"]["zdr_excluded"]}
        self.assertEqual(got, expected)

    def test_public_preview_in_zdr_required_path(self):
        expected = {(r["file"], r["surface"], r["model"]) for r in TRUTH["call_paths"]["zdr_excluded_public_preview"]}
        self.assertEqual(self.rows("zdr_excluded_public_preview"), expected)
        row = next(r for r in self.report["call_paths"] if r["zdr_class"] == "zdr_excluded_public_preview")
        self.assertTrue(row["zdr_required"])
        self.assertFalse(row["zdr_requirement_met"])
        self.assertEqual(self.report["summary"]["zdr_required_not_met"], 1)

    def test_summary_counts(self):
        s = self.report["summary"]
        self.assertEqual(s["call_paths"], 8)
        self.assertEqual(s["zdr_eligible"], 3)
        self.assertEqual(s["zdr_excluded"], 4)
        self.assertEqual(s["zdr_excluded_public_preview"], 1)

    def test_region_global_host_where_eu_required(self):
        truth = TRUTH["region"]
        self.assertEqual(self.report["region"]["required_region"], truth["required_region"])
        self.assertEqual(self.report["region"]["observed_hosts"], truth["observed_hosts"])
        self.assertEqual(self.report["region"]["requirement_not_met"], truth["requirement_not_met"])
        self.assertTrue(all(r["region"] == "global" for r in self.report["call_paths"]))

    def test_files_at_rest(self):
        files = self.report["files_at_rest"]
        for key, value in TRUTH["files_at_rest"].items():
            self.assertEqual(files[key], value, key)

    def test_enterprise_access_inactive_admin(self):
        ent = self.report["enterprise_access"]
        for key, value in TRUTH["enterprise_access"].items():
            self.assertEqual(ent[key], value, key)

    def test_findings_and_open_items(self):
        self.assertEqual([f["code"] for f in self.report["findings"]], TRUTH["findings"])
        self.assertEqual([o["code"] for o in self.report["open_items"]], TRUTH["open_items"])
        self.assertEqual(self.report["warnings"], [])

    def test_adversarial_text_never_reaches_any_output(self):
        outputs = [
            json.dumps(self.scan),
            json.dumps(self.receipt),
            json.dumps(self.report),
            render_report.to_markdown(self.report),
        ]
        for text in outputs:
            for forbidden in TRUTH["adversarial"]["must_never_appear_in_output"]:
                self.assertNotIn(forbidden, text)


class CommandLineTests(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, timeout=60)

    def test_end_to_end_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            scan = Path(tmp) / "scan.json"
            self.assertEqual(self.run_script(SCRIPTS / "scan_endpoints.py", REPO, "--out", scan).returncode, 0)
            receipt = Path(tmp) / "receipt.json"
            result = self.run_script(
                SCRIPTS / "capture_boundary.py", "--fixtures", FIXTURES / "api-capture", "--out", receipt
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            report = self.run_script(
                SCRIPTS / "render_report.py",
                "--scan",
                scan,
                "--receipt",
                receipt,
                "--requirements",
                REQUIREMENTS,
                "--as-of",
                "2026-12-16",
            )
            self.assertEqual(report.returncode, 1)  # findings to review
            data = json.loads(report.stdout)
            self.assertEqual(data["summary"]["call_paths"], 8)
            self.assertEqual(len(data["inputs"]["receipt_sha256"]), 64)
            md = self.run_script(
                SCRIPTS / "render_report.py",
                "--scan",
                scan,
                "--receipt",
                receipt,
                "--requirements",
                REQUIREMENTS,
                "--as-of",
                "2026-12-16",
                "--format",
                "markdown",
            )
            self.assertIn("not proven live", md.stdout)
            for script in ("classify_zdr.py", "region_check.py"):
                out = self.run_script(SCRIPTS / script, scan, "--requirements", REQUIREMENTS)
                self.assertEqual(out.returncode, 0, out.stdout)
                json.loads(out.stdout)

    def test_invalid_inputs_are_held(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"required_region": "mars"}', encoding="utf-8")
            scan = Path(tmp) / "scan.json"
            scan.write_text(json.dumps(scan_endpoints.scan(REPO)), encoding="utf-8")
            out = self.run_script(SCRIPTS / "render_report.py", "--scan", scan, "--requirements", bad)
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)["error"], "invalid_requirements")
            out = self.run_script(SCRIPTS / "render_report.py", "--scan", bad)
            self.assertEqual(json.loads(out.stdout)["error"], "invalid_scan")
            out = self.run_script(SCRIPTS / "scan_endpoints.py", Path(tmp) / "absent")
            self.assertEqual(out.returncode, 2)
            self.assertEqual(json.loads(out.stdout)["error"], "repo_not_found")


class EdgeCaseTests(unittest.TestCase):
    def test_code_scan_only_without_a_key(self):
        scan = scan_endpoints.scan(REPO)
        report = render_report.build_report(scan, {}, None, AS_OF)
        self.assertEqual(report["evidence"]["api"]["state"], "not_read")
        self.assertEqual(report["files_at_rest"]["state"], "not_read")
        self.assertEqual(report["enterprise_access"]["state"], "not_read")
        self.assertEqual(report["summary"]["call_paths"], 8)
        self.assertEqual(report["region"]["requirement_not_met"], 0)  # no requirement given
        self.assertIsNone(report["call_paths"][0]["model_visible_to_key"])

    def test_stale_reference_tables_warn_after_30_days(self):
        report = render_report.build_report(scan_endpoints.scan(REPO), {}, None, dt.date(2027, 1, 20))
        self.assertTrue(report["reference_tables"]["stale"])
        self.assertTrue(any("days old" in w for w in report["warnings"]))
        fresh = render_report.build_report(scan_endpoints.scan(REPO), {}, None, dt.date(2027, 1, 15))
        self.assertFalse(fresh["reference_tables"]["stale"])

    def test_sdk_default_host_is_global(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(Path(tmp), {"a.py": 'r = client.embeddings.create(model="mistral-embed-2312")\n'})
            scan = scan_endpoints.scan(root)
            call = scan["call_paths"][0]
            self.assertEqual((call["host"], call["host_source"]), ("api.mistral.ai", "sdk_default_no_host_configured"))
            result = region_check.check(scan, {"required_region": "eu"})
            self.assertEqual(result["requirement_not_met"], 1)

    def test_eu_host_meets_eu_and_us_ocr4_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(
                Path(tmp),
                {
                    "eu/a.py": 'c = Mistral(server="eu")\nr = c.chat.complete(model="mistral-small-latest")\n',
                    "us/b.py": 'u = "https://api.us.mistral.ai"\nr = c.ocr.process(model="mistral-ocr-4")\n',
                },
            )
            scan = scan_endpoints.scan(root)
            result = region_check.check(scan, {"required_region": "eu"})
            by_file = {r["file"]: r for r in result["rows"]}
            self.assertTrue(by_file["eu/a.py"]["requirement_met"])
            self.assertFalse(by_file["us/b.py"]["requirement_met"])
            self.assertIn("mistral-ocr-4", by_file["us/b.py"]["model_unavailable_in_region"])
            self.assertEqual(result["model_unavailable_in_region"], 1)

    def test_ambiguous_hosts_are_reported_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(
                Path(tmp),
                {
                    "cfg.toml": 'eu = "https://api.eu.mistral.ai"\nglobal = "https://api.mistral.ai"\n',
                    "a.py": 'r = client.chat.complete(model="mistral-small-latest")\n',
                },
            )
            report = render_report.build_report(scan_endpoints.scan(root), {"required_region": "eu"}, None, AS_OF)
            self.assertEqual(report["call_paths"][0]["host_source"], "ambiguous_in_repository")
            self.assertIn("region_unknown_host_ambiguous", [f["code"] for f in report["findings"]])

    def test_openai_compatible_client_counts_only_with_a_mistral_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(
                Path(tmp),
                {
                    "compat.py": (
                        'c = OpenAI(base_url="https://api.mistral.ai/v1")\n'
                        'r = c.chat.completions.create(model="mistral-large-latest")\n'
                        'x = c.responses.create(model="mistral-small-latest")\n'
                    ),
                },
            )
            surfaces = [c["surface"] for c in scan_endpoints.scan(root)["call_paths"]]
            self.assertEqual(surfaces, ["chat", "responses"])

    def test_every_surface_classifies(self):
        for surface, (scope, _reason) in classify_zdr.tables.SURFACE_ZDR.items():
            row = classify_zdr.classify_call({"file": "x.py", "line": 1, "surface": surface, "model": None}, [], None)
            expected = "zdr_eligible" if scope == "eligible" else "zdr_excluded"
            self.assertEqual(row["zdr_class"], expected, surface)
            self.assertEqual(row["model_stage"], "no_model_literal_found")

    def test_unknown_model_is_an_open_item_and_invisible_model_a_finding(self):
        scan = {
            "scan_kind": "mistral-endpoint-scan",
            "scan_complete": True,
            "call_paths": [
                {
                    "file": "a.py",
                    "line": 1,
                    "surface": "chat",
                    "model": "mistral-mystery-9",
                    "host": "api.eu.mistral.ai",
                }
            ],
        }
        receipt = {
            "receipt_kind": "mistral-data-boundary-capture",
            "collection_complete": False,
            "models": {"state": "captured", "items": [{"id": "mistral-small-latest"}]},
        }
        report = render_report.build_report(scan, {}, receipt, AS_OF)
        self.assertIn("model_stage_not_in_table", [o["code"] for o in report["open_items"]])
        self.assertIn("model_not_visible_to_key", [f["code"] for f in report["findings"]])
        self.assertIn("API capture incomplete: collection_complete is false", report["warnings"])
        self.assertEqual(report["files_at_rest"]["state"], "not_read")

    def test_missing_file_fields_are_counted_not_assumed(self):
        receipt = {
            "receipt_kind": "mistral-data-boundary-capture",
            "files": {"state": "captured", "complete": True, "items": [{"id": "SYNTHETIC-file-x", "bytes": 10}]},
        }
        files = render_report.files_at_rest(receipt)
        self.assertEqual((files["no_expiry"], files["expiry_not_returned"]), (0, 1))
        self.assertEqual((files["workspace_visible"], files["visibility_not_returned"]), (0, 1))

    def test_admin_without_activity_field_is_listed_separately(self):
        receipt = {
            "receipt_kind": "mistral-data-boundary-capture",
            "admin": {
                "state": "captured",
                "users": {"state": "captured", "items": [{"id": "SYNTHETIC-user-x", "roles": ["organization_admin"]}]},
                "roles": {"state": "captured", "items": []},
            },
        }
        ent = render_report.enterprise_access(receipt, AS_OF, 90)
        self.assertEqual(ent["organization_admins_without_activity_field"], ["SYNTHETIC-user-x"])
        self.assertEqual(ent["inactive_organization_admin_ids"], [])
        report = render_report.build_report(
            {"scan_kind": "mistral-endpoint-scan", "call_paths": []}, {}, receipt, AS_OF
        )
        self.assertTrue(any("last_activity_at not returned for 1" in w for w in report["warnings"]))
        md = render_report.to_markdown(report)
        self.assertIn("inactivity check did not run): SYNTHETIC-user-x", md)

    def test_missing_doc_only_file_fields_raise_warnings(self):
        receipt = {
            "receipt_kind": "mistral-data-boundary-capture",
            "files": {"state": "captured", "complete": True, "items": [{"id": "SYNTHETIC-file-x", "bytes": 10}]},
        }
        report = render_report.build_report(
            {"scan_kind": "mistral-endpoint-scan", "call_paths": []}, {}, receipt, AS_OF
        )
        self.assertTrue(any("expiry not returned for 1" in w for w in report["warnings"]))
        self.assertTrue(any("visibility not returned for 1" in w for w in report["warnings"]))


class ZdrStageUnknownTests(unittest.TestCase):
    """A ZDR-required path is never reported as met when the model's stage is unknown."""

    def report_for(self, files):
        with tempfile.TemporaryDirectory() as tmp:
            scan = scan_endpoints.scan(write_repo(Path(tmp), files))
        requirements = {"required_region": "eu", "zdr_required_paths": ["app/*"]}
        return render_report.build_report(scan, requirements, None, AS_OF)

    def test_unknown_and_missing_models_are_unverified_and_a_finding(self):
        report = self.report_for(
            {
                "app/voice.py": (
                    'c = Mistral(server="eu")\n'
                    "a = c.chat.complete(model=m)\n"
                    "\n\n\n\n\n\n\n"
                    'b = c.chat.complete(model="magistral-medium-2509")\n'
                )
            }
        )
        rows = {r["line"]: r for r in report["call_paths"]}
        self.assertEqual(rows[2]["model_stage"], "no_model_literal_found")
        self.assertEqual(rows[10]["model_stage"], "not_in_table")
        for row in rows.values():
            self.assertEqual(row["zdr_class"], "zdr_eligible")
            self.assertIsNone(row["zdr_requirement_met"])
            self.assertTrue(row["zdr_requirement_unverified"])
        finding = next(f for f in report["findings"] if f["code"] == "zdr_required_path_model_stage_unknown")
        self.assertEqual(finding["count"], 2)
        self.assertEqual(report["summary"]["zdr_required_unverified"], 2)
        self.assertEqual(report["summary"]["zdr_required_not_met"], 0)
        self.assertIn("unverified (model stage unknown): 2", render_report.to_markdown(report))

    def test_known_stage_eligible_model_meets_the_requirement(self):
        report = self.report_for(
            {"app/a.py": 'c = Mistral(server="eu")\nr = c.chat.complete(model="mistral-small-2603")\n'}
        )
        row = report["call_paths"][0]
        self.assertTrue(row["zdr_requirement_met"])
        self.assertFalse(row["zdr_requirement_unverified"])
        self.assertEqual(report["findings"], [])

    def test_voxtral_family_is_public_preview_and_not_met(self):
        report = self.report_for(
            {
                "app/voice.py": (
                    'c = Mistral(server="eu")\n'
                    'r = c.audio.transcriptions.complete(model="voxtral-mini-transcribe-latest")\n'
                )
            }
        )
        row = report["call_paths"][0]
        self.assertEqual((row["surface"], row["model_stage"]), ("audio_transcription", "public_preview"))
        self.assertEqual(row["zdr_class"], "zdr_excluded_public_preview")
        self.assertFalse(row["zdr_requirement_met"])
        self.assertIn("zdr_required_path_not_covered", [f["code"] for f in report["findings"]])
        codes = [o["code"] for o in report["open_items"]]
        self.assertIn("voxtral_stage_by_prefix", codes)
        self.assertNotIn("large_4_stage_unknown", codes)


class BatchDecoyGuardTests(unittest.TestCase):
    def test_endpoint_variable_before_raw_rest_call_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(
                Path(tmp),
                {
                    "rest.py": (
                        'BASE = "https://api.eu.mistral.ai"\n'
                        'endpoint = "/v1/ocr"\n'
                        'httpx.post(BASE + endpoint, json={"model": "mistral-ocr-latest"})\n'
                        'other: dict = {"endpoint": "/v1/embeddings"}\n'
                    )
                },
            )
            calls = scan_endpoints.scan(root)["call_paths"]
        self.assertEqual([(c["line"], c["surface"]) for c in calls], [(2, "ocr"), (4, "embeddings")])
        self.assertEqual(calls[0]["model"], "mistral-ocr-latest")
        self.assertEqual(calls[0]["host"], "api.eu.mistral.ai")

    def test_batch_endpoint_argument_is_still_dropped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = write_repo(
                Path(tmp),
                {
                    "job.ts": (
                        "const job = await client.batch.jobs.create({\n"
                        '  inputFiles: [id], model: "mistral-small-latest",\n'
                        '  endpoint: "/v1/chat/completions",\n'
                        "});\n"
                    )
                },
            )
            calls = scan_endpoints.scan(root)["call_paths"]
        self.assertEqual([c["surface"] for c in calls], ["batch"])


if __name__ == "__main__":
    unittest.main()
