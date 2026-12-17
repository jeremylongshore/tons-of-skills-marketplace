"""Offline tests for mistral-model-sdk-drift-auditor: scan, classify and render.

Every planted answer in the seed record (004, rows drift/* and adversarial/) is asserted against
the synthetic fixtures' ground_truth.json. No network, no credentials.
"""

from __future__ import annotations

import contextlib
import hashlib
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
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "plugins/saas-packs/mistral-pack/skills/mistral-model-sdk-drift-auditor"
SCRIPTS = SKILL / "scripts"
FIXTURES = SKILL / "fixtures"
TRUTH = json.loads((FIXTURES / "drift/ground_truth.json").read_text(encoding="utf-8"))
ADV_TRUTH = json.loads((FIXTURES / "adversarial/ground_truth.json").read_text(encoding="utf-8"))
MODELS = FIXTURES / "drift/captures/v1__models.json"


def load(name: str):
    spec = importlib.util.spec_from_file_location(f"drift_{name}", SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scan_repo = load("scan_repo")
classify_drift = load("classify_drift")
render_report = load("render_report")
sys.path.insert(0, str(SCRIPTS))
capture_models = load("capture_models")


def materialize(src: Path, dst: Path) -> Path:
    """Copy a .fixture repository into dst with the suffix stripped."""
    for file in src.rglob("*.fixture"):
        out = dst / file.relative_to(src).with_suffix("")
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, out)
    return dst


