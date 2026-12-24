"""Release contract for mistral-pack 2.0.0: five operators, aligned metadata, retirement wiring.

Replaces the 1.14.0 contract that pinned the 24-skill tutorial template. The PRD
(plugins/saas-packs/mistral-pack/000-docs/, record 003-PR-PRDC-mistral-v2-operator-prd.md, section 5.6)
is the source for the retired slugs and their successors; this test reads that table rather
than restating it, so the redirect registry, the README and the PRD cannot drift apart.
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
PACK = ROOT / "plugins" / "saas-packs" / "mistral-pack"
SKILLS = PACK / "skills"
PRD = PACK / "000-docs" / "003-PR-PRDC-mistral-v2-operator-prd.md"
GENERATOR = ROOT / "plugins" / "saas-packs" / "scripts" / "generate-skill-db.py"
REDIRECTS = ROOT / "marketplace" / "src" / "data" / "skill-redirects.json"
CATALOG = ROOT / ".claude-plugin" / "marketplace.extended.json"
# Display version: plugin.json, the catalog entry and every SKILL.md carry it. The npm version in
# package.json moves separately (the auto-bump makes a patch there and a minor here), so it is read,
# not pinned, and only its major must agree. Literals here broke langfuse-pack on its first bump.
VERSION = json.loads((PACK / ".claude-plugin" / "plugin.json").read_text())["version"]
AUTHOR = "Jeremy Longshore <jeremy@intentsolutions.io>"
OPERATORS = {
    "mistral-model-sdk-drift-auditor",
    "mistral-failure-triage",
    "mistral-spend-forensics",
    "mistral-batch-file-reconciler",
    "mistral-data-boundary-auditor",
}
REQUIRED_FIELDS = (
    "name",
    "description",
    "allowed-tools",
    "version",
    "author",
    "license",
    "compatibility",
    "tags",
)
REQUIRED_SECTIONS = (
    "## Overview",
    "## Prerequisites",
    "## Instructions",
    "## Output",
    "## Examples",
    "## Error Handling",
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


def retired_map() -> dict[str, str]:
    """Old slug -> successor, parsed from the PRD's section 5.6 disposition table."""
    section = PRD.read_text(encoding="utf-8").split("### 5.6", 1)[1].split("## 6.", 1)[0]
    mapping = {}
    for line in section.splitlines():
        cells = [cell.strip() for cell in line.split("|")]
        if len(cells) > 5 and cells[1].startswith("`mistral-"):
            mapping[cells[1].strip("`")] = cells[5].strip("`")
    return mapping


class OperatorSetTests(unittest.TestCase):
    def test_skill_folders_are_exactly_the_five_operators(self):
        self.assertEqual({path.name for path in SKILLS.iterdir() if path.is_dir()}, OPERATORS)
        self.assertEqual({path.parent.name for path in SKILLS.glob("*/SKILL.md")}, OPERATORS)

    def test_no_retired_skill_directory_remains(self):
        for slug in retired_map():
            with self.subTest(slug=slug):
                self.assertFalse((SKILLS / slug).exists())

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
                    "scripts/mistral_api.py",
                ):
                    self.assertTrue((skill / relative).is_file(), f"{name} is missing {relative}")


class SkillFrontmatterTests(unittest.TestCase):
    def test_required_fields_and_release_values(self):
        names, descriptions = set(), set()
        for name in sorted(OPERATORS):
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            fields = frontmatter(text)
            with self.subTest(skill=name):
                for field in REQUIRED_FIELDS:
                    self.assertIn(field, fields, f"{name} lacks {field}")
                    self.assertTrue(fields[field], f"{name} has an empty {field}")
                self.assertEqual(fields["name"], name)
                self.assertEqual(fields["version"], VERSION)
                self.assertEqual(fields["author"], AUTHOR)
                self.assertEqual(fields["license"], "MIT")
                self.assertIn("Use when", fields["description"])
                self.assertIn("Trigger with", fields["description"])
                self.assertNotIn("compatible-with", fields)
                for section in REQUIRED_SECTIONS:
                    self.assertIn(section, text, f"{name} lacks {section}")
            names.add(fields["name"])
            descriptions.add(fields["description"])
        self.assertEqual(len(names), 5)
        self.assertEqual(len(descriptions), 5)

    def test_allowed_tools_are_read_and_scoped_commands_only(self):
        for name in sorted(OPERATORS):
            tools = [
                tool.strip()
                for tool in frontmatter((SKILLS / name / "SKILL.md").read_text())["allowed-tools"].split(",")
            ]
            with self.subTest(skill=name):
                self.assertIn("Read", tools)
                self.assertIn("Bash(python3:*)", tools)
                for tool in tools:
                    self.assertNotIn(tool, {"Bash", "Bash(*)", "Write", "Edit", "WebFetch"})
                    if tool.startswith("Bash("):
                        self.assertRegex(tool, r"^Bash\((python3|rg|date|mkdir):\*\)$")


class MetadataAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((PACK / ".claude-plugin" / "plugin.json").read_text())
        self.package = json.loads((PACK / "package.json").read_text())
        self.entry = next(item for item in json.loads(CATALOG.read_text())["plugins"] if item["name"] == "mistral-pack")

    def test_versions_and_identities(self):
        self.assertEqual(self.manifest["name"], "mistral-pack")
        self.assertEqual(self.package["name"], "@intentsolutionsio/mistral-pack")
        self.assertEqual(self.manifest["version"], VERSION)
        self.assertEqual(self.package["version"].split(".")[0], VERSION.split(".")[0])
        self.assertEqual(VERSION.split(".")[0], "2")
        self.assertEqual(self.entry["version"], VERSION)
        self.assertEqual(self.entry["source"], "./plugins/saas-packs/mistral-pack")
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
        self.assertIn("not proven live", changelog)
        self.assertTrue((PACK / "LICENSE").read_text(encoding="utf-8").startswith("MIT License"))

        readme = (PACK / "README.md").read_text(encoding="utf-8")
        self.assertIn("offline-tested on synthetic fixtures", readme)
        self.assertIn("005-RA-REPT-mistral-live-proof-2026-12-17.md", readme)
        self.assertIn("No behavioural evaluation has been recorded", readme)
        self.assertIn("## Enterprise sections (not proven live)", readme)
        for name in OPERATORS:
            self.assertIn(f"skills/{name}/SKILL.md", readme)
        for old, successor in retired_map().items():
            with self.subTest(retired=old):
                self.assertRegex(readme, rf"`{re.escape(old)}` \| \[`{re.escape(successor)}`\]")


class RetirementWiringTests(unittest.TestCase):
    def test_prd_maps_every_retired_slug_to_a_live_operator(self):
        mapping = retired_map()
        self.assertEqual(len(mapping), 24)
        self.assertEqual(set(mapping.values()), OPERATORS)

    def test_redirect_registry_matches_the_prd(self):
        redirects = json.loads(REDIRECTS.read_text())["redirects"]
        mistral = {item["from"]: item for item in redirects if item["from"].startswith("mistral-")}
        self.assertEqual({key: value["to"] for key, value in mistral.items()}, retired_map())
        for item in mistral.values():
            self.assertEqual(item["status"], 301)

    def test_legacy_scaffolding_cannot_be_regenerated_even_with_case_variants(self):
        for vendor in ("mistral", "Mistral", " MISTRAL "):
            with tempfile.TemporaryDirectory() as folder:
                result = subprocess.run(
                    [sys.executable, str(GENERATOR), vendor, "Mistral", "flagship+"],
                    cwd=folder,
                    text=True,
                    capture_output=True,
                )
                with self.subTest(vendor=vendor):
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("generation is retired", result.stderr)
                    self.assertEqual(list(Path(folder).iterdir()), [])
        self.assertFalse((ROOT / "plugins/saas-packs/skill-databases/mistral").exists())

    def test_no_waiver_or_baseline_entry_points_at_a_removed_mistral_path(self):
        allowlist = (ROOT / "scripts" / "scan-allowlist.txt").read_text(encoding="utf-8")
        baseline = json.loads((ROOT / "scripts" / ".marketplace-compliance-baseline.json").read_text())
        paths = [
            line.split(":", 1)[0]
            for line in allowlist.splitlines()
            if "mistral-pack/" in line and not line.lstrip().startswith("#")
        ]
        paths += [entry.split(" :: ", 1)[0] for entry in baseline["entries"] if "mistral-pack/" in entry]
        for path in paths:
            with self.subTest(path=path):
                # A waiver may name generated copies with a glob; it must still match a real file.
                exists = any(ROOT.glob(path)) if "*" in path else (ROOT / path).exists()
                self.assertTrue(exists, f"stale entry for removed path {path}")


if __name__ == "__main__":
    unittest.main()
