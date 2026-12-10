"""Both agent hosts call the one session-start pre-flight, and its own tests pass."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = "scripts/hooks/session-start.mjs"


def session_start_commands(path: str) -> list[str]:
    groups = json.loads((ROOT / path).read_text())["hooks"]["SessionStart"]
    return [hook["command"] for group in groups for hook in group["hooks"]]


class SessionStartHookTests(unittest.TestCase):
    def test_adapter_suite_passes(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "node is required for the session-start adapter tests")
        result = subprocess.run(
            [node, "--test", "scripts/hooks/session-start.test.mjs"],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=300,
        )
        self.assertEqual(result.returncode, 0, result.stdout[-4000:] + result.stderr[-2000:])

    def test_claude_code_calls_the_adapter_and_nothing_bypasses_it(self):
        commands = session_start_commands(".claude/settings.json")
        calls = [c for c in commands if ADAPTER in c]
        self.assertEqual(len(calls), 1, commands)
        self.assertTrue(calls[0].startswith(f"node {ADAPTER} --host claude || echo "), calls[0])
        # If the script itself cannot start, the session must be told that, not shown a pass or a finding.
        self.assertIn("COULD NOT RUN", calls[0])
        self.assertIn("This is not a pass", calls[0])
        self.assertNotIn("FAILED", calls[0])
        self.assertFalse([c for c in commands if "check-mcp-plaintext-creds" in c], commands)

    def test_codex_calls_the_adapter_from_the_repository_root(self):
        commands = session_start_commands(".codex/hooks.json")
        calls = [c for c in commands if ADAPTER in c]
        self.assertEqual(calls, [f'node "$(git rev-parse --show-toplevel)/{ADAPTER}" --host codex'])
        self.assertIn("bd codex-hook SessionStart", commands)

    def test_codex_entry_has_a_short_deadline(self):
        groups = json.loads((ROOT / ".codex/hooks.json").read_text())["hooks"]["SessionStart"]
        entry = next(h for g in groups for h in g["hooks"] if ADAPTER in h["command"])
        self.assertEqual(entry["type"], "command")
        self.assertLessEqual(entry["timeout"], 10)


if __name__ == "__main__":
    unittest.main()
