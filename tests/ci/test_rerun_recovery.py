"""A rerun of the title check sees the live title, and skill-conform never cancels on main."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
VALIDATE = yaml.safe_load((ROOT / ".github/workflows/validate-plugins.yml").read_text())
CONFORM = yaml.safe_load((ROOT / ".github/workflows/skill-conform.yml").read_text())
TITLE_JOB = VALIDATE["jobs"]["commit-scope-check"]
TITLE_SCRIPT = next(
    step["with"]["script"] for step in TITLE_JOB["steps"] if "with" in step and "script" in step["with"]
)

# Runs the workflow's own inline script with stand-ins for the three objects
# actions/github-script provides, and prints what it reported.
DRIVER = r"""
const [script, scenarioText] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const scenario = JSON.parse(scenarioText);
const out = { failed: null, info: [], warnings: [], asked: [] };
const core = {
  info: (m) => out.info.push(m),
  warning: (m) => out.warnings.push(m),
  setFailed: (m) => { out.failed = m; },
};
const context = {
  eventName: scenario.eventName,
  repo: { owner: 'o', repo: 'r' },
  payload: scenario.eventTitle === undefined ? {} : { pull_request: { number: 7, title: scenario.eventTitle } },
};
const github = { rest: { pulls: { get: async (args) => {
  out.asked.push(args);
  if (scenario.liveTitle === undefined) throw new Error('boom');
  return { data: { title: scenario.liveTitle } };
} } } };
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
new AsyncFunction('github', 'context', 'core', 'require', script)(github, context, core, require)
  .then(() => process.stdout.write(JSON.stringify(out)))
  .catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
"""

GOOD = "fix(ci): start the publish workflow only for completions on main"
BAD = "Update stuff"


def run_title_check(**scenario):
    node = shutil.which("node")
    assert node, "node is required to run the workflow's title script"
    result = subprocess.run(
        [node, "-e", DRIVER],
        input=json.dumps([TITLE_SCRIPT, json.dumps(scenario)]),
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


class TitleCheckTests(unittest.TestCase):
    def test_a_retitled_pull_request_passes_on_a_rerun(self):
        out = run_title_check(eventName="pull_request", eventTitle=BAD, liveTitle=GOOD)
        self.assertIsNone(out["failed"], out)
        self.assertEqual(out["asked"], [{"owner": "o", "repo": "r", "pull_number": 7}])

    def test_a_title_made_invalid_after_the_run_started_fails(self):
        out = run_title_check(eventName="pull_request", eventTitle=GOOD, liveTitle=BAD)
        self.assertIn("not a Conventional Commit", out["failed"])

    def test_when_the_live_read_fails_the_event_title_is_checked(self):
        bad = run_title_check(eventName="pull_request", eventTitle=BAD)
        self.assertIn("not a Conventional Commit", bad["failed"])
        self.assertEqual(len(bad["warnings"]), 1)
        good = run_title_check(eventName="pull_request", eventTitle=GOOD)
        self.assertIsNone(good["failed"], good)
        self.assertEqual(len(good["warnings"]), 1)

    def test_an_unregistered_scope_in_the_live_title_fails(self):
        out = run_title_check(
            eventName="pull_request", eventTitle=GOOD, liveTitle="fix(not-a-real-area): something specific"
        )
        self.assertIn("not a known area", out["failed"])

    def test_a_push_to_main_has_no_title_and_asks_nothing(self):
        out = run_title_check(eventName="push")
        self.assertIsNone(out["failed"], out)
        self.assertEqual(out["asked"], [])

    def test_the_job_can_read_pull_requests_and_write_nothing(self):
        self.assertEqual(TITLE_JOB["permissions"], {"contents": "read", "pull-requests": "read"})


class ConformConcurrencyTests(unittest.TestCase):
    def test_skill_conform_never_cancels_a_run_on_main(self):
        self.assertEqual(
            CONFORM["concurrency"],
            {
                "group": "skill-conform-${{ github.workflow }}-${{ github.ref }}",
                "cancel-in-progress": "${{ github.ref != 'refs/heads/main' }}",
            },
        )

    def test_the_required_workflow_follows_the_same_rule(self):
        self.assertEqual(VALIDATE["concurrency"]["cancel-in-progress"], "${{ github.ref != 'refs/heads/main' }}")


if __name__ == "__main__":
    unittest.main()
