"""Run CI-tooling Node unit suites in the Python CI lane.

These suites test tooling that CI speed and CI-register changes depend on:
the run-cost baseline collector, the swallows-register refresh tool, the
changed-scope local check runner with its path policy, and the commit-subject
rules shared by the local hook and the pull request title check. They run here rather than as workflow steps because the Python test job
already installs the root Node dependencies, and every added workflow step has
to be re-bound in the register the second suite maintains.
"""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUITES = (
    "scripts/ci/measure-ci-runs.test.mjs",
    "scripts/refresh-ci-correctness-swallows.test.mjs",
    "scripts/ci/check-changed.test.mjs",
    "scripts/ci/commit-rules.test.mjs",
)


class CiNodeScriptSuites(unittest.TestCase):
    def test_each_suite_exists_and_passes(self) -> None:
        for suite in SUITES:
            with self.subTest(suite=suite):
                self.assertTrue((ROOT / suite).is_file(), suite)
                result = subprocess.run(
                    ["node", "--test", suite],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=120,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn("# fail 0", result.stdout)
                self.assertNotIn("# pass 0", result.stdout)


if __name__ == "__main__":
    unittest.main()