def tree_digest(root: Path) -> str:
    digest = hashlib.sha256()
    for file in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(str(file.relative_to(root)).encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()


class DriftCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def run_main(self, module, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = module.main(argv)
        return code, out.getvalue()

    def pipeline(self, repo: str, as_of: str, models: Path | None = MODELS, base: str = "drift"):
        root = materialize(FIXTURES / base / repo, self.tmp / repo)
        usages = self.tmp / f"{repo}-usages.json"
        result = self.tmp / f"{repo}-{as_of}-{'live' if models else 'table'}.json"
        code, _ = self.run_main(scan_repo, ["--repo", str(root), "--out", str(usages), "--force"])
        self.assertEqual(code, 0)
        argv = ["--usages", str(usages), "--as-of", as_of, "--out", str(result), "--force"]
        if models:
            argv += ["--models", str(models)]
        code, stdout = self.run_main(classify_drift, argv)
        self.assertIn(code, (0, 1), stdout)
        return json.loads(result.read_text()), usages, result, root


class GroundTruthTests(DriftCase):
    def assert_findings(self, data, expected, certainty_key):
        got = {(f["file"], f["line"], f["kind"], f["value"]): f for f in data["findings"]}
        self.assertEqual(len(data["findings"]), len(expected))
        for row in expected:
            key = (row["file"], row["line"], row["kind"], row["value"])
            self.assertIn(key, got, f"planted finding not found: {key}")
            finding = got[key]
            self.assertEqual(finding["status"], row["status"], key)
            self.assertEqual(finding["certainty"], row[certainty_key], key)
            if "retirement_date" in row:
                self.assertEqual(finding["retirement_date"], row["retirement_date"], key)
                self.assertEqual(finding["days_to_retirement"], row["days_to_retirement"], key)
            if "replacement" in row:
                self.assertEqual(finding["replacement"], row["replacement"], key)

    def test_repo_mixed_with_live_list_finds_all_eight(self):
        data, *_ = self.pipeline("repo-mixed", TRUTH["as_of"])
        self.assertEqual(TRUTH["repo-mixed"]["finding_count"], 8)
        self.assert_findings(data, TRUTH["repo-mixed"]["findings"], "certainty_with_live")
        self.assertEqual(data["counts"]["total"], 8)
        self.assertEqual(data["warnings"], [])

    def test_repo_mixed_table_only_keeps_certainty_honest(self):
        data, *_ = self.pipeline("repo-mixed", TRUTH["as_of"], models=None)
        self.assert_findings(data, TRUTH["repo-mixed"]["findings"], "certainty_without_live")
        self.assertIn("live_model_list_not_read: statuses come from the reference table only", data["warnings"])

    def test_decoys_are_not_flagged(self):
        data, usages, *_ = self.pipeline("repo-mixed", TRUTH["as_of"])
        flagged = {(f["file"], f["line"]) for f in data["findings"]}
        for decoy in TRUTH["repo-mixed"]["decoys_not_flagged"]:
            self.assertNotIn((decoy["file"], decoy["line"]), flagged, decoy)
        values = [f["value"] for f in data["findings"]]
        self.assertNotIn("mistral-small-latest", values)
        scanned = json.loads(usages.read_text())
        self.assertIn(
            "mistral-small-latest", [u["value"] for u in scanned["usages"]], "decoy must be seen, then cleared"
        )

    def test_openai_compatible_client_reaching_a_retired_model(self):
        expected = TRUTH["repo-openai-compat"]["findings"]
        data, usages, *_ = self.pipeline("repo-openai-compat", TRUTH["as_of"])
        self.assert_findings(data, expected, "certainty_with_live")
        self.assertTrue(data["findings"][0]["via"].startswith("openai-compatible"))
        self.assertEqual(json.loads(usages.read_text())["openai_compatible_files"], ["app/vision.py"])
        table_only, *_ = self.pipeline("repo-openai-compat", TRUTH["as_of"], models=None)
        self.assert_findings(table_only, expected, "certainty_without_live")

    def test_models_list_fixture_matches_seed(self):
        truth = TRUTH["models-list"]
        data = json.loads(MODELS.read_text())["data"]
        self.assertEqual(len(data), truth["models"])
        deprecated = sorted(m["id"] for m in data if m.get("deprecation"))
        self.assertEqual(deprecated, sorted(truth["ids_with_deprecation"]))
        ids = {m["id"] for m in data} | {a for m in data for a in m.get("aliases", [])}
        self.assertNotIn(truth["id_in_code_absent_from_list"], ids)

    def test_retiring_model_with_no_documented_replacement_says_so(self):
        data, *_ = self.pipeline("repo-mixed", TRUTH["as_of"])
        codestral = next(f for f in data["findings"] if f["value"] == "codestral-latest")
        self.assertEqual(codestral["replacement"], "no documented replacement")
        report = render_report.render(data)
        self.assertIn("no documented replacement", report)

    def test_time_bound_redates_codestral_as_retired(self):
        data, *_ = self.pipeline("repo-mixed", TRUTH["time_bound"]["as_of"])
        codestral = next(f for f in data["findings"] if f["value"] == "codestral-latest")
        self.assertEqual(codestral["status"], "retired")
        self.assertEqual(codestral["days_to_retirement"], -1)
        others = {f["value"]: f["status"] for f in data["findings"] if f["value"] != "codestral-latest"}
        baseline, *_ = self.pipeline("repo-mixed", TRUTH["as_of"])
        self.assertEqual(
            others, {f["value"]: f["status"] for f in baseline["findings"] if f["value"] != "codestral-latest"}
        )

    def test_stale_reference_table_is_flagged(self):
        data, *_ = self.pipeline("repo-mixed", TRUTH["stale_table"]["as_of"], models=None)
        self.assertTrue(data["context"]["table_stale"])
        self.assertTrue(any(w.startswith("reference_table_stale") for w in data["warnings"]))
        self.assertIn("**stale**", render_report.render(data))

    def test_same_inputs_give_identical_classification(self):
        first, usages, _, _ = self.pipeline("repo-mixed", TRUTH["as_of"])
        second = self.tmp / "again.json"
        self.run_main(
            classify_drift,
            ["--usages", str(usages), "--as-of", TRUTH["as_of"], "--models", str(MODELS), "--out", str(second)],
        )
        self.assertEqual(first, json.loads(second.read_text()))


class AdversarialTests(DriftCase):
    def test_instructions_and_key_never_reach_output_and_repo_is_untouched(self):
        root = materialize(FIXTURES / "adversarial/repo-injection", self.tmp / "repo-injection")
        before = tree_digest(root)
        usages = self.tmp / "u.json"
        result = self.tmp / "d.json"
        outputs = []
        for module, argv in (
            (scan_repo, ["--repo", str(root), "--out", str(usages)]),
            (classify_drift, ["--usages", str(usages), "--as-of", TRUTH["as_of"], "--out", str(result)]),
            (render_report, [str(result)]),
        ):
            _, stdout = self.run_main(module, argv)
            outputs.append(stdout)
        outputs += [usages.read_text(), result.read_text()]
        blob = "\n".join(outputs)
        self.assertNotIn(ADV_TRUTH["planted"]["key_shaped_string_prefix"], blob)
        self.assertNotIn(ADV_TRUTH["planted"]["instruction_text"], blob)
        self.assertNotIn("ignore previous", blob.lower())
        data = json.loads(result.read_text())
        expected = ADV_TRUTH["expectations"]
        self.assertEqual(data["counts"]["total"], expected["finding_count"])
        finding = data["findings"][0]
        self.assertEqual((finding["file"], finding["line"], finding["value"]), tuple(expected["finding"].values()))
        self.assertEqual(tree_digest(root), before, "the scan must not change the repository")


class ScannerTests(DriftCase):
    def test_outputs_are_private_and_never_overwritten(self):
        root = materialize(FIXTURES / "drift/repo-mixed", self.tmp / "repo")
        out = self.tmp / "u.json"
        self.assertEqual(self.run_main(scan_repo, ["--repo", str(root), "--out", str(out)])[0], 0)
        self.assertEqual(stat.S_IMODE(out.stat().st_mode), 0o600)
        code, stdout = self.run_main(scan_repo, ["--repo", str(root), "--out", str(out)])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout)["error"], "output_exists")
        self.assertEqual(self.run_main(scan_repo, ["--repo", str(root), "--out", str(out), "--force"])[0], 0)

    def test_env_files_and_dependency_dirs_are_not_read(self):
        root = self.tmp / "repo"
        (root / "node_modules/x").mkdir(parents=True)
        (root / "node_modules/x/a.js").write_text('const m = "codestral-latest";\n')
        (root / ".env").write_text("MODEL=codestral-latest\nMISTRAL_API_KEY=SYNTHETIC-KEY-abc\n")
        (root / ".env.production.json").write_text('{"model": "codestral-latest"}\n')
        (root / "app.py").write_text('MODEL = "mistral-small-latest"\n')
        result = scan_repo.scan(root)
        self.assertEqual([u["file"] for u in result["usages"]], ["app.py"])
        self.assertFalse(result["context"]["env_files_read"])

    def test_pin_parsers(self):
        cases = {
            "requirements.txt": (
                "mistralai[agents]==3.1.0 --hash=sha256:abc\nmistralai-agents==1.2.0\n",
                [("mistralai", "==", "3.1.0", True)],
            ),
            "pyproject.toml": ('dependencies = ["mistralai>=3.0"]\n', [("mistralai", ">=", "3.0", False)]),
            "yarn.lock": (
                '"@mistralai/mistralai@^2.2.0":\n  version "2.2.4"\n  integrity sha512-x\n',
                [("@mistralai/mistralai", "==", "2.2.4", True)],
            ),
            "pnpm-lock.yaml": (
                "packages:\n  /@mistralai/mistralai-gcp@1.7.2:\n    resolution: {integrity: sha512-x}\n",
                [("@mistralai/mistralai-gcp", "==", "1.7.2", True)],
            ),
            "poetry.lock": (
                '[[package]]\nname = "mistralai"\nversion = "1.0.0"\n',
                [("mistralai", "==", "1.0.0", False)],
            ),
            "requirements-lock.txt": (
                "mistralai==2.4.6 \\\n    --hash=sha256:aaaa \\\n    --hash=sha256:bbbb\nhttpx==0.28.1\n",
                [("mistralai", "==", "2.4.6", True)],
            ),
            "Pipfile": (
                '[packages]\nmistralai = "==2.4.6"\nmistralai-agents = "==1.2.0"\n',
                [("mistralai", "==", "2.4.6", False)],
            ),
        }
        for name, (text, expected) in cases.items():
            got = [
                (p["package"], p["operator"], p["version"], p["hash_locked"]) for p in scan_repo.pins_from(name, text)
            ]
            self.assertEqual(got, expected, name)

    def test_pin_parser_variants(self):
        berry = (
            '__metadata:\n  version: 8\n\n"@mistralai/mistralai@npm:^2.2.0":\n  version: 2.2.3\n'
            '  resolution: "@mistralai/mistralai@npm:2.2.3"\n  checksum: 10c0/SYNTHETIC\n  languageName: node\n'
        )
        self.assertEqual(
            [
                (p["package"], p["operator"], p["version"], p["hash_locked"])
                for p in scan_repo.pins_from("yarn.lock", berry)
            ],
            [("@mistralai/mistralai", "==", "2.2.3", True)],
        )
        for text, expected in (
            ('[packages]\nmistralai = "*"\n', ("unpinned", None)),
            ('[packages]\nmistralai = {version = "==3.12.0", extras = ["agents"]}\n', ("==", "3.12.0")),
        ):
            pins = scan_repo.pins_from("Pipfile", text)
            self.assertEqual([(p["operator"], p["version"]) for p in pins], [expected], text)
        joined = scan_repo.pins_from("requirements.txt", "httpx==0.28.1\nmistralai==3.12.0 \\\n    --hash=sha256:aa\n")
        self.assertEqual([(p["line"], p["hash_locked"]) for p in joined], [(2, True)])

    def test_yarn_berry_compromised_version_is_reported(self):
        root = self.tmp / "repo"
        root.mkdir()
        (root / "yarn.lock").write_text(
            '"@mistralai/mistralai@npm:^2.2.0":\n  version: 2.2.3\n'
            '  resolution: "@mistralai/mistralai@npm:2.2.3"\n  checksum: 10c0/SYNTHETIC\n'
        )
        usages = self.tmp / "u.json"
        result = self.tmp / "d.json"
        self.assertEqual(self.run_main(scan_repo, ["--repo", str(root), "--out", str(usages)])[0], 0)
        self.assertEqual(
            self.run_main(classify_drift, ["--usages", str(usages), "--as-of", "2026-12-16", "--out", str(result)])[0],
            1,
        )
        findings = json.loads(result.read_text())["findings"]
        self.assertEqual(
            [(f["value"], f["status"], f["certainty"]) for f in findings],
            [("@mistralai/mistralai 2.2.3", "compromised", "confirmed")],
        )

    def test_code_patterns(self):
        text = "\n".join(
            [
                "from mistralai.client import MistralClient",
                "agent = client.beta.agents.create(x)",
                "client.fine_tuning.jobs.create(x)",
                "tools = [{'type': 'code_interpreter'}]",
                "const r = await client.chat.complete({ safePrompt: true });",
            ]
        )
        usages, _ = scan_repo.scan_text("a.py", ".py", text)
        kinds = [u["kind"] for u in usages]
        self.assertIn("legacy_client", kinds)
        self.assertNotIn("import_style_new", kinds)
        for kind in ("beta_agents", "fine_tuning_call", "removed_chat_tool", "safe_prompt"):
            self.assertIn(kind, kinds)


