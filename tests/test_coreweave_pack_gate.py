"""Pack distribution must not silently accept missing or escaping local references."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cw_pack_gate", ROOT / "scripts/validate-coreweave-pack.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


@pytest.mark.parametrize("count", [11, 13])
def test_unreviewed_inventory_change_is_rejected(tmp_path, count):
    skills = [tmp_path / f"operator-{index}" / "SKILL.md" for index in range(count)]
    assert any("Expected exactly 12" in error for error in gate.inventory_errors(skills))


@pytest.mark.parametrize(
    "name",
    [
        "coreweave-hello-world",
        "coreweave-local-dev-loop",
        "coreweave-cost-tuning",
        "coreweave-install-auth",
        "coreweave-sdk-patterns",
        "coreweave-common-errors",
        "coreweave-debug-bundle",
        "coreweave-prod-checklist",
        "coreweave-deploy-integration",
        "coreweave-multi-env-setup",
        "coreweave-data-handling",
        "coreweave-upgrade-migration",
        "coreweave-security-basics",
        "coreweave-performance-tuning",
    ],
)
def test_retired_tutorial_cannot_replace_an_operator_at_the_same_count(tmp_path, name):
    skills = [tmp_path / f"operator-{index}" / "SKILL.md" for index in range(11)]
    skills.append(tmp_path / name / "SKILL.md")
    assert any("retired entrypoint" in error for error in gate.inventory_errors(skills))


def test_reviewed_inventory_passes(tmp_path):
    skills = [tmp_path / f"operator-{index}" / "SKILL.md" for index in range(12)]
    assert gate.inventory_errors(skills) == []


def test_installed_reference_must_exist(tmp_path):
    (tmp_path / "SKILL.md").write_text("[procedure](references/missing.md)")
    assert gate.links(tmp_path) == ["SKILL.md: references/missing.md"]


def test_reference_cannot_escape_via_symlink(tmp_path):
    root = tmp_path / "skill"
    root.mkdir()
    outside = tmp_path / "private.md"
    outside.write_text("private")
    (root / "leak.md").symlink_to(outside)
    (root / "SKILL.md").write_text("[procedure](leak.md)")
    assert gate.links(root) == ["SKILL.md: leak.md"]


def test_valid_local_anchor_and_external_reference(tmp_path):
    (tmp_path / "notes.md").write_text("# Notes\n")
    (tmp_path / "SKILL.md").write_text("[notes](notes.md#notes) [reference](https://example.invalid/reference)")
    assert gate.links(tmp_path) == []
