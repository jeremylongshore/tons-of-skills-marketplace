"""Release contract for twinmind-pack 2: two skills, aligned metadata, retirement wiring, no invented API."""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "plugins/saas-packs/twinmind-pack"
SKILLS = PACK / "skills"
OPERATORS = {"twinmind-task-checker", "twinmind-local-dev-loop"}
MANIFEST = json.loads((PACK / ".claude-plugin/plugin.json").read_text())
REDIRECTS = {
    item["from"]: item["to"]
    for item in json.loads((ROOT / "marketplace/src/data/skill-redirects.json").read_text())["redirects"]
    if item["from"].startswith("twinmind-")
}


def test_the_pack_holds_exactly_two_documented_skills():
    assert {path.name for path in SKILLS.iterdir() if path.is_dir()} == OPERATORS
    for name in OPERATORS:
        text = (SKILLS / name / "SKILL.md").read_text()
        assert f"\nversion: {MANIFEST['version']}\n" in text and "not proven live" in text
        for relative in ("eval-spec.yaml", "docs/PRD.md", "docs/ADR.md", "docs/ONE-PAGER.md"):
            assert (SKILLS / name / relative).is_file(), relative


def test_no_file_offers_the_api_that_twinmind_does_not_document():
    invented = re.compile(
        r"TWINMIND_(?:API_KEY|WEBHOOK)|docs\.twinmind\.com|@twinmind/|api\.twinmind\.com/v\d/(?!transcribe)"
    )
    for path in PACK.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".json", ".py", ".yaml"}:
            assert not invented.search(path.read_text()), path


def test_metadata_is_aligned():
    package = json.loads((PACK / "package.json").read_text())
    catalog = json.loads((ROOT / ".claude-plugin/marketplace.extended.json").read_text())
    entry = next(item for item in catalog["plugins"] if item["name"] == "twinmind-pack")
    assert MANIFEST["version"].split(".")[0] == package["version"].split(".")[0] == "2"
    assert entry["version"] == MANIFEST["version"] and entry["components"]["skills"] == len(OPERATORS)
    assert MANIFEST["description"] == package["description"] == entry["description"].rstrip(".")


def test_every_retired_name_redirects_as_the_readme_and_requirements_say():
    readme = (PACK / "README.md").read_text()
    table = dict(re.findall(r"(?m)^\| `(twinmind-[a-z-]+)`\s*\| \[`(twinmind-[a-z-]+)`\]", readme))
    assert table == REDIRECTS and len(table) == 23 and set(REDIRECTS.values()) == OPERATORS
    text = (PACK / "000-docs" / "003-PR-PRDC-twinmind-v2-operator-prd.md").read_text()
    rows = text.split("### Disposition of the 23 retired skills", 1)[1].split("\n## ", 1)[0]
    named = {}
    for old, new in re.findall(r"(?m)^\| (`.+?`)\s+\| `(twinmind-[a-z-]+)`\s+\|", rows):
        named.update({f"twinmind-{slug}": new for slug in re.findall(r"`([a-z-]+)`", old)})
    assert named == REDIRECTS


def test_the_adapter_example_runs_and_passes(tmp_path):
    text = (SKILLS / "twinmind-local-dev-loop/references/fixture-adapter.md").read_text()
    blocks = re.findall(r"`([\w./-]+)`[^\n]*:\n\n```(?:json|javascript)\n(.+?)\n```", text, re.S)
    assert [name for name, _ in blocks] == ["fixtures/fetch.json", "twinmind-adapter.mjs", "twinmind-adapter.test.mjs"]
    (tmp_path / "fixtures").mkdir()
    for name, body in blocks:
        (tmp_path / name).write_text(body)
    done = subprocess.run(["node", "--test"], cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and re.search(r"pass 3\b", done.stdout), done.stdout + done.stderr


def test_the_old_templates_cannot_be_generated_again(tmp_path):
    generator = ROOT / "plugins/saas-packs/scripts/generate-skill-db.py"
    command = [sys.executable, str(generator), "twinmind", "TwinMind", "standard"]
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 2 and "generation is retired" in result.stderr and not list(tmp_path.iterdir())