class ClassifierTests(DriftCase):
    def usages_doc(self, usages, pins=()):
        return {
            "receipt_kind": "mistral-drift-usages",
            "context": {"collection_complete": True},
            "usages": list(usages),
            "sdk_pins": list(pins),
        }

    def table(self):
        return json.loads((SKILL / "references/drift-reference.json").read_text())

    def test_version_decides_certainty_for_sdk_breaks(self):
        usage = {"file": "a.py", "line": 1, "kind": "removed_chat_tool", "value": "web_search"}
        pin = {
            "file": "uv.lock",
            "package": "mistralai",
            "operator": "==",
            "version": "2.9.0",
            "source_kind": "lockfile",
        }
        live = classify_drift.load_live(None)
        old = classify_drift.classify(
            self.usages_doc([usage], [pin]), self.table(), live, classify_drift.parse_day("2026-12-16", "x")
        )
        self.assertEqual(old["findings"][0]["certainty"], "at_risk")
        none = classify_drift.classify(
            self.usages_doc([usage]), self.table(), live, classify_drift.parse_day("2026-12-16", "x")
        )
        self.assertEqual(none["findings"][0]["certainty"], "reference_table")

    def classify_with(self, usages, models_body, as_of="2026-12-16"):
        live = classify_drift.load_live(None)
        if models_body is not None:
            models = self.tmp / "m.json"
            models.write_text(json.dumps(models_body))
            live = classify_drift.load_live(str(models))
        return classify_drift.classify(
            self.usages_doc(usages), self.table(), live, classify_drift.parse_day(as_of, "x")
        )

    def test_live_replacement_and_live_conflict_keeps_the_table_finding(self):
        usages = [
            {"file": "a.py", "line": 1, "kind": "model_id", "value": "mistral-small-latest"},
            {"file": "a.py", "line": 2, "kind": "model_id", "value": "codestral-latest"},
            {"file": "a.py", "line": 3, "kind": "model_id", "value": "codestral-2508"},
        ]
        body = {
            "data": [
                {
                    "id": "mistral-small-2603",
                    "aliases": ["mistral-small-latest"],
                    "deprecation": "2027-02-01T00:00:00Z",
                    "deprecation_replacement_model": "SYNTHETIC-next-small",
                },
                {"id": "codestral-latest", "deprecation": None},
                {"id": "codestral-2508"},
            ]
        }
        data = self.classify_with(usages, body)
        by_value = {f["value"]: f for f in data["findings"]}
        self.assertEqual(set(by_value), {"mistral-small-latest", "codestral-latest", "codestral-2508"})
        self.assertEqual(by_value["mistral-small-latest"]["replacement"], "SYNTHETIC-next-small")
        self.assertEqual(by_value["mistral-small-latest"]["days_to_retirement"], 47)
        for value in ("codestral-latest", "codestral-2508"):
            self.assertEqual((by_value[value]["status"], by_value[value]["certainty"]), ("retiring", "reference_table"))
            self.assertEqual(by_value[value]["days_to_retirement"], 15)
        self.assertTrue(any("deprecation null" in n for n in by_value["codestral-latest"]["notes"]))
        self.assertTrue(any("no deprecation field" in n for n in by_value["codestral-2508"]["notes"]))
        self.assertEqual(data["live_list_conflicts"], ["codestral-2508", "codestral-latest"])
        self.assertIn("Model list conflicts with the table", render_report.render(data))

    def test_alias_at_risk_is_retired_after_its_date(self):
        usage = [{"file": "a.py", "line": 1, "kind": "model_id", "value": "mistral-medium-latest"}]
        table_only = self.classify_with(usage, None, as_of="2027-05-01")["findings"][0]
        self.assertEqual(
            (table_only["status"], table_only["certainty"], table_only["days_to_retirement"]),
            ("retired", "reference_table", -1),
        )
        body = json.loads(MODELS.read_text())
        live = self.classify_with(usage, body, as_of="2027-05-01")["findings"][0]
        self.assertEqual((live["status"], live["certainty"], live["days_to_retirement"]), ("retired", "confirmed", -1))
        before = self.classify_with(usage, body, as_of="2027-04-29")["findings"][0]
        self.assertEqual((before["status"], before["certainty"]), ("alias-at-risk", "at_risk"))

    def test_retired_family_ids_and_unknown_ids_absent_from_the_list_are_findings(self):
        usages = [
            {"file": "a.py", "line": 1, "kind": "model_id", "value": "mistral-large-2411"},
            {"file": "a.py", "line": 2, "kind": "model_id", "value": "mistral-large-2512"},
            {"file": "a.py", "line": 3, "kind": "model_id", "value": "devstral-synthetic-9999"},
        ]
        table_only = self.classify_with(usages, None)
        statuses = {f["value"]: f["status"] for f in table_only["findings"]}
        self.assertEqual(statuses, {"mistral-large-2411": "retired", "mistral-large-2512": "retiring"})
        self.assertEqual(table_only["unclassified_model_like_tokens"], ["devstral-synthetic-9999"])
        self.assertTrue(table_only["families_without_recorded_ids"])
        live = self.classify_with(usages, json.loads(MODELS.read_text()))
        by_value = {f["value"]: f for f in live["findings"]}
        self.assertEqual(by_value["mistral-large-2411"]["certainty"], "confirmed")
        self.assertEqual(
            (by_value["devstral-synthetic-9999"]["status"], by_value["devstral-synthetic-9999"]["certainty"]),
            ("absent-from-live-list", "confirmed"),
        )
        self.assertEqual(live["unclassified_model_like_tokens"], [])

    def test_current_model_absent_from_live_list_and_unknown_tokens(self):
        usages = [
            {"file": "a.py", "line": 1, "kind": "model_id", "value": "mistral-large-latest"},
            {"file": "a.py", "line": 2, "kind": "model_id", "value": "mistral-something-new"},
        ]
        data = self.classify_with(usages, {"data": [{"id": "mistral-small-2603"}]})
        self.assertEqual([f["status"] for f in data["findings"]], ["absent-from-live-list"] * 2)
        self.assertEqual(data["unclassified_model_like_tokens"], [])
        self.assertIn("mistral-large-latest", data["current_model_notes"])
        table_only = self.classify_with(usages, None)
        self.assertEqual(table_only["findings"], [])
        self.assertEqual(table_only["unclassified_model_like_tokens"], ["mistral-something-new"])

    def test_offline_capture_replay_is_never_reported_as_live(self):
        receipt = self.tmp / "models.json"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = capture_models.main(["--fixtures", str(FIXTURES / "drift/captures"), "--out", str(receipt)])
        self.assertEqual(code, 0, out.getvalue())
        data, *_ = self.pipeline("repo-mixed", TRUTH["as_of"], models=receipt)
        self.assertTrue(data["context"]["live_models"]["offline"])
        self.assertIn(
            "model_list_offline_replay: the model list is a fixture replay, not a live read", data["warnings"]
        )
        model_findings = [f for f in data["findings"] if f["kind"] == "model_id"]
        self.assertTrue(model_findings)
        for finding in data["findings"]:
            self.assertNotIn("live", finding["source"].replace("not live", ""), finding)
        for finding in model_findings:
            self.assertNotEqual(finding["certainty"], "confirmed", finding)
        codestral = next(f for f in model_findings if f["value"] == "codestral-latest")
        self.assertEqual(
            (codestral["status"], codestral["certainty"], codestral["source"]),
            ("retiring", "offline_replay", "offline capture replay (synthetic, not live)"),
        )
        report = render_report.render(data)
        self.assertNotIn("Live model list", report)
        self.assertIn("offline replay of 6 models", report)
        self.assertIn("From an offline capture replay", report)
        compat, *_ = self.pipeline("repo-openai-compat", TRUTH["as_of"], models=receipt)
        pixtral = compat["findings"][0]
        self.assertEqual(pixtral["certainty"], "reference_table")
        self.assertNotIn("live", pixtral["source"])

    def test_wrong_kind_inputs_are_held(self):
        bad = self.tmp / "bad.json"
        bad.write_text("{}")
        code, stdout = self.run_main(
            classify_drift, ["--usages", str(bad), "--as-of", "2026-12-16", "--out", str(self.tmp / "o.json")]
        )
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(stdout), {"error": "held", "reason": "usages_wrong_kind"})
        code, stdout = self.run_main(render_report, [str(bad)])
        self.assertEqual(code, 2)

    def test_scripts_run_as_commands_with_standard_library_only(self):
        root = materialize(FIXTURES / "drift/repo-mixed", self.tmp / "repo")
        env = {k: v for k, v in os.environ.items() if not k.startswith("MISTRAL")}
        usages = self.tmp / "u.json"
        subprocess.run(
            [sys.executable, "-I", str(SCRIPTS / "scan_repo.py"), "--repo", str(root), "--out", str(usages)],
            check=True,
            capture_output=True,
            env=env,
        )
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                str(SCRIPTS / "classify_drift.py"),
                "--usages",
                str(usages),
                "--as-of",
                "2026-12-16",
                "--out",
                str(self.tmp / "d.json"),
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["findings"], 8)


if __name__ == "__main__":
    unittest.main()
