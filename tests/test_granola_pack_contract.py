"""Release contract for granola-pack 2.0.0: five operators, aligned metadata, retirement wiring.

The PRD (plugins/saas-packs/granola-pack/000-docs/, record 003, section 5) names which old slugs
each operator replaces and which seven retire without a successor. This test reads the PRD's
"Replaces:" lines and checks that the redirect registry and the README migration table agree with
them and with each other, so the three cannot drift apart.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins" / "saas-packs" / "granola-pack"
SKILLS = PACK / "skills"
PRD = PACK / "000-docs" / "003-PR-PRDC-granola-v2-operator-prd.md"
GENERATOR = ROOT / "plugins" / "saas-packs" / "scripts" / "generate-skill-db.py"
REDIRECTS = ROOT / "marketplace" / "src" / "data" / "skill-redirects.json"
CATALOG = ROOT / ".claude-plugin" / "marketplace.extended.json"
# Display version: plugin.json, the catalog entry and every SKILL.md carry it. The npm version in
# package.json moves separately (the auto-bump makes a patch there and a minor here), so only its
# major must agree.
VERSION = json.loads((PACK / ".claude-plugin" / "plugin.json").read_text())["version"]
AUTHOR = "Jeremy Longshore <jeremy@intentsolutions.io>"
OPERATORS = {
    "granola-commitment-ledger",
    "granola-crm-sync-auditor",
    "granola-workspace-exposure-auditor",
    "granola-consent-readiness",
    "granola-retention-desk",
}
REQUIRED_FIELDS = ("name", "description", "allowed-tools", "version", "author", "license", "compatibility", "tags")
REQUIRED_SECTIONS = (
    "## Overview",
    "## Prerequisites",
    "## Instructions",
    "## Output",
    "## Examples",
    "## Error Handling",
    "## Tests and evidence",
    "## Resources",
)


def frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise AssertionError("SKILL.md has no frontmatter block")
    fields: dict[str, str] = {}
    current = None
    for line in match.group(1).splitlines():
        top = re.match(r"^([A-Za-z][\w-]*):\s?(.*)$", line)
        if top:
            current = top.group(1)
            fields[current] = top.group(2).strip()
        elif current is not None:
            fields[current] = (fields[current] + " " + line.strip()).strip()
    return fields


def prd_replacements() -> tuple[dict[str, str], set[str]]:
    """(old slug -> operator) from each section 5.x "Replaces:" line, and the slugs retired without one."""
    text = PRD.read_text(encoding="utf-8")
    mapping: dict[str, str] = {}
    for block in re.split(r"(?m)^### ", text.split("## 5. Operators", 1)[1].split("## 6.", 1)[0])[1:]:
        heading = block.splitlines()[0]
        found = re.search(r"`(granola-[a-z-]+)`", heading)
        replaces = re.search(r"\*\*Replaces:\*\*\s*(.+?)(?:\n\n|\n\*\*|$)", block, re.DOTALL)
        if found and replaces:
            for slug in re.findall(r"[a-z][a-z-]+[a-z]", replaces.group(1).split("(", 1)[0]):
                mapping["granola-" + slug] = found.group(1)
    orphan_block = text.split("### Retired without a successor", 1)[1].split("## 6.", 1)[0]
    orphans = {
        "granola-" + slug
        for slug in re.findall(r"\b([a-z]+(?:-[a-z]+)+|[a-z]+-[a-z]+)\b", orphan_block.split(":", 1)[0])
    }
    return mapping, orphans


def readme_table() -> dict[str, str]:
    readme = (PACK / "README.md").read_text(encoding="utf-8")
    return dict(re.findall(r"^\| `(granola-[a-z-]+)` \| \[`(granola-[a-z-]+)`\]", readme, re.MULTILINE))


class OperatorSetTests(unittest.TestCase):
    def test_skill_folders_are_exactly_the_five_operators(self):
        self.assertEqual({path.name for path in SKILLS.iterdir() if path.is_dir()}, OPERATORS)
        self.assertEqual({path.parent.name for path in SKILLS.glob("*/SKILL.md")}, OPERATORS)

    def test_every_operator_ships_the_required_contents(self):
        for name in sorted(OPERATORS):
            skill = SKILLS / name
            with self.subTest(skill=name):
                for relative in (
                    "SKILL.md",
                    "eval-spec.yaml",
                    "references/receipt-contract.md",
                    "references/worked-example.md",
                    "docs/PRD.md",
                    "docs/ADR.md",
                    "docs/ONE-PAGER.md",
                    "scripts/granola_api.py",
                ):
                    self.assertTrue((skill / relative).is_file(), f"{name} is missing {relative}")


class SkillFrontmatterTests(unittest.TestCase):
    def test_required_fields_and_release_values(self):
        descriptions = set()
        for name in sorted(OPERATORS):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            fields = frontmatter(text)
            with self.subTest(skill=name):
                for field in REQUIRED_FIELDS:
                    self.assertTrue(fields.get(field), f"{name} lacks {field}")
                self.assertEqual(fields["name"], name)
                self.assertEqual(fields["version"], VERSION)
                self.assertEqual(fields["author"], AUTHOR)
                self.assertEqual(fields["license"], "MIT")
                self.assertIn("Use when", fields["description"])
                self.assertIn("Trigger with", fields["description"])
                for section in REQUIRED_SECTIONS:
                    self.assertIn("\n" + section + "\n", text, f"{name} lacks {section}")
            descriptions.add(fields["description"])
        self.assertEqual(len(descriptions), 5)

    def test_allowed_tools_never_grant_bare_shell_or_file_writes(self):
        for name in sorted(OPERATORS):
            tools = [
                tool.strip()
                for tool in frontmatter((SKILLS / name / "SKILL.md").read_text())["allowed-tools"].split(",")
            ]
            with self.subTest(skill=name):
                self.assertIn("Read", tools)
                for tool in tools:
                    self.assertNotIn(tool, {"Bash", "Bash(*)", "Write", "Edit", "WebFetch"})

    def test_enterprise_operators_say_not_proven_live(self):
        for name in ("granola-workspace-exposure-auditor", "granola-retention-desk"):
            with self.subTest(skill=name):
                self.assertIn("offline-only", (SKILLS / name / "SKILL.md").read_text(encoding="utf-8"))


class MetadataAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((PACK / ".claude-plugin" / "plugin.json").read_text())
        self.package = json.loads((PACK / "package.json").read_text())
        self.entry = next(item for item in json.loads(CATALOG.read_text())["plugins"] if item["name"] == "granola-pack")

    def test_versions_and_identities(self):
        self.assertEqual(self.manifest["name"], "granola-pack")
        self.assertEqual(self.package["name"], "@intentsolutionsio/granola-pack")
        self.assertEqual(VERSION.split(".")[0], "2")
        self.assertEqual(self.package["version"].split(".")[0], "2")
        self.assertEqual(self.entry["version"], VERSION)
        self.assertEqual(self.entry["source"], "./plugins/saas-packs/granola-pack")
        self.assertEqual(self.entry["components"]["skills"], 5)
        self.assertEqual(self.manifest["license"], "MIT")
        self.assertEqual(self.package["license"], "MIT")

    def test_descriptions_no_longer_claim_the_old_template(self):
        for label, description in (
            ("plugin.json", self.manifest["description"]),
            ("package.json", self.package["description"]),
            ("catalog", self.entry["description"]),
        ):
            with self.subTest(surface=label):
                self.assertNotIn("24", description)
                self.assertIn("Five", description)
        self.assertEqual(self.manifest["description"], self.package["description"])
        self.assertTrue(self.entry["description"].startswith(self.manifest["description"]))

    def test_changelog_license_and_readme_labels(self):
        changelog = (PACK / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertRegex(changelog, r"(?m)^## \[2\.0\.0\] - \d{4}-\d{2}-\d{2}$")
        self.assertTrue((PACK / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"))
        readme = (PACK / "README.md").read_text(encoding="utf-8")
        self.assertIn("offline-tested on synthetic fixtures", readme)
        self.assertIn("No behavioural evaluation has been recorded", readme)
        for name in OPERATORS:
            self.assertIn(f"skills/{name}/SKILL.md", readme)


class RetirementWiringTests(unittest.TestCase):
    def test_prd_readme_and_registry_agree(self):
        replaced, orphans = prd_replacements()
        registry = {
            item["from"]: item["to"]
            for item in json.loads(REDIRECTS.read_text())["redirects"]
            if item["from"].startswith("granola-")
        }
        self.assertEqual(len(registry), 24)
        self.assertEqual(set(registry.values()), OPERATORS)
        self.assertEqual(readme_table(), registry)
        self.assertEqual(len(replaced) + len(orphans), 24)
        self.assertEqual(set(replaced) | orphans, set(registry))
        for old, operator in replaced.items():
            with self.subTest(retired=old):
                self.assertEqual(registry[old], operator)
        for old in registry:
            with self.subTest(gone=old):
                self.assertFalse((SKILLS / old).exists())
        for item in json.loads(REDIRECTS.read_text())["redirects"]:
            if item["from"].startswith("granola-"):
                self.assertEqual(item["status"], 301)

    def test_legacy_scaffolding_cannot_be_regenerated_even_with_case_variants(self):
        for vendor in ("granola", "Granola", " GRANOLA "):
            with tempfile.TemporaryDirectory() as folder:
                result = subprocess.run(
                    [sys.executable, str(GENERATOR), vendor, "Granola", "flagship+"],
                    cwd=folder,
                    text=True,
                    capture_output=True,
                )
                with self.subTest(vendor=vendor):
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("generation is retired", result.stderr)
                    self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertFalse((ROOT / "plugins/saas-packs/skill-databases/granola").exists())

    def test_no_waiver_or_baseline_entry_points_at_a_removed_granola_path(self):
        allowlist = (ROOT / "scripts" / "scan-allowlist.txt").read_text(encoding="utf-8")
        baseline = json.loads((ROOT / "scripts" / ".marketplace-compliance-baseline.json").read_text())
        paths = [
            line.split(":", 1)[0]
            for line in allowlist.splitlines()
            if "granola-pack/" in line and not line.lstrip().startswith("#")
        ]
        paths += [entry.split(" :: ", 1)[0] for entry in baseline["entries"] if "granola-pack/" in entry]
        for path in paths:
            with self.subTest(path=path):
                exists = any(ROOT.glob(path)) if "*" in path else (ROOT / path).exists()
                self.assertTrue(exists, f"stale entry for removed path {path}")


if __name__ == "__main__":
    unittest.main()
