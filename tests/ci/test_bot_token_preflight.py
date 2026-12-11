"""The bot-token pre-flight names a bad token, and the three jobs that need it use it."""

from __future__ import annotations

import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/ci/bot-token-preflight.sh"
WORKFLOWS = ROOT / ".github/workflows"
JOBS = {
    "update-npm-stats.yml": "update",
    "promote-curated.yml": "promote",
    "sync-external.yml": "sync",
}
TOKEN = "fixture-token-never-real-0123456789"

# Stands in for curl. Records its arguments and the header it was given on
# standard input, then answers as FAKE_CURL_* say.
FAKE_CURL = r"""#!/usr/bin/env bash
printf '%s\n' "$@" > "$FAKE_CURL_DIR/argv"
cat > "$FAKE_CURL_DIR/stdin"
if [ -n "${FAKE_CURL_EXIT:-}" ]; then exit "$FAKE_CURL_EXIT"; fi
printf 'HTTP/2 %s\r\n' "$FAKE_CURL_STATUS"
if [ -n "${FAKE_CURL_EXPIRY:-}" ]; then
  printf 'GitHub-Authentication-Token-Expiration: %s\r\n' "$FAKE_CURL_EXPIRY"
fi
printf '\r\n'
printf 'preflight-status:%s\n' "$FAKE_CURL_STATUS"
"""


class PreflightScriptTests(unittest.TestCase):
    def run_preflight(self, *, token=TOKEN, status="200", expiry="", curl_exit=""):
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "curl"
            fake.write_text(FAKE_CURL)
            fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            env = {
                "PATH": f"{directory}:/usr/bin:/bin",
                "GITHUB_REPOSITORY": "example/repository",
                "BOT_PR_TOKEN": token,
                "FAKE_CURL_DIR": directory,
                "FAKE_CURL_STATUS": status,
                "FAKE_CURL_EXPIRY": expiry,
                "FAKE_CURL_EXIT": curl_exit,
            }
            result = subprocess.run(
                ["/usr/bin/env", "bash", str(SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            argv = (Path(directory) / "argv").read_text() if (Path(directory) / "argv").exists() else None
            stdin = (Path(directory) / "stdin").read_text() if (Path(directory) / "stdin").exists() else None
        self.assertNotIn(token or "\0", result.stdout + result.stderr)
        return result, argv, stdin

    def test_a_working_token_passes_and_is_sent_on_standard_input_only(self):
        result, argv, stdin = self.run_preflight()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("BOT_PR_TOKEN works for example/repository.", result.stdout)
        self.assertNotIn("::warning", result.stdout)
        self.assertNotIn("::error", result.stdout)
        self.assertNotIn(TOKEN, argv)
        self.assertEqual(stdin, f"Authorization: Bearer {TOKEN}\n")
        self.assertIn("https://api.github.com/repos/example/repository", argv)

    def test_a_missing_token_fails_by_name_without_asking_github(self):
        result, argv, _ = self.run_preflight(token="")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error title=BOT_PR_TOKEN is missing::", result.stdout)
        self.assertIsNone(argv)

    def test_an_expired_or_revoked_token_fails_by_name(self):
        result, _, _ = self.run_preflight(status="401")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error title=BOT_PR_TOKEN was rejected::", result.stdout)
        self.assertIn("expired or been revoked", result.stdout)

    def test_a_token_that_cannot_see_the_repository_fails_by_name(self):
        result, _, _ = self.run_preflight(status="404")
        self.assertEqual(result.returncode, 1)
        self.assertIn("::error title=BOT_PR_TOKEN cannot see this repository::", result.stdout)

    def test_no_clear_answer_is_reported_as_not_checked_and_does_not_block(self):
        for status in ("403", "429", "500", "503", "000"):
            with self.subTest(status=status):
                result, _, _ = self.run_preflight(status=status)
                self.assertEqual(result.returncode, 0)
                self.assertIn("::warning title=BOT_PR_TOKEN could not be checked::", result.stdout)
                self.assertIn("This is not a pass.", result.stdout)
                self.assertNotIn("BOT_PR_TOKEN works", result.stdout)

    def test_a_failed_request_is_reported_as_not_checked_and_does_not_block(self):
        result, _, _ = self.run_preflight(curl_exit="6")
        self.assertEqual(result.returncode, 0)
        self.assertIn("curl exit 6", result.stdout)
        self.assertIn("This is not a pass.", result.stdout)
        self.assertNotIn("BOT_PR_TOKEN works", result.stdout)

    def test_an_expiry_far_away_is_printed_and_a_near_one_warns(self):
        far, _, _ = self.run_preflight(expiry="2099-01-01 00:00:00 UTC")
        self.assertEqual(far.returncode, 0)
        self.assertIn("It expires in", far.stdout)
        self.assertNotIn("::warning", far.stdout)
        soon = subprocess.run(
            ["date", "-u", "-d", "+5 days", "+%Y-%m-%d %H:%M:%S UTC"], capture_output=True, text=True, check=True
        ).stdout.strip()
        near, _, _ = self.run_preflight(expiry=soon)
        self.assertEqual(near.returncode, 0)
        self.assertIn("::warning title=BOT_PR_TOKEN expires soon::", near.stdout)
        self.assertIn("BOT_PR_TOKEN works", near.stdout)

    def test_an_unreadable_expiry_is_shown_as_given_and_does_not_fail(self):
        result, _, _ = self.run_preflight(expiry="sometime next year")
        self.assertEqual(result.returncode, 0)
        self.assertIn("GitHub reports this expiry: sometime next year", result.stdout)

    def test_the_script_needs_the_repository_name(self):
        result = subprocess.run(
            ["/usr/bin/env", "bash", str(SCRIPT)],
            env={"PATH": "/usr/bin:/bin", "BOT_PR_TOKEN": TOKEN},
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)


class WorkflowWiringTests(unittest.TestCase):
    def steps(self, name):
        workflow = yaml.safe_load((WORKFLOWS / name).read_text())
        return workflow["jobs"][JOBS[name]]["steps"]

    def test_each_job_checks_the_token_before_the_checkout_that_uses_it(self):
        for name in JOBS:
            with self.subTest(workflow=name):
                steps = self.steps(name)
                fetch, guard, checkout = steps[0], steps[1], steps[2]
                self.assertEqual(
                    fetch["with"],
                    {
                        "persist-credentials": False,
                        "path": ".preflight",
                        "sparse-checkout": "scripts/ci/bot-token-preflight.sh",
                        "sparse-checkout-cone-mode": False,
                    },
                )
                self.assertTrue(fetch["uses"].startswith("actions/checkout@"))
                self.assertEqual(guard["run"], "bash .preflight/scripts/ci/bot-token-preflight.sh")
                self.assertEqual(guard["env"], {"BOT_PR_TOKEN": "${{ secrets.BOT_PR_TOKEN }}"})
                self.assertNotIn("if", guard)
                self.assertNotIn("continue-on-error", guard)
                self.assertTrue(checkout["uses"].startswith("actions/checkout@"))
                self.assertEqual(checkout["with"]["token"], "${{ secrets.BOT_PR_TOKEN }}")

    def test_none_of_the_three_falls_back_to_the_built_in_token(self):
        for name in JOBS:
            with self.subTest(workflow=name):
                text = (WORKFLOWS / name).read_text()
                # The expression form. A comment may still describe the old fallback.
                self.assertNotIn("secrets.BOT_PR_TOKEN ||", text)
                self.assertNotIn("secrets.GITHUB_TOKEN || secrets.BOT_PR_TOKEN", text)

    def test_the_script_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
