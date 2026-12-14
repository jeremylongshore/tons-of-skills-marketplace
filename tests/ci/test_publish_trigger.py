"""The publish workflow starts only for completions on main, and its guard is unchanged."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/publish-changed-packages.yml").read_text())


class PublishTriggerTests(unittest.TestCase):
    def test_only_main_completions_of_the_required_workflow_start_it(self):
        # PyYAML's YAML 1.1 resolver reads the Actions key `on` as True.
        triggers = WORKFLOW.get("on", WORKFLOW.get(True))
        self.assertEqual(list(triggers), ["workflow_run"])
        self.assertEqual(
            triggers["workflow_run"],
            {"workflows": ["Validate Plugins"], "types": ["completed"], "branches": ["main"]},
        )

    def test_the_guard_still_checks_event_branch_and_conclusion(self):
        # The branch filter matches a branch NAME, so a fork branch called main passes it.
        condition = " ".join(WORKFLOW["jobs"]["guard"]["if"].split())
        self.assertEqual(
            condition,
            "github.event.workflow_run.event == 'push' && "
            "github.event.workflow_run.head_branch == 'main' && "
            "github.event.workflow_run.conclusion == 'success'",
        )

    def test_a_running_publish_is_never_cancelled_by_a_newer_one(self):
        self.assertEqual(WORKFLOW["concurrency"], {"group": "npm-publish-main", "cancel-in-progress": False})

    def test_every_later_job_depends_on_the_guard(self):
        jobs = WORKFLOW["jobs"]
        for name, job in jobs.items():
            if name == "guard":
                continue
            needs = job.get("needs", [])
            needs = [needs] if isinstance(needs, str) else needs
            reaches_guard = "guard" in needs or any("guard" in _as_list(jobs[n].get("needs", [])) for n in needs)
            self.assertTrue(reaches_guard, f"{name} can run without the guard")


class RegistryCheckTests(unittest.TestCase):
    def test_registry_check_suite_passes(self):
        # Every lookup in the suite is injected; it makes no network request.
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required for the registry check tests")
        result = subprocess.run(
            [node, "--test", "scripts/publish-registry-check.test.mjs"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-3000:] + result.stderr[-2000:])

    def test_the_job_list_comes_only_from_the_registry_check(self):
        step = next(s for s in WORKFLOW["jobs"]["detect"]["steps"] if s.get("id") == "build")
        script = step["run"]
        self.assertIn("jq -c '.publish' /tmp/registry-check.json > /tmp/packages.json", script)
        self.assertEqual(script.count("> /tmp/packages.json"), 1)
        self.assertLess(
            script.index("node scripts/publish-candidate-report.mjs"),
            script.index("node scripts/publish-registry-check.mjs /tmp/publish-report.json"),
        )


def _as_list(value):
    return [value] if isinstance(value, str) else list(value)


if __name__ == "__main__":
    unittest.main()
