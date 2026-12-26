"""Release contract for firecrawl-pack 2: four operators, aligned metadata and retirement wiring."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/firecrawl-pack"
SKILLS = PACK / "skills"
OPERATORS = {
    "firecrawl-crawl-auditor": "Read, Glob, Bash(python3:*)",
    "firecrawl-migration-auditor": "Read, Edit, Glob, Bash(python3:*)",
    "firecrawl-webhook-verifier": "Read, Write, Edit, Glob, Bash(python3:*)",
    "firecrawl-cost-estimator": "Read, Glob, Bash(python3:*)",
}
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
    if item["from"].startswith("firecrawl-")
}


def run(name, script, *args):
    command = [sys.executable, f"scripts/{script}", *args]
    return subprocess.run(command, cwd=SKILLS / name, capture_output=True, text=True, timeout=30)


def test_the_pack_holds_exactly_the_four_operators():
    assert {path.name for path in SKILLS.iterdir() if path.is_dir()} == set(OPERATORS)


@pytest.mark.parametrize("name", sorted(OPERATORS))
def test_operator_contents(name):
    text = (SKILLS / name / "SKILL.md").read_text()
    for section in SECTIONS:
        assert f"\n## {section}\n" in text, section
    assert f"\nversion: {MANIFEST['version']}\n" in text
    assert f"\nallowed-tools: {OPERATORS[name]}\n" in text
    assert "not proven live" in text
    files = [
        "eval-spec.yaml",
        "docs/PRD.md",
        "docs/ADR.md",
        "docs/ONE-PAGER.md",
        "references/worked-example.md",
        "references/output-contract.md",
    ]
    for relative in files:
        assert (SKILLS / name / relative).is_file(), relative


@pytest.mark.parametrize("name", sorted(OPERATORS))
def test_ground_truth_is_what_the_script_reports(name):
    truth = json.loads((SKILLS / name / "fixtures/ground-truth.json").read_text())
    for case in truth["runs"]:
        result = run(name, truth["script"], "--json", *case["args"])
        assert result.returncode == case["exit"], result.stderr
        report = json.loads(result.stdout)
        for key, expected in case["expect"].items():
            got = report[key]
            assert (len(got) if isinstance(got, list) else got) == expected, (case["args"], key)
        assert not [secret for secret in truth.get("never_in_output", []) if secret in result.stdout]


@pytest.mark.parametrize("name", sorted(OPERATORS))
def test_the_worked_example_is_real_output(name):
    text = (SKILLS / name / "references/worked-example.md").read_text()
    command = shlex.split(re.search(r"```bash\n(.+?)\n```", text, re.S).group(1))
    shown = re.search(r"```markdown\n(.+?)\n```", text, re.S).group(1)

    def same_day(report):
        report = re.sub(r"\d{4}-\d\d-\d\dT[\d:]+Z", "TIME", report)
        return re.sub(r"\d+ days ago(?:[,:] STALE[^).]*)?", "N days ago", report.strip())

    actual = run(name, command[1].removeprefix("scripts/"), *command[2:]).stdout
    assert same_day(actual) == same_day(shown)


def test_metadata_is_aligned():
    package = json.loads((PACK / "package.json").read_text())
    catalog = json.loads((ROOT / ".claude-plugin/marketplace.extended.json").read_text())
    entry = next(item for item in catalog["plugins"] if item["name"] == "firecrawl-pack")
    assert MANIFEST["version"].split(".")[0] == package["version"].split(".")[0] == "2"
    assert entry["version"] == MANIFEST["version"]
    assert entry["components"]["skills"] == len(OPERATORS)
    assert MANIFEST["description"] == package["description"] == entry["description"].rstrip(".")
    vendors = json.loads((ROOT / "marketplace/src/data/vendor-packs.json").read_text())["vendors"]
    vendor = next(item for item in vendors if item["id"] == "firecrawl")
    assert vendor["skillCount"] == len(OPERATORS)
    assert {skill for category in vendor["categories"] for skill in category["skills"]} == set(OPERATORS)


def test_every_retired_name_redirects_as_the_readme_says():
    readme = (PACK / "README.md").read_text()
    table = dict(re.findall(r"(?m)^\| `(firecrawl-[a-z-]+)`\s*\| \[`(firecrawl-[a-z-]+)`\]", readme))
    assert table == REDIRECTS and len(table) == 30
    assert set(REDIRECTS.values()) == set(OPERATORS)
    assert not [old for old in REDIRECTS if (SKILLS / old).exists()]


def test_the_redirects_follow_the_pack_requirements():
    text = (PACK / "000-docs" / "003-PR-PRDC-firecrawl-v2-operator-prd.md").read_text()
    table = text.split("### Disposition of the 30 existing skills", 1)[1].split("\n## ", 1)[0]
    named = set()
    for row in re.findall(r"(?m)^\| (`.+?`)\s+\| (.+?)\s+\|", table):
        slugs = {"firecrawl-" + slug for slug in re.findall(r"`([a-z-]+)`", row[0])}
        named |= slugs
        target = re.fullmatch(r"`(firecrawl-[a-z-]+)`", row[1])
        assert target and {REDIRECTS[slug] for slug in slugs} == {target.group(1)}
    assert named == set(REDIRECTS)


def test_the_old_templates_cannot_be_generated_again(tmp_path):
    generator = ROOT / "plugins/saas-packs/scripts/generate-skill-db.py"
    result = subprocess.run(
        [sys.executable, str(generator), "firecrawl", "FireCrawl", "flagship+"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2 and "generation is retired" in result.stderr
    assert not list(tmp_path.iterdir())
