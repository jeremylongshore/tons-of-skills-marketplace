"""The validator skills state the same rules as the validator, and their checks run.

The five skills under plugins/skill-enhancers/validate-plugin/skills carry event
names, field lists and shell checks in prose. Nothing else stops that prose from
drifting away from scripts/validate-skills-schema.py, which is how the user-scope
copies came to describe "about 30" hook events while Claude Code documented 35.
These tests fail when a list in a skill and the validator's own table differ,
and they execute the documented checks against small broken inputs.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "plugins" / "skill-enhancers" / "validate-plugin" / "skills"
VALIDATOR_PATH = ROOT / "scripts" / "validate-skills-schema.py"

_spec = importlib.util.spec_from_file_location("validate_skills_schema_for_skill_tests", VALIDATOR_PATH)
validator = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = validator
_spec.loader.exec_module(validator)

SKILL_NAMES = ("validate-plugin", "validate-agent", "validate-hook", "validate-mcp", "validate-marketplace")


def read(relative: str) -> str:
    return (SKILLS / relative).read_text(encoding="utf-8")


def section(text: str, heading: str) -> str:
    """Text from a heading line up to the next heading of the same or a higher level.

    Lines inside a fenced block are never headings: a shell comment starts with "#" too.
    """
    assert heading in text, f"heading not found: {heading}"
    level = len(heading) - len(heading.lstrip("#"))
    kept: list[str] = []
    fenced = False
    for line in text.split(heading, 1)[1].split("\n")[1:]:
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(rf"#{{1,{level}}} ", line):
            break
        kept.append(line)
    return "\n".join(kept)


def bash_block(text: str, heading: str) -> str:
    match = re.search(r"```bash\n(.*?)\n```", section(text, heading), re.S)
    assert match, f"no bash block under: {heading}"
    return match.group(1)


def first_column_names(table_text: str) -> set[str]:
    """Backticked names in the first cell of each markdown table row."""
    names: set[str] = set()
    for line in table_text.splitlines():
        if not line.startswith("|") or set(line) <= set("|-: "):
            continue
        names.update(re.findall(r"`([^`]+)`", line.split("|")[1]))
    return names


def run(script: str, **env: str) -> str:
    assert shutil.which("jq"), "jq is required to execute the skills' checks"
    result = subprocess.run(
        ["bash", "-o", "pipefail"],
        input=script,
        text=True,
        capture_output=True,
        timeout=30,
        env={**os.environ, **env},
    )
    assert result.stderr == "", result.stderr
    return result.stdout


# --- the lists in the skills equal the validator's tables -----------------------------


def test_hook_skill_event_list_equals_the_validator():
    script = bash_block(read("validate-hook/SKILL.md"), "### Step 3:")
    events = set(re.search(r'EVENTS="([^"]+)"', script).group(1).split())
    assert events == set(validator.HOOK_EVENTS)
    assert "35 documented event names" in read("validate-hook/SKILL.md")
    assert len(validator.HOOK_EVENTS) == 35


def test_hook_reference_event_table_equals_the_validator():
    table = section(read("validate-hook/references/hook-rules.md"), "## The 35 events")
    listed: set[str] = set()
    for line in table.splitlines():
        if line.startswith("|") and "`" in line:
            listed.update(re.findall(r"`([^`]+)`", line.split("|")[2]))
    assert listed == set(validator.HOOK_EVENTS)


def test_hook_skill_handler_keys_equal_the_validator():
    script = bash_block(read("validate-hook/SKILL.md"), "### Step 6:")
    known = set(json.loads(re.search(r"(\[.*?\]) as \$known", script, re.S).group(1)))
    assert known == set(validator.HOOK_HANDLER_FIELDS)
    assert "20 documented handler" in read("validate-hook/SKILL.md")
    assert len(validator.HOOK_HANDLER_FIELDS) == 20


def test_hook_skill_handler_types_equal_the_validator():
    overview = section(read("validate-hook/SKILL.md"), "## Overview")
    assert first_column_names(overview) == set(validator.HOOK_HANDLER_TYPES) | {"type"}


def test_marketplace_skill_top_level_keys_equal_the_validator():
    script = bash_block(read("validate-marketplace/SKILL.md"), "### Step 2:")
    known = set(json.loads(re.search(r"keys - (\[.*?\])", script, re.S).group(1)))
    assert known == set(validator.MARKETPLACE_TOP_LEVEL_FIELDS)
    table = section(read("validate-marketplace/references/marketplace-fields.md"), "## Top-level fields")
    assert first_column_names(table) == set(validator.MARKETPLACE_TOP_LEVEL_FIELDS)


def test_marketplace_reference_entry_fields_equal_the_validator():
    table = section(read("validate-marketplace/references/marketplace-fields.md"), "## Entry fields")
    assert first_column_names(table) == set(validator.MARKETPLACE_ENTRY_FIELDS)


def test_mcp_skill_reserved_names_equal_the_validator():
    script = bash_block(read("validate-mcp/SKILL.md"), "### Step 4:")
    reserved = set(json.loads(re.search(r"(\[.*?\]) as \$reserved", script, re.S).group(1)))
    assert reserved == set(validator.RESERVED_MCP_SERVER_NAMES)
    reference = section(read("validate-mcp/references/mcp-rules.md"), "## Reserved server names")
    assert set(re.findall(r"`([^`]+)`", reference)) == set(validator.RESERVED_MCP_SERVER_NAMES)


def test_mcp_config_validator_reserves_the_same_names():
    source = (ROOT / "scripts" / "validate-mcp-config.mjs").read_text(encoding="utf-8")
    block = re.search(r"RESERVED_SERVER_NAMES = new Set\(\[(.*?)\]\)", source, re.S).group(1)
    assert set(re.findall(r"'([^']+)'", block)) == set(validator.RESERVED_MCP_SERVER_NAMES)


def test_plugin_schema_reference_lists_every_manifest_field():
    text = read("validate-plugin/references/plugin-schema.md")
    listed: set[str] = set()
    for heading in ("## Identity and listing", "## Behaviour and configuration", "## Component keys"):
        listed |= first_column_names(section(text, heading))
    assert listed == set(validator.PLUGIN_JSON_FIELDS)


def test_plugin_schema_reference_marks_the_keys_that_replace_a_folder():
    table = section(read("validate-plugin/references/plugin-schema.md"), "## Component keys")
    replacing = {
        re.findall(r"`([^`]+)`", line.split("|")[1])[0]
        for line in table.splitlines()
        if line.startswith("|") and "**Replaces**" in line
    }
    assert replacing == set(validator.PLUGIN_JSON_REPLACES_DEFAULT)


def test_agent_reference_fields_equal_the_validator():
    text = read("validate-agent/references/agent-fields.md")
    documented = first_column_names(section(text, "## Fields Anthropic documents"))
    anthropic = {name for name, spec in validator.AGENT_FIELDS.items() if spec["source"] == "anthropic"}
    assert documented == anthropic
    ignored = section(text, "## Fields Claude Code ignores on plugin agents").split(".")[0]
    assert set(re.findall(r"`([^`]+)`", ignored)) == set(validator.AGENT_PLUGIN_RESTRICTED)
    for name, spec in validator.AGENT_FIELDS.items():
        for value in spec.get("valid", []):
            assert f"`{value}`" in text, f"{name} value {value} missing from the reference"


def test_agent_skill_names_the_four_ignored_plugin_agent_fields():
    overview = section(read("validate-agent/SKILL.md"), "## Overview")
    sentence = overview.split("**Plugin agents ignore four fields.**", 1)[1].split(".", 1)[0]
    assert set(re.findall(r"`([^`]+)`", sentence)) == set(validator.AGENT_PLUGIN_RESTRICTED)


def test_component_table_covers_every_inventoried_component():
    overview = section(read("validate-plugin/SKILL.md"), "## Overview")
    for location in validator.PLUGIN_COMPONENT_PATHS.values():
        assert f"`{location}" in overview, f"{location} missing from the component table"


# --- the skills themselves ------------------------------------------------------------


@pytest.mark.parametrize("name", SKILL_NAMES)
def test_each_validator_skill_grades_a_at_marketplace_tier(name):
    result = subprocess.run(
        [sys.executable, str(VALIDATOR_PATH), "--marketplace", "--min-grade", "A", str(SKILLS / name / "SKILL.md")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout[-2000:]
    assert "ERROR" not in result.stdout


@pytest.mark.parametrize("name", SKILL_NAMES)
def test_no_private_paths_or_vendored_copies_in_a_skill(name):
    for path in (SKILLS / name).rglob("*"):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        assert "000-projects" not in text, path
        assert "~/.claude/" not in text, path
        assert "kernel-schemas" not in text, path


def test_every_skill_reports_the_two_verdicts_or_defers_to_the_one_that_does():
    plugin = read("validate-plugin/SKILL.md")
    assert "passes Anthropic's spec; below our marketplace tier" in plugin
    assert "claude plugin validate" in section(plugin, "### Step 1:")
    wording = read("validate-plugin/references/two-verdicts.md")
    assert "Passes Anthropic's spec; below our marketplace tier" in wording
    assert "house rule" in read("validate-agent/SKILL.md")


# --- the documented checks run ---------------------------------------------------------


HOOKS = {
    "hooks": {
        "PreToolUsed": [{"hooks": [{"type": "command", "command": "x", "enabled": False}]}],
        "Stop": [
            {
                "matcher": "a(",
                "hooks": [
                    {
                        "type": "command",
                        "command": "y ${user_config.k}",
                        "if": "Bash(git *)",
                        "once": True,
                        "onFailure": "maybe",
                    },
                    {"command": "z"},
                    {"type": "http"},
                    {"type": "prompt", "prompt": "p", "continueOnBlock": "yes"},
                    {"type": "command", "command": "c", "args": "x"},
                ],
            }
        ],
        "PreToolUse": [{"matcher": "Bash", "hooks": []}, {"hooks": "no"}],
    }
}


@pytest.fixture
def hooks_file(tmp_path):
    path = tmp_path / "hooks.json"
    path.write_text(json.dumps(HOOKS), encoding="utf-8")
    return str(path)


def hook_step(number: int, hooks_file: str) -> str:
    return run(bash_block(read("validate-hook/SKILL.md"), f"### Step {number}:"), HOOKS_FILE=hooks_file)


def hook_check(name: str, hooks_file: str) -> str:
    text = read("validate-hook/references/hook-rules.md")
    return run(bash_block(text, f"### Check: {name}"), HOOKS_FILE=hooks_file)


def test_hook_wrapper_check(tmp_path, hooks_file):
    assert hook_step(2, hooks_file) == ""
    bare = tmp_path / "bare.json"
    bare.write_text('{"PreToolUse": []}', encoding="utf-8")
    assert 'not wrapped in a top-level "hooks" object' in hook_step(2, str(bare))
    empty = tmp_path / "empty.json"
    empty.write_text('{"description": "x"}', encoding="utf-8")
    assert 'no top-level "hooks" object' in hook_step(2, str(empty))


def test_hook_event_and_group_checks(hooks_file):
    assert hook_step(3, hooks_file).splitlines() == [
        "WARN PreToolUsed: not a documented hook event; a hook under it never fires"
    ]
    groups = hook_step(4, hooks_file)
    assert "WARN PreToolUse[0]: 'hooks' array is empty" in groups
    assert "FAIL PreToolUse[1]: 'hooks' must be an array, got string" in groups


def test_hook_handler_checks(hooks_file):
    handlers = hook_step(5, hooks_file).splitlines()
    assert handlers == [
        "FAIL Stop: handler has no 'type' (command, http, mcp_tool, prompt or agent)",
        "FAIL Stop: http-type handler requires 'url'",
    ]
    assert hook_step(6, hooks_file).splitlines() == [
        'WARN PreToolUsed: handler key "enabled" is not documented; Claude Code ignores it'
    ]


def test_every_documented_handler_shape_passes(tmp_path):
    handlers = [
        {"type": "command", "command": "true", "args": ["a"], "async": True, "shell": "bash", "onFailure": "block"},
        {"type": "http", "url": "https://example.invalid/hook", "headers": {}, "allowedEnvVars": []},
        {"type": "mcp_tool", "server": "plugin:demo:db", "tool": "query", "input": {}},
        {"type": "prompt", "prompt": "Check the input.", "model": "haiku", "continueOnBlock": True},
        {"type": "agent", "prompt": "Inspect the result.", "timeout": 30, "statusMessage": "checking"},
    ]
    path = tmp_path / "hooks.json"
    path.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Edit|Write", "hooks": handlers}]}}))
    for step in (2, 3, 4, 5, 6):
        assert hook_step(step, str(path)) == "", step
    for check in ("if", "args", "typed fields", "matcher patterns"):
        assert hook_check(check, str(path)) == "", check


def test_hook_conditional_field_checks(hooks_file):
    assert "on Stop this handler never runs" in hook_check("if", hooks_file)
    assert "FAIL Stop: 'args' must be a list of strings, got string" in hook_check("args", hooks_file)
    typed = hook_check("typed fields", hooks_file)
    assert 'FAIL Stop: "onFailure" must be "continue" or "block"' in typed
    assert 'FAIL Stop: "continueOnBlock" must be a boolean' in typed
    assert "NOTE Stop:" in typed
    assert "a shell-form command cannot use ${user_config.*}" in typed
    assert hook_check("matcher patterns", hooks_file).splitlines() == [
        "WARN: matcher 'a(' does not compile as a regular expression"
    ]


def test_mcp_checks(tmp_path):
    servers = {
        "good": {"command": "node", "args": ["x"], "env": {"TOKEN": "${TOKEN}"}},
        "remote": {"url": "https://a.example/mcp"},
        "plain": {
            "type": "http",
            "url": "http://api.example.com/mcp",
            "headers": {"Authorization": "Bearer abcdefghijklmnop"},
        },
        "workspace": {"command": "x", "args": "bad"},
        "inproc": {"type": "sdk"},
        "loop": {"type": "ws", "url": "ws://localhost:9000"},
    }
    text = read("validate-mcp/SKILL.md")
    for body in ({"mcpServers": servers}, servers):
        path = tmp_path / "mcp.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        assert run(bash_block(text, "### Step 2:"), MCP_FILE=str(path)).startswith("servers: good, inproc, loop,")
        types = run(bash_block(text, "### Step 3:"), MCP_FILE=str(path)).splitlines()
        assert [line.split(":")[0] for line in types] == ["FAIL remote", "FAIL inproc"]
        rest = run(bash_block(text, "### Step 4:"), MCP_FILE=str(path))
        assert "WARN plain: unencrypted URL to a host that is not this machine" in rest
        assert "WARN plain: Authorization looks like a credential" in rest
        assert "abcdefghijklmnop" not in rest
        assert "FAIL workspace: the name is reserved by Claude Code" in rest
        assert "FAIL workspace: args must be a list" in rest
        assert "good" not in rest and "loop" not in rest


def test_marketplace_checks(tmp_path):
    root = tmp_path / "market"
    (root / ".claude-plugin").mkdir(parents=True)
    (root / "plugins" / "ok" / ".claude-plugin").mkdir(parents=True)
    (root / "plugins" / "ok" / ".claude-plugin" / "plugin.json").write_text('{"name": "ok", "version": "2.0.0"}')
    catalog = root / ".claude-plugin" / "marketplace.json"
    catalog.write_text(
        json.dumps(
            {
                "name": "my market",
                "owner": {"email": "x"},
                "extra": 1,
                "plugins": [
                    {"name": "ok", "source": "./plugins/ok", "version": "1.0.0"},
                    {"name": "gone", "source": "./plugins/gone"},
                    {"name": "short", "source": "your-org/linter"},
                    {"name": "u", "source": "https://example.com/x.git"},
                    {"name": "gh", "source": {"source": "github", "repo": "a/b"}},
                    {"name": "svn", "source": {"source": "svn"}},
                    {"name": "ok", "source": {"source": "npm"}},
                ],
            }
        ),
        encoding="utf-8",
    )
    text = read("validate-marketplace/SKILL.md")
    top = run(bash_block(text, "### Step 2:"), CATALOG=str(catalog))
    assert 'FAIL: marketplace name "my market"' in top
    assert 'FAIL: "owner.name" is required' in top
    assert 'WARN: top-level key "extra" is not documented' in top
    entries = run(bash_block(text, "### Step 3:"), CATALOG=str(catalog)).splitlines()
    assert [line.split(":")[0] for line in entries] == ["FAIL short", "FAIL u", "FAIL svn", "FAIL ok"]
    assert run(bash_block(text, "### Step 4:"), CATALOG=str(catalog)).splitlines() == [
        "FAIL gone: source './plugins/gone' is not a directory under the marketplace root"
    ]
    last = run(bash_block(text, "### Step 5:"), CATALOG=str(catalog))
    assert "FAIL ok: listed 2 times" in last
    assert "WARN ok: the entry says version 1.0.0 and plugin.json says 2.0.0; plugin.json wins" in last


def test_marketplace_checks_pass_on_the_repository_catalog():
    catalog = ROOT / ".claude-plugin" / "marketplace.json"
    text = read("validate-marketplace/SKILL.md")
    for step in (2, 3, 4):
        output = run(bash_block(text, f"### Step {step}:"), CATALOG=str(catalog))
        assert "FAIL" not in output, output[:2000]


def test_agent_body_check(tmp_path):
    agent = tmp_path / "agent.md"
    agent.write_text(
        "---\nname: t\ndescription: x\ntools: [Read, mcp__a__one, mcp__a__unused, 'mcp__b__*']\n---\n"
        "Use mcp__a__one, then mcp__b__two and mcp__c__three.\n",
        encoding="utf-8",
    )
    script = bash_block(read("validate-agent/references/body-allowlist-check.md"), "### Step 1:")
    assert run(script, AGENT=str(agent)).splitlines() == [
        "BLOCK: body names mcp__c__three but the allowlist does not grant it",
        "WARN: allowlist grants mcp__a__unused but the body never mentions it",
    ]
