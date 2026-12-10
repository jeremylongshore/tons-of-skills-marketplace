"""The ratchet consumes canonical findings, including exact section identities."""

import importlib.util
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "validate-skills-schema.py"
spec = importlib.util.spec_from_file_location("structural_validator", SOURCE)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

SKILL = """---
name: test-skill
description: Review local fixture evidence. Use when checking offline structural findings.
allowed-tools: Read
version: 1.0.0
author: Fixture author
license: MIT
compatibility: Designed for Claude Code
tags: [testing]
---
# Fixture reviewer

## Overview
Review the approved local fixture and distinguish missing evidence from a successful result.

## Prerequisites
An approved synthetic fixture is available locally; this workflow needs no account or credentials.

## Instructions
1. Read the selected fixture and record its source and any evidence gaps before giving a verdict.

## Output
Return a concise source-bound review with observed results and explicit unknowns for absent evidence.

## Error Handling
If the fixture is missing or malformed, stop the review and report the missing input without inventing a result.

## Examples
For an incomplete fixture, report the absent fields and leave the verdict incomplete rather than claiming success.

## Resources
Use the repository's approved synthetic fixture and its documented input contract for this bounded review.
"""


def write_skill(root, prefix, content):
    target = root / prefix / "skills" / "test-skill" / "SKILL.md"
    target.parent.mkdir(parents=True)
    target.write_text(content)
    return target


def test_sections_keep_full_identity_and_nearest_ancestor_ownership(tmp_path, monkeypatch):
    owned = write_skill(tmp_path, "owned", SKILL.replace("## Examples", "## Demonstration"))
    mirror = write_skill(tmp_path, "upstream/nested", SKILL.replace("## Output", "## Report"))
    (tmp_path / "upstream" / ".source.json").write_text("{}")
    monkeypatch.setattr(validator, "find_skill_files", lambda root: [mirror, owned])
    metrics = validator.collect_structural_metrics(tmp_path)
    assert metrics["first_party_missing_required_sections"] == ["owned/skills/test-skill/SKILL.md::## Examples"]
    assert metrics["mirror_missing_required_sections"] == ["upstream/nested/skills/test-skill/SKILL.md::## Output"]
    assert metrics["first_party_missing_required_frontmatter"] == []
    assert metrics["mirror_missing_required_frontmatter"] == []


def test_fenced_heading_does_not_clear_missing_body_section(tmp_path, monkeypatch):
    content = SKILL.replace("## Examples", "```text\n## Examples\n```\n## Demonstration")
    target = write_skill(tmp_path, "owned", content.replace("author: Fixture author\n", ""))
    monkeypatch.setattr(validator, "find_skill_files", lambda root: [target])
    metrics = validator.collect_structural_metrics(tmp_path)
    assert metrics["first_party_missing_required_sections"] == ["owned/skills/test-skill/SKILL.md::## Examples"]
    assert metrics["first_party_missing_required_frontmatter"] == ["owned/skills/test-skill/SKILL.md::author"]


def test_complete_skill_and_permitted_synonym_have_no_missing_findings(tmp_path, monkeypatch):
    target = write_skill(tmp_path, "owned", SKILL.replace("## Instructions", "## Usage"))
    monkeypatch.setattr(validator, "find_skill_files", lambda root: [target])
    metrics = validator.collect_structural_metrics(tmp_path)
    assert all(not values for key, values in metrics.items() if key != "schema_version")


def test_fatal_input_cannot_be_silently_omitted_from_zero_metrics(tmp_path, monkeypatch):
    target = write_skill(tmp_path, "owned", "---\nname: [\n---\n")
    monkeypatch.setattr(validator, "find_skill_files", lambda root: [target])
    with pytest.raises(RuntimeError, match="structural metrics incomplete"):
        validator.collect_structural_metrics(tmp_path)
