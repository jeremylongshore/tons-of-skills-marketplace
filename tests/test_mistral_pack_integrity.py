"""Integrity of the Mistral 2.0.0 operator pack: exact operator set and byte-identical bundled clients."""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/mistral-pack"
CANONICAL = PACK / "shared/mistral_api.py"
OPERATORS = {
    "mistral-model-sdk-drift-auditor",
    "mistral-failure-triage",
    "mistral-spend-forensics",
    "mistral-batch-file-reconciler",
    "mistral-data-boundary-auditor",
}


def load_sync_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("mistral_sync_bundled", PACK / "shared/sync_bundled.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MistralPackIntegrityTests(unittest.TestCase):
    def test_sync_script_lists_exactly_the_prd_operators(self):
        self.assertEqual(set(load_sync_module().SKILLS), OPERATORS)
        self.assertEqual(len(load_sync_module().SKILLS), len(OPERATORS))

    def test_skill_folders_are_exactly_the_operators(self):
        actual = {p.parent.name for p in (PACK / "skills").glob("*/SKILL.md")}
        self.assertEqual(actual, OPERATORS)

    def test_every_operator_bundles_a_byte_identical_client(self):
        source = CANONICAL.read_bytes()
        for name in sorted(OPERATORS):
            bundled = PACK / "skills" / name / "scripts" / "mistral_api.py"
            self.assertTrue(bundled.is_file(), f"{name} has no bundled mistral_api.py")
            self.assertEqual(bundled.read_bytes(), source, f"{name} bundled client differs from shared/")

    def test_sync_check_mode_passes_and_writes_nothing(self):
        result = subprocess.run(
            [sys.executable, str(PACK / "shared/sync_bundled.py"), "--check"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
