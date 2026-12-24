"""Fenced-block parsing and optional skill fields in scripts/validate-skills-schema.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

VALIDATOR_PATH = Path(__file__).resolve().parents[1] / "scripts" / "validate-skills-schema.py"
_spec = importlib.util.spec_from_file_location("validate_skills_schema_fences", VALIDATOR_PATH)
validator = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validator)

SKILL_PATH = Path("plugins/testing/my-skill/skills/my-skill/SKILL.md")


def blocks(text):
    return list(validator.iter_fenced_blocks(text))


def field_warnings(**fields):
    fm = {"name": "my-skill", "description": "Validate skill frontmatter fields against the schema.", **fields}
    found = validator.validate_frontmatter(SKILL_PATH, fm)
    return [message for group in found if isinstance(group, list) for message in group]


def test_closing_fence_is_not_read_as_the_next_opener():
    text = "```text\nplain\n```\n\nprose between\n\n```typescript\nconst x = 1;\n```\n"
    assert blocks(text) == [("text", "plain"), ("typescript", "const x = 1;")]


def test_bash_after_a_text_block_is_still_seen():
    assert ("bash", "rm -rf build") in blocks("```text\nplain\n```\n\n```bash\nrm -rf build\n```\n")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("~~~bash\necho hi\n~~~\n", [("bash", "echo hi")]),
        ("````markdown\n```bash\necho hi\n```\n````\n", [("markdown", "```bash\necho hi\n```")]),
        ("```bash\necho hi\n~~~\n", [("bash", "echo hi\n~~~")]),
        ("```\nplain\n```\n", [("", "plain")]),
        ("```Bash title=x\necho hi\n```\n", [("bash", "echo hi")]),
        ("```inline``` code\nprose\n", []),
    ],
    ids=["tilde", "four-backtick-wrapper", "unclosed", "untagged", "info-string", "inline-code"],
)
def test_fence_forms(text, expected):
    assert blocks(text) == expected


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"effort": "turbo"}, "'effort' value 'turbo'"),
        ({"disable-model-invocation": True, "user-invocable": False}, "blocks both Claude"),
        ({"arguments": ["file", 3]}, "'arguments' item 2 must be a string"),
        ({"paths": [{"glob": "src/**"}]}, "'paths' item 1 must be a string"),
    ],
)
def test_bad_optional_values_are_reported(fields, expected):
    assert any(expected in message for message in field_warnings(**fields))


@pytest.mark.parametrize(
    "fields",
    [
        {"effort": "high"},
        {"disable-model-invocation": True},
        {"user-invocable": False},
        {"arguments": ["file", "mode"], "paths": ["src/**"]},
    ],
)
def test_valid_optional_values_add_nothing(fields):
    assert field_warnings(**fields) == field_warnings()
