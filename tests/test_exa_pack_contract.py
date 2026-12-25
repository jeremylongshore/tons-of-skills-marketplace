"""Release contract for exa-pack 2: four operators, aligned metadata and retirement wiring."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/exa-pack"
SKILLS = PACK / "skills"
OPERATORS = {"exa-agent-run-verifier", "exa-contract-auditor", "exa-response-auditor", "exa-spend-reconciler"}
WITH_CLIENT = OPERATORS - {"exa-contract-auditor"}
SECTIONS = (
    "Overview",
    "Prerequisites",
    "Instructions",
    "Output",
    "Examples",
    "Error Handling",
    "Tests and evidence",
    "Resources",
)
MANIFEST = json.loads((PACK / ".claude-plugin/plugin.json").read_text())
REDIRECTS = {
    item["from"]: item["to"]
    for item in json.loads((ROOT / "marketplace/src/data/skill-redirects.json").read_text())["redirects"]
    if item["from"].startswith("exa-")
}


def test_the_pack_holds_exactly_the_four_operators():
    assert {path.name for path in SKILLS.iterdir() if path.is_dir()} == OPERATORS


@pytest.mark.parametrize("name", sorted(OPERATORS))
def test_operator_contents(name):
    text = (SKILLS / name / "SKILL.md").read_text()
    for section in SECTIONS:
        assert f"\n## {section}\n" in text, section
    assert f"\nversion: {MANIFEST['version']}\n" in text
    assert re.search(r"(?m)^allowed-tools: Read, Glob, Bash\(python3:\*\)$", text)
    assert "not proven live" in text
    files = [
        "eval-spec.yaml",
        "docs/PRD.md",
        "docs/ADR.md",
        "docs/ONE-PAGER.md",
        "references/worked-example.md",
        "references/output-contract.md",
        "fixtures/ground-truth.json",
    ]
    for relative in files + (["scripts/exa_api.py"] if name in WITH_CLIENT else []):
        assert (SKILLS / name / relative).is_file(), relative


def test_metadata_is_aligned():
    package = json.loads((PACK / "package.json").read_text())
    catalog = json.loads((ROOT / ".claude-plugin/marketplace.extended.json").read_text())
    entry = next(item for item in catalog["plugins"] if item["name"] == "exa-pack")
    assert MANIFEST["version"].split(".")[0] == package["version"].split(".")[0] == "2"
    assert entry["version"] == MANIFEST["version"]
    assert entry["components"]["skills"] == len(OPERATORS)
    assert MANIFEST["description"] == package["description"] == entry["description"].rstrip(".")
    vendors = json.loads((ROOT / "marketplace/src/data/vendor-packs.json").read_text())["vendors"]
    vendor = next(item for item in vendors if item["id"] == "exa")
    assert vendor["skillCount"] == len(OPERATORS)
    assert {skill for category in vendor["categories"] for skill in category["skills"]} == OPERATORS


def test_every_retired_name_redirects_as_the_readme_says():
    table = dict(re.findall(r"(?m)^\| `(exa-[a-z-]+)`\s*\| \[`(exa-[a-z-]+)`\]", (PACK / "README.md").read_text()))
    assert table == REDIRECTS and len(table) == 30
    assert set(REDIRECTS.values()) == OPERATORS
    assert not [old for old in REDIRECTS if (SKILLS / old).exists()]


def test_the_redirects_follow_the_pack_requirements():
    text = (PACK / "000-docs" / "003-PR-PRDC-exa-v2-operator-prd.md").read_text()
    table = text.split("### Disposition of the 30 existing skills", 1)[1].split("## 6.", 1)[0]
    named = set()
    for row in re.findall(r"(?m)^\| (`.+?`)\s+\| (.+?)\s+\|$", table):
        slugs = {"exa-" + slug for slug in re.findall(r"`([a-z-]+)`", row[0])}
        named |= slugs
        target = re.fullmatch(r"`(exa-[a-z-]+)`", row[1])
        assert not target or {REDIRECTS[slug] for slug in slugs} == {target.group(1)}
    assert named == set(REDIRECTS)


def test_the_old_templates_cannot_be_generated_again(tmp_path):
    generator = ROOT / "plugins/saas-packs/scripts/generate-skill-db.py"
    result = subprocess.run(
        [sys.executable, str(generator), "exa", "Exa", "flagship+"], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 2 and "generation is retired" in result.stderr
    assert not list(tmp_path.iterdir())
