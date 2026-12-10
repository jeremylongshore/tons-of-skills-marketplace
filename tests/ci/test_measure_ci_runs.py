"""Run the CI baseline collector's Node unit tests in the Python CI lane.

The collector is read-only, but later CI speed claims are measured against
its arithmetic, so that arithmetic is tested on every pull request. It runs
here rather than as its own workflow step because the Python test job
already has Node, and a step would add nothing but a second place to look.
"""

import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class MeasureCiRunsTests(unittest.TestCase):
    def test_collector_aggregation_unit_tests_pass(self) -> None:
        result = subprocess.run(
            ["node", "--test", "scripts/ci/measure-ci-runs.test.mjs"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("# fail 0", result.stdout)


if __name__ == "__main__":
    unittest.main()
