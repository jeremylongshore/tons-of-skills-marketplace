"""the 2026-12-12 validator amendment: the surface recognised and the advisory rules added.

Record: 000-docs/842-AT-ADEC-claude-code-platform-changelog-impact-2026-12.md.
Baseline: scripts/spec-baseline.json, written by scripts/refresh-spec-snapshots.mjs.

Three things are pinned here:

1. Every name the baseline read from Anthropic's pages is in the validator's
   tables, so a refreshed baseline with a new name fails until the validator
   learns it.
2. The newly recognised surface raises no error and no unknown-field warning.
3. Each new advisory rule fires on a minimal bad input, as a warning, and the
   one house rule (agent ``disallowedTools`` as a string) is an error only for
   first-party files.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR_PATH = REPO_ROOT / "scripts" / "validate-skills-schema.py"
_spec = importlib.util.spec_from_file_location("validate_skills_schema_currency", VALIDATOR_PATH)
validator = importlib.util.module_from_spec(_spec)
sys.modules["validate_skills_schema_currency"] = validator
_spec.loader.exec_module(validator)

BASELINE = json.loads((REPO_ROOT / "scripts" / "spec-baseline.json").read_text(encoding="utf-8"))
FACTS = BASELINE["facts"]
FIXTURE = REPO_ROOT / "tests" / "fixtures" / "spec-currency-plugin"

AGENT_HEAD = (
    "name: probe-agent\n"
    "description: Use when a validator test needs a complete agent definition.\n"
    "tools: [Read]\nmodel: inherit\ncolor: cyan\nversion: 1.0.0\n"
    "author: Test Author <test@example.com>\ntags: [test]\n"
    "skills: []\nbackground: false\n"
)


def _top_level(names):
    return {name.split(".")[0] for name in names}


def _agent(tmp_path: Path, extra: str) -> dict:
    """Validate a plugin agent written under ``tmp_path`` (outside the repository)."""
    path = tmp_path / "demo" / "agents" / "probe-agent.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "demo" / ".claude-plugin").mkdir(exist_ok=True)
    (tmp_path / "demo" / ".claude-plugin" / "plugin.json").write_text('{"name": "demo"}', encoding="utf-8")
    path.write_text(f"---\n{AGENT_HEAD}{extra}---\n\n# Probe\n\nRead the file.\n", encoding="utf-8")
    return validator.validate_agent(path)


def _plugin(tmp_path: Path, manifest: dict, files: dict | None = None) -> dict:
    root = tmp_path / "demo"
    (root / ".claude-plugin").mkdir(parents=True, exist_ok=True)
    for rel, content in (files or {}).items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
    manifest_path = root / ".claude-plugin" / "plugin.json"
    manifest_path.write_text(json.dumps({"name": "demo", **manifest}), encoding="utf-8")
    result = validator.validate_plugin_json(manifest_path)
    # Surface checks come back under their own key so that fail-closed readers of
    # `warnings` (the PR pre-screen) do not treat an advisory as a manifest defect.
    return {"errors": result["errors"], "warnings": result["warnings"] + result["advisories"]}


def test_surface_advisories_stay_out_of_the_manifest_warnings(tmp_path):
    root = tmp_path / "demo"
    (root / ".claude-plugin").mkdir(parents=True)
    (root / "hooks").mkdir()
    (root / "hooks" / "hooks.json").write_text('{"PreToolUse": []}', encoding="utf-8")
    manifest = root / ".claude-plugin" / "plugin.json"
    manifest.write_text('{"name": "demo"}', encoding="utf-8")
    result = validator.validate_plugin_json(manifest, strict=True)
    assert result["errors"] == [] and result["warnings"] == []
    assert len(result["advisories"]) == 1


# --- 1. the baseline is a subset of the validator's tables ----------------------


@pytest.mark.parametrize(
    ("fact", "table"),
    [
        ("hookEvents", "HOOK_EVENTS"),
        ("hookHandlerFields", "HOOK_HANDLER_FIELDS"),
        ("agentFrontmatterFields", "AGENT_FIELDS"),
        ("skillFrontmatterFields", "SKILL_FIELDS"),
        ("pluginAgentIgnoredFields", "AGENT_PLUGIN_RESTRICTED"),
        ("marketplaceEntryFields", "MARKETPLACE_ENTRY_FIELDS"),
    ],
)
def test_validator_table_holds_every_baseline_name(fact, table):
    missing = sorted(set(FACTS[fact]) - set(getattr(validator, table)))
    assert missing == [], f"{table} lacks names Anthropic documents: {missing}"


def test_manifest_and_marketplace_tables_hold_every_top_level_baseline_name():
    assert sorted(_top_level(FACTS["pluginManifestFields"]) - set(validator.PLUGIN_JSON_FIELDS)) == []
    assert sorted(_top_level(FACTS["marketplaceTopLevelFields"]) - validator.MARKETPLACE_TOP_LEVEL_FIELDS) == []


def test_every_documented_tool_is_known_or_marked_removed():
    known = validator.VALID_TOOLS | set(validator.REMOVED_TOOLS) | set(validator.LEGACY_TOOL_ALIASES)
    assert sorted(set(FACTS["builtInTools"]) - known) == []


def test_hook_event_count_matches_the_baseline():
    assert len(validator.HOOK_EVENTS) == len(FACTS["hookEvents"]) == 35


# --- 2. newly recognised surface -----------------------------------------------


def test_fixture_plugin_has_no_errors_and_no_new_surface_warnings():
    result = validator.validate_plugin(FIXTURE)
    assert result["errors"] == []
    noise = [w for w in result["warnings"] if "Unrecognized field" in w or "Unknown field" in w or "[hooks]" in w]
    assert noise == []
    assert all(result["components"][name] for name in ("hooks", "mcp", "lsp", "monitors", "themes", "workflows", "bin"))


@pytest.mark.parametrize(
    "entry",
    ["mcp__server__*", "mcp__*", "mcp__server", "mcp__server__tool", "Agent(model:opus)", "ListAgents", "SendFeedback"],
)
def test_tool_forms_documented_since_may_are_clean(entry):
    assert validator.validate_tool_permission(entry) == (True, "")


def test_removed_tool_is_a_warning_not_an_error():
    valid, message = validator.validate_tool_permission("TaskOutput")
    assert valid is True
    assert "removed in Claude Code v2.1.277" in message


def test_agent_fields_added_since_may_are_recognised(tmp_path):
    result = _agent(tmp_path, "disallowedTools: []\nautoCompactWindow: 150000\nomitClaudeMd: true\n")
    assert result["errors"] == []
    assert not any("Unknown field" in w for w in result["warnings"])


def test_auto_compact_window_below_the_documented_floor_is_an_error(tmp_path):
    result = _agent(tmp_path, "disallowedTools: []\nautoCompactWindow: 5000\n")
    assert "[agent] 'autoCompactWindow' must be a token count of 100000 or more" in result["errors"]


def test_initial_prompt_is_reported_as_ignored_on_a_plugin_agent(tmp_path):
    result = _agent(tmp_path, "disallowedTools: []\ninitialPrompt: Begin.\n")
    assert "[agent] 'initialPrompt' is not supported in plugin agents (ignored by runtime)" in result["warnings"]


def test_manifest_commands_object_is_accepted(tmp_path):
    result = _plugin(tmp_path, {"commands": {"probe": {"content": "Say hello."}}})
    assert result["errors"] == []


# --- 3. the house rule and the advisory rules ----------------------------------


def test_disallowed_tools_string_is_accepted_outside_the_repository(tmp_path):
    result = _agent(tmp_path, "disallowedTools: Write, Edit\n")
    assert result["errors"] == []


def test_disallowed_tools_string_is_an_error_for_a_first_party_agent(tmp_path, monkeypatch):
    monkeypatch.setattr(validator, "is_first_party_path", lambda _path: True)
    result = _agent(tmp_path, "disallowedTools: Write, Edit\n")
    assert len(result["errors"]) == 1
    assert "house rule for first-party agents" in result["errors"][0]


def test_first_party_ownership_follows_the_mirror_marker():
    mirror_marker = next(iter(sorted((REPO_ROOT / "plugins").glob("*/*/.source.json"))), None)
    assert validator.is_first_party_path(FIXTURE / "agents" / "spec-probe.md") is True
    assert validator.is_first_party_path(Path("/nonexistent/agents/a.md")) is False
    if mirror_marker is not None:
        assert validator.is_first_party_path(mirror_marker.parent / "agents" / "a.md") is False


def test_agent_name_and_skill_count_limits_warn(tmp_path):
    skills = ", ".join(f"s{i}" for i in range(33))
    result = _agent(tmp_path, f"disallowedTools: []\nskills: [{skills}]\n".replace("skills: []\n", "", 1))
    assert any("preloads at most 32" in w for w in result["warnings"])
    path = tmp_path / "colon" / "agents" / "a.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "---\n" + AGENT_HEAD.replace("name: probe-agent", "name: 'plug:agent'") + "disallowedTools: []\n---\n\nBody.\n",
        encoding="utf-8",
    )
    assert any("reserved for plugin namespacing" in w for w in validator.validate_agent(path)["warnings"])


def test_oversized_frontmatter_warns():
    content = "---\nname: big\ndescription: " + ("x" * (validator.MAX_FRONTMATTER_BYTES + 1)) + "\n---\n\nBody.\n"
    assert len(validator.check_frontmatter_size(content, "agent")) == 1
    assert validator.check_frontmatter_size("---\nname: small\n---\n\nBody.\n", "agent") == []


def test_hooks_file_without_the_wrapper_warns(tmp_path):
    result = _plugin(tmp_path, {}, {"hooks/hooks.json": {"PreToolUse": []}})
    assert result["errors"] == []
    assert any('not wrapped in a top-level "hooks" key' in w for w in result["warnings"])


def test_inline_manifest_hooks_need_no_wrapper(tmp_path):
    inline = {"PostToolUse": [{"matcher": "Write", "hooks": [{"type": "command", "command": "true"}]}]}
    assert _plugin(tmp_path, {"hooks": inline})["warnings"] == []


def test_unknown_hook_event_handler_key_and_type_warn(tmp_path):
    config = {"hooks": {"PreTooluse": [{"hooks": [{"type": "shell", "command": "true", "blocking": True}]}]}}
    warnings = _plugin(tmp_path, {}, {"hooks/hooks.json": config})["warnings"]
    assert any("'PreTooluse' is not a documented hook event (did you mean 'PreToolUse'?)" in w for w in warnings)
    assert any("handler key 'blocking' is not documented" in w for w in warnings)
    assert any("handler type 'shell' is not documented" in w for w in warnings)


def test_user_config_in_a_shell_form_hook_warns_and_exec_form_does_not(tmp_path):
    shell = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "run ${user_config.token}"}]}]}}
    execf = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "run", "args": ["${user_config.token}"]}]}]}}
    assert any("shell-form command" in w for w in _plugin(tmp_path, {}, {"hooks/hooks.json": shell})["warnings"])
    assert _plugin(tmp_path, {}, {"hooks/hooks.json": execf})["warnings"] == []


def test_moved_and_default_replacing_manifest_keys_warn(tmp_path):
    result = _plugin(tmp_path, {"themes": "./themes", "agents": ["./extra/a.md"]}, {"agents/b.md": "x"})
    assert any("belongs under 'experimental.themes'" in w for w in result["warnings"])
    assert any("replaces the default agents/ scan" in w for w in result["warnings"])
    kept = _plugin(tmp_path, {"agents": ["./agents", "./extra/a.md"]}, {"agents/b.md": "x"})
    assert not any("replaces the default" in w for w in kept["warnings"])


def test_sdk_server_reserved_name_and_plugin_agent_setting_warn(tmp_path):
    files = {
        ".mcp.json": {"mcpServers": {"widgets": {"command": "node"}, "inproc": {"type": "sdk"}}},
        "settings.json": {"agent": "reviewer"},
    }
    warnings = _plugin(tmp_path, {}, files)["warnings"]
    assert any("server name 'widgets' is reserved" in w for w in warnings)
    assert any('"type": "sdk"' in w for w in warnings)
    assert any("settings.json sets 'agent'" in w for w in warnings)


def test_reserved_skill_name_warns(tmp_path):
    skill = tmp_path / "skills" / "computer-use" / "SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text(
        "---\nname: computer-use\ndescription: Use when testing reserved names. Trigger with a test.\n---\n\n# X\n",
        encoding="utf-8",
    )
    result = validator.validate_skill(skill)
    assert any("is reserved by Claude Code" in w for w in result.get("warnings", []))
