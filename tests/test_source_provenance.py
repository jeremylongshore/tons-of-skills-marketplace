"""Exercise the real offline provenance CLI with isolated, disposable sources."""

import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "scripts/report-source-provenance.mjs"
STAMP = "2026-12-01T00:00:00Z"
PIN = "a" * 40
MIT = "MIT License\n\nFixture permission text; not a real upstream license.\n"
APACHE = "Apache License\nVersion 2.0, January 2004\nFixture only.\n"


def digest(value):
    return "sha256:" + hashlib.sha256(value).hexdigest()


class SourceProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="source-provenance-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "plugins/community/example"
        self.target.mkdir(parents=True)
        self.write(self.target / "LICENSE", MIT)
        self.write(self.target / "guide.md", "Fixture instructions.\n")
        self.author = {"name": "Fixture Author", "github": "fixture"}
        self.config = {
            "sources": [
                {
                    "name": "example",
                    "repo": "fixture/example",
                    "source_path": ".",
                    "branch": "main",
                    "target_path": "plugins/community/example",
                    "license": "MIT",
                    "author": self.author,
                    "include": ["**/*"],
                    "exclude": ["private/**"],
                }
            ]
        }
        self.lock = {
            "version": 1,
            "sources": {
                "example": {
                    "repo": "fixture/example",
                    "resolved_ref": PIN,
                    "locked_at": STAMP,
                    "files": {"LICENSE": digest(MIT.encode()), "guide.md": digest(b"upstream bytes")},
                }
            },
        }
        self.marker = {
            "synced_from": {"repo": "fixture/example", "path": ".", "branch": "main"},
            "last_sync": STAMP,
            "author": self.author,
            "license": "MIT",
            "files": ["LICENSE", "guide.md"],
            "files_synced": 2,
        }
        self.persist_inputs()
        self.capture()

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf8")

    def write_json(self, path, data):
        self.write(path, json.dumps(data, indent=2) + "\n")

    def persist_inputs(self):
        # JSON is a valid YAML subset; no fixture dependency on a YAML writer.
        self.write_json(self.root / "sources.yaml", self.config)
        self.write_json(self.root / "sources.lock.json", self.lock)
        self.write_json(self.target / ".source.json", self.marker)

    def capture(self, marker=None):
        script = """
            import {captureSourceObservation} from './scripts/report-source-provenance.mjs';
            const [root, markerPath] = process.argv.slice(1);
            console.log(JSON.stringify(captureSourceObservation(root, 'example', {
                observedAt: '2026-12-01T00:00:00Z', repositoryCommit: 'b'.repeat(40),
                ...(markerPath ? {markerPath} : {})
            })));
        """
        args = ["node", "--input-type=module", "-e", script, str(self.root)]
        if marker:
            args.append(marker)
        proc = subprocess.run(args, cwd=REPO, capture_output=True, text=True, timeout=15)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.manifest = json.loads(proc.stdout)
        self.save_manifest()

    def save_manifest(self):
        self.write_json(self.root / ".provenance/example.json", self.manifest)

    def report(self, code=0):
        proc = subprocess.run(
            ["node", str(TOOL), "--root", str(self.root), "--json"],
            cwd=REPO,
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout)

    def assert_incomplete(self, expected):
        report = self.report(2)
        self.assertEqual(report["execution_status"], "incomplete")
        codes = report["errors"] + [code for row in report["sources"] for code in row["findings"]]
        self.assertIn(expected, codes)
        self.assertFalse(report["rights_attestation"])
        return report

    def test_baseline_is_observation_not_upstream_parity_or_rights(self):
        report = self.report()
        row = report["sources"][0]
        self.assertEqual(row["status"], "observed")
        self.assertEqual(row["findings"], [])
        self.assertEqual(row["payload_snapshot"], "matches_observation")
        self.assertEqual(report["upstream_byte_parity"], "not_assessed")
        self.assertEqual(report["observation_commit_verification"], "not_performed")
        self.assertFalse(report["rights_attestation"])
        self.assertEqual(report["coverage"]["unrecorded_sources"], [])

    def test_changed_payload_is_advisory_drift_even_when_title_matches(self):
        self.write(self.target / "guide.md", "Different local instructions.\n")
        row = self.report()["sources"][0]
        self.assertEqual(row["status"], "needs_review")
        self.assertIn("STALE_MIRROR_OBSERVATION", row["findings"])
        self.assertEqual(row["payload_snapshot"], "drifted")

    def test_changed_license_reports_declaration_and_lock_conflicts(self):
        self.write(self.target / "LICENSE", APACHE)
        row = self.report()["sources"][0]
        self.assertIn("DECLARED_ROOT_LICENSE_CONFLICT", row["findings"])
        self.assertIn("LOCKED_LICENSE_BYTES_CONFLICT", row["findings"])
        self.assertEqual(row["license"]["observed_root_title"], "Apache-2.0")
        self.assertEqual(row["license"]["applicability"], "not_assessed")

    def test_known_license_conflict_remains_visible_after_capture(self):
        self.write(self.target / "LICENSE", APACHE)
        self.lock["sources"]["example"]["files"]["LICENSE"] = digest(APACHE.encode())
        self.persist_inputs()
        self.capture()
        row = self.report()["sources"][0]
        self.assertEqual(row["findings"], ["DECLARED_ROOT_LICENSE_CONFLICT"])
        self.assertEqual(row["payload_snapshot"], "matches_observation")

    def test_partial_coverage_and_missing_directory_are_explicit(self):
        source = dict(self.config["sources"][0], name="other")
        self.config["sources"].append(source)
        self.lock["sources"]["other"] = self.lock["sources"]["example"]
        self.persist_inputs()
        report = self.report()
        self.assertEqual(report["coverage"]["unrecorded_sources"], ["other"])
        self.assertEqual(report["sources"][0]["findings"], [])
        shutil.rmtree(self.root / ".provenance")
        self.assertEqual(self.report()["coverage"]["unrecorded_sources"], ["example", "other"])

    def test_schema_disallows_claimed_approval_and_extra_fields(self):
        for field, value in [("rights_review", "approved"), ("approval", True), ("observed_repository_commit", "main")]:
            with self.subTest(field=field):
                original = self.manifest.copy()
                self.manifest[field] = value
                self.save_manifest()
                self.assert_incomplete("INVALID_MANIFEST_SCHEMA_OR_NAME")
                self.manifest = original
        self.save_manifest()

    def test_missing_or_invalid_upstream_pin_and_hash(self):
        for pin in [None, "main", "a" * 39]:
            with self.subTest(pin=pin):
                self.lock["sources"]["example"]["resolved_ref"] = pin
                self.persist_inputs()
                self.assert_incomplete("INVALID_LOCK_COMMIT_OR_FILE_DIGESTS")
        self.lock["sources"]["example"]["resolved_ref"] = PIN
        self.lock["sources"]["example"]["files"]["guide.md"] = "sha256:no"
        self.persist_inputs()
        self.assert_incomplete("INVALID_LOCK_COMMIT_OR_FILE_DIGESTS")

    def test_registry_lock_set_mismatch(self):
        self.lock["sources"]["orphan"] = self.lock["sources"]["example"]
        self.persist_inputs()
        self.assert_incomplete("REGISTRY_LOCK_SET_MISMATCH")

    def test_reserved_schema_name_cannot_become_a_source_record(self):
        self.config["sources"][0]["name"] = "schema"
        self.lock["sources"]["schema"] = self.lock["sources"].pop("example")
        self.persist_inputs()
        self.assert_incomplete("DUPLICATE_OR_INVALID_SOURCE_NAME")

    def test_root_license_path_cannot_be_nested_with_either_separator(self):
        for value in ["LICENSE.txt/child", "LICENSE.txt\\child"]:
            with self.subTest(value=value):
                self.config["sources"][0]["license_path"] = value
                self.persist_inputs()
                self.assert_incomplete("INVALID_ROOT_LICENSE_PATH")

    def test_duplicate_json_keys_and_malformed_registry_are_sanitized(self):
        canary = "DO_NOT_PRINT_PRIVATE_INPUT"
        self.write(self.target / ".source.json", '{"secret":"' + canary + '","a":1,"a":2}')
        result = self.assert_incomplete("INVALID_OR_DUPLICATE_JSON")
        self.assertNotIn(canary, json.dumps(result))
        self.write(self.root / "sources.yaml", "sources: [ : " + canary)
        result = self.assert_incomplete("INVALID_SOURCE_REGISTRY")
        self.assertNotIn(canary, json.dumps(result))

    def test_marker_and_registry_identity_or_author_conflicts(self):
        self.marker["synced_from"]["repo"] = "different/owner"
        self.marker["author"] = {"name": "Other", "github": "other"}
        self.persist_inputs()
        findings = self.report()["sources"][0]["findings"]
        self.assertIn("REGISTRY_LOCK_MARKER_IDENTITY_CONFLICT", findings)
        self.assertIn("AUTHORSHIP_DECLARATION_CONFLICT", findings)

    def test_missing_file_or_license_is_incomplete(self):
        for name in ["guide.md", "LICENSE"]:
            with self.subTest(name=name):
                path = self.target / name
                original = path.read_bytes()
                path.unlink()
                self.assert_incomplete("UNREADABLE_OR_UNSAFE_FILE")
                path.write_bytes(original)

    def test_marker_cannot_add_unlocked_payload(self):
        self.marker["files"].append("private-canary")
        self.marker["files_synced"] += 1
        self.persist_inputs()
        self.assert_incomplete("LOCK_MARKER_FILE_SET_CONFLICT")

    def test_duplicate_marker_paths_refused(self):
        self.marker["files"] = ["LICENSE", "LICENSE", "guide.md"]
        self.marker["files_synced"] = 3
        self.persist_inputs()
        self.assert_incomplete("LOCK_MARKER_FILE_SET_CONFLICT")

    def test_traversal_and_absolute_payloads_refused(self):
        for name in ["../private-canary", "/etc/passwd", "nested/../../outside"]:
            with self.subTest(name=name):
                self.marker["files"] = ["LICENSE", name]
                self.lock["sources"]["example"]["files"] = {"LICENSE": digest(MIT.encode()), name: digest(b"x")}
                self.persist_inputs()
                self.assert_incomplete("UNSAFE_RELATIVE_PATH")

    def test_symlink_payload_and_parent_refused(self):
        guide = self.target / "guide.md"
        guide.unlink()
        guide.symlink_to(self.root / "sources.yaml")
        self.assert_incomplete("UNREADABLE_OR_UNSAFE_FILE")
        guide.unlink()
        self.write(guide, "Fixture instructions.\n")
        moved = self.root / "moved"
        self.target.rename(moved)
        self.target.symlink_to(moved, target_is_directory=True)
        self.assert_incomplete("UNREADABLE_OR_UNSAFE_FILE")

    def test_symlink_manifest_and_manifest_directory_refused(self):
        manifest_path = self.root / ".provenance/example.json"
        outside = self.root / "outside.json"
        manifest_path.rename(outside)
        manifest_path.symlink_to(outside)
        self.assert_incomplete("UNREADABLE_OR_UNSAFE_FILE")
        manifest_path.unlink()
        directory = self.root / ".provenance"
        directory.rmdir()
        other = self.root / "other-manifests"
        other.mkdir()
        directory.symlink_to(other, target_is_directory=True)
        self.assert_incomplete("UNSAFE_MANIFEST_DIRECTORY")

    def test_nested_marker_supported_but_outside_target_refused(self):
        nested = self.target / "subplugin"
        nested.mkdir()
        for name in ["LICENSE", "guide.md", ".source.json"]:
            (self.target / name).rename(nested / name)
        self.capture("plugins/community/example/subplugin/.source.json")
        self.assertEqual(self.report()["sources"][0]["status"], "observed")
        self.manifest["mirror"]["marker_path"] = "plugins/community/elsewhere/.source.json"
        self.save_manifest()
        self.assert_incomplete("MARKER_OUTSIDE_SOURCE_TARGET")

    def test_unknown_manifest_does_not_read_an_unconfigured_payload(self):
        self.manifest["source_name"] = "unknown"
        self.write_json(self.root / ".provenance/unknown.json", self.manifest)
        row = self.report()["sources"][1]
        self.assertEqual(row["findings"], ["UNCONFIGURED_SOURCE"])
        self.assertEqual(row["payload_snapshot"], "unavailable")

    def test_inspected_schema_cannot_relax_trusted_contract(self):
        self.write_json(self.root / ".provenance/schema.json", {"type": "object"})
        self.manifest["rights_review"] = "approved"
        self.save_manifest()
        self.assert_incomplete("INVALID_MANIFEST_SCHEMA_OR_NAME")

    def test_snapshot_hash_includes_prototype_named_paths(self):
        self.write(self.target / "__proto__", "first")
        self.marker["files"].append("__proto__")
        self.marker["files_synced"] = 3
        self.lock["sources"]["example"]["files"]["__proto__"] = digest(b"first")
        self.persist_inputs()
        self.capture()
        self.write(self.target / "__proto__", "second")
        self.assertEqual(self.report()["sources"][0]["payload_snapshot"], "drifted")

    def test_lock_key_reordering_is_not_drift_but_scoped_pin_change_is(self):
        self.lock["sources"]["example"] = dict(reversed(list(self.lock["sources"]["example"].items())))
        self.persist_inputs()
        self.assertEqual(self.report()["sources"][0]["findings"], [])
        self.lock["sources"]["example"]["resolved_ref"] = "c" * 40
        self.persist_inputs()
        findings = self.report()["sources"][0]["findings"]
        self.assertIn("STALE_UPSTREAM_OBSERVATION", findings)
        self.assertIn("STALE_SCOPE_OBSERVATION", findings)

    def test_report_does_not_write_or_echo_payload(self):
        def files():
            return {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        canary = "DO_NOT_PRINT_PRIVATE_PAYLOAD"
        self.write(self.target / "guide.md", canary)
        before = files()
        report = self.report()
        self.assertNotIn(canary, json.dumps(report))
        self.assertEqual(files(), before)

    def test_cli_usage_and_bad_argument(self):
        for args, expected in [(["--help"], 0), (["--root"], 2), (["--write"], 2)]:
            with self.subTest(args=args):
                result = subprocess.run(
                    ["node", str(TOOL), *args], cwd=REPO, capture_output=True, text=True, timeout=15
                )
                self.assertEqual(result.returncode, expected)


if __name__ == "__main__":
    unittest.main()
