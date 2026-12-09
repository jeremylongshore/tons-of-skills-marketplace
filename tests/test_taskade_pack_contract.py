"""Regression contract for the public Taskade operator pack."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins" / "saas-packs" / "taskade-pack"
SKILLS = PACK / "skills"

EXPECTED_SKILLS = {
    "taskade-common-errors",
    "taskade-core-workflow-a",
    "taskade-core-workflow-b",
    "taskade-deploy-integration",
    "taskade-hello-world",
    "taskade-install-auth",
    "taskade-rate-limits",
    "taskade-webhooks-events",
}

WEBHOOK_EVENTS = (
    "task.due",
    "task.assigned",
    "comment.created",
    "project.created",
    "project.assigned",
    "project.joined",
)


class TaskadePackContractTest(unittest.TestCase):
    def setUp(self) -> None:
        self.skill_files = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertEqual(EXPECTED_SKILLS, {path.parent.name for path in self.skill_files})
        manifest = json.loads((PACK / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.expected_version = manifest["version"]

    def test_all_skills_have_release_metadata_and_official_references(self) -> None:
        headings = set()
        for skill_file in self.skill_files:
            with self.subTest(skill=skill_file.parent.name):
                body = skill_file.read_text(encoding="utf-8")
                self.assertIn(f"version: {self.expected_version}", body)
                self.assertIn("allowed-tools: Read, Glob, Grep, WebFetch, Write, Edit", body)
                self.assertIn("Use when", body)
                self.assertIn("Trigger with", body)
                self.assertIn("argument-hint:", body)
                for section in (
                    "## Tool Discipline",
                    "## Current Contract",
                    "## Authentication",
                    "## Approval Boundaries",
                    "## Error Handling",
                    "## Examples",
                ):
                    self.assertIn(section, body)

                heading = re.search(r"^# (.+)$", body, re.MULTILINE)
                self.assertIsNotNone(heading)
                headings.add(heading.group(1))

                reference = skill_file.parent / "references" / "official-docs.md"
                self.assertTrue(reference.is_file())
                reference_body = reference.read_text(encoding="utf-8")
                self.assertIn("2026-12-09", reference_body)
                self.assertGreaterEqual(reference_body.count("https://www.taskade.com"), 10)

        self.assertEqual(len(self.skill_files), len(headings))

    def test_no_secret_logging_or_invented_contracts(self) -> None:
        markdown = "\n".join(path.read_text(encoding="utf-8") for path in PACK.rglob("*.md"))
        self.assertNotRegex(
            markdown, re.compile(r"(?:print|log).{0,24}(?:TASKADE_TOKEN|tskdp_[A-Za-z0-9])", re.IGNORECASE)
        )
        self.assertNotRegex(markdown, re.compile(r"tskdp_[A-Za-z0-9]{8,}"))
        for invented in ("task.created", "X-Taskade-Signature-V3", "per token per minute"):
            with self.subTest(invented=invented):
                self.assertNotIn(invented, markdown)

    def test_current_taskade_contracts_are_preserved(self) -> None:
        auth = (SKILLS / "taskade-install-auth" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("start with `tskdp_`", auth)
        self.assertIn("https://www.taskade.com/oauth2/authorize", auth)
        self.assertIn("https://www.taskade.com/oauth2/token", auth)
        self.assertIn("https://www.taskade.com/mcp", auth)
        self.assertIn("`--legacy`", auth)

        limits = (SKILLS / "taskade-rate-limits" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("40 requests per 60 seconds for each IP address", limits)
        self.assertIn("`RateLimit-Remaining`", limits)
        self.assertIn("`Retry-After`", limits)

        webhooks = (SKILLS / "taskade-webhooks-events" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`X-Taskade-Signature-V2`", webhooks)
        self.assertIn("`<timestamp>.<raw body>`", webhooks)
        self.assertIn("5 minutes", webhooks)
        self.assertIn("402 PAYMENT_REQUIRED", webhooks)
        for event in WEBHOOK_EVENTS:
            with self.subTest(event=event):
                self.assertIn(f"`{event}`", webhooks)

        tasks = (SKILLS / "taskade-core-workflow-a" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("1 to 20 tasks", tasks)
        self.assertIn("`placement`", tasks)
        self.assertIn("option ID, not the label", tasks)

        agents = (SKILLS / "taskade-core-workflow-b" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("spends AI credits", agents)
        self.assertIn("`confirm: true`", agents)


if __name__ == "__main__":
    unittest.main()
