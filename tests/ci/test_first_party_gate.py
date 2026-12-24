"""The first-party gate blocks on owned errors, reports mirror errors, and fails closed.

Each test builds a throwaway repository tree and feeds the gate canned validator
output, so nothing here runs the real validators or depends on the live corpus.
"""

import importlib.util
import json
import sys
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github/workflows/validate-plugins.yml"

_spec = importlib.util.spec_from_file_location("first_party_gate", REPO_ROOT / "scripts/ci/first_party_gate.py")
gate_module = importlib.util.module_from_spec(_spec)
sys.modules["first_party_gate"] = gate_module
_spec.loader.exec_module(gate_module)

GateError = gate_module.GateError

OWNED_AGENT = "plugins/devops/owned/agents/owned.md"
MIRROR_AGENT = "plugins/community/mirrored/agents/mirrored.md"
MIRROR_README = "plugins/community/mirrored/agents/README.md"
MIRROR_MANIFEST = "plugins/community/mirrored/.claude-plugin/plugin.json"
OWNED_SKILL = "plugins/devops/owned/skills/owned/SKILL.md"
MIRROR_SKILL = "plugins/community/mirrored/skills/mirrored/SKILL.md"
MIRROR_COMMAND = "plugins/community/mirrored/commands/go.md"


@pytest.fixture
def repo(tmp_path):
    for rel in (
        OWNED_AGENT,
        MIRROR_AGENT,
        MIRROR_README,
        MIRROR_MANIFEST,
        OWNED_SKILL,
        MIRROR_SKILL,
        MIRROR_COMMAND,
    ):
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x\n")
    (tmp_path / "plugins/community/mirrored/.source.json").write_text("{}\n")
    return tmp_path


def agents_report(blocks, total):
    lines = ["Found 3 agent files", ""]
    for path, kind, errors, fatal in blocks:
        suffix = " FATAL - No frontmatter found" if fatal else ""
        lines.append(f"❌ {path} ({kind}):{suffix}")
        lines.extend(f"   ERROR: [agent] problem {index}" for index in range(errors))
        lines.append("   WARN: [agent] a warning is not an error")
    lines += ["", "❌ With errors: 2", "✅ Fully compliant: 1"]
    if total is not None:
        lines.append(f"❌ Validation FAILED with {total} errors (standard tier)")
    return "\n".join(lines) + "\n"


def runner_for(returncode, stdout, stderr=""):
    def run(command, root):
        return returncode, stdout, stderr

    return run


# --- ownership -------------------------------------------------------------


def test_file_under_a_source_json_directory_is_a_mirror(repo):
    assert gate_module.is_mirror(MIRROR_AGENT, repo) is True
    assert gate_module.is_mirror(MIRROR_MANIFEST, repo) is True


def test_file_with_no_source_json_ancestor_is_first_party(repo):
    assert gate_module.is_mirror(OWNED_AGENT, repo) is False


def test_source_json_in_a_sibling_plugin_does_not_reclassify_an_owned_file(repo):
    (repo / "plugins/devops/other").mkdir()
    (repo / "plugins/devops/other/.source.json").write_text("{}\n")
    assert gate_module.is_mirror(OWNED_AGENT, repo) is False


def test_path_outside_the_repository_is_rejected(repo):
    with pytest.raises(GateError):
        gate_module.repo_relative("/etc/passwd", repo)
    with pytest.raises(GateError):
        gate_module.repo_relative("../elsewhere/agent.md", repo)


def test_classify_rejects_an_error_for_a_file_that_does_not_exist(repo):
    with pytest.raises(GateError):
        gate_module.classify({"plugins/devops/owned/agents/ghost.md": 1}, repo)


# --- agent validator output -------------------------------------------------


def test_agent_errors_are_attributed_to_their_files(repo):
    text = agents_report(
        [(OWNED_AGENT, "agent", 2, False), (MIRROR_AGENT, "agent", 3, False), (MIRROR_README, "agent", 0, True)],
        total=6,
    )
    assert gate_module.parse_agents_output(text, 1, repo) == {OWNED_AGENT: 2, MIRROR_AGENT: 3, MIRROR_README: 1}


def test_plugin_manifest_errors_are_attributed_too(repo):
    text = agents_report([(MIRROR_MANIFEST, "plugin.json", 1, False)], total=1)
    assert gate_module.parse_agents_output(text, 1, repo) == {MIRROR_MANIFEST: 1}


def test_clean_agent_run_has_no_errors(repo):
    assert gate_module.parse_agents_output("Found 3 agent files\n✅ Fully compliant: 3\n", 0, repo) == {}


@pytest.mark.parametrize(
    "text_total, returncode",
    [
        (5, 1),  # validator says 5, only 2 attributable
        (None, 1),  # failed with no total line
        (2, 0),  # exit 0 while reporting errors
        (2, 2),  # operational failure status
        (2, 127),
    ],
)
def test_agent_output_that_cannot_be_reconciled_is_rejected(repo, text_total, returncode):
    text = agents_report([(OWNED_AGENT, "agent", 2, False)], total=text_total)
    with pytest.raises(GateError):
        gate_module.parse_agents_output(text, returncode, repo)


def test_error_line_before_any_file_header_is_rejected(repo):
    text = "   ERROR: [agent] orphan\n❌ Validation FAILED with 1 errors (standard tier)\n"
    with pytest.raises(GateError):
        gate_module.parse_agents_output(text, 1, repo)


def test_two_total_lines_are_rejected(repo):
    text = agents_report([(OWNED_AGENT, "agent", 1, False)], total=1)
    text += "❌ Validation FAILED with 1 errors (standard tier)\n"
    with pytest.raises(GateError):
        gate_module.parse_agents_output(text, 1, repo)


# --- ccpi validate --strict --json -------------------------------------------


def cli_report(repo, skills=(), frontmatter=(), skills_with_errors=None, frontmatter_errors=None, has_errors=None):
    skill_results = [{"file": str(repo / rel), "errors": [], "warnings": [], **extra} for rel, extra in skills]
    fm_results = [{"file": str(repo / rel), "fileType": "command", "errors": [], **extra} for rel, extra in frontmatter]
    failing_skills = sum(1 for r in skill_results if r["errors"] or r.get("fatal"))
    failing_fm = sum(1 for r in fm_results if r["errors"] or r.get("error"))
    return json.dumps(
        {
            "skills": {
                "total": len(skill_results),
                "withErrors": failing_skills if skills_with_errors is None else skills_with_errors,
                "results": skill_results,
            },
            "frontmatter": {
                "total": len(fm_results),
                "errors": failing_fm if frontmatter_errors is None else frontmatter_errors,
                "results": fm_results,
            },
            "hasErrors": bool(failing_skills or failing_fm) if has_errors is None else has_errors,
            "hasWarnings": False,
        }
    )


def test_cli_errors_are_attributed_including_fatal_and_strict_error(repo):
    text = cli_report(
        repo,
        skills=[(OWNED_SKILL, {"errors": ["a", "b"]}), (MIRROR_SKILL, {"fatal": "No YAML frontmatter found"})],
        frontmatter=[(MIRROR_COMMAND, {"error": "Invalid YAML"})],
    )
    assert gate_module.parse_cli_output(text, 1, repo) == {OWNED_SKILL: 2, MIRROR_SKILL: 1, MIRROR_COMMAND: 1}


def test_cli_warnings_alone_are_not_errors(repo):
    text = cli_report(repo, skills=[(OWNED_SKILL, {"warnings": ["Missing enterprise field: author"]})])
    assert gate_module.parse_cli_output(text, 0, repo) == {}


@pytest.mark.parametrize(
    "overrides, returncode",
    [
        ({"skills_with_errors": 3}, 1),  # summary counts more failing skills than listed
        ({"frontmatter_errors": 2}, 1),  # summary counts frontmatter failures that are not listed
        ({"has_errors": False}, 1),  # listed errors but hasErrors false
        ({}, 0),  # errors listed but exit 0
        ({}, 2),  # unexpected exit status
    ],
)
def test_cli_output_that_cannot_be_reconciled_is_rejected(repo, overrides, returncode):
    text = cli_report(repo, skills=[(MIRROR_SKILL, {"errors": ["a"]})], **overrides)
    with pytest.raises(GateError):
        gate_module.parse_cli_output(text, returncode, repo)


def test_cli_output_that_is_not_json_is_rejected(repo):
    with pytest.raises(GateError):
        gate_module.parse_cli_output("Validation failed: boom\n", 1, repo)


def test_cli_json_missing_a_section_is_rejected(repo):
    with pytest.raises(GateError):
        gate_module.parse_cli_output(json.dumps({"skills": {"results": [], "withErrors": 0}}), 0, repo)


# --- exit status -------------------------------------------------------------


def test_first_party_error_blocks(repo, capsys):
    text = agents_report([(OWNED_AGENT, "agent", 1, False), (MIRROR_AGENT, "agent", 4, False)], total=5)
    assert gate_module.gate("agents", repo, runner_for(1, text)) == gate_module.EXIT_FIRST_PARTY
    out = capsys.readouterr().out
    assert OWNED_AGENT in out and "RESULT: FAILED" in out


def test_mirror_only_errors_pass_and_are_reported(repo, capsys):
    text = agents_report([(MIRROR_AGENT, "agent", 4, False), (MIRROR_README, "agent", 0, True)], total=5)
    assert gate_module.gate("agents", repo, runner_for(1, text)) == gate_module.EXIT_OK
    out = capsys.readouterr().out
    assert "5 error(s) in 2 file(s)" in out and "plugins/community/mirrored" in out and "RESULT: PASSED" in out


def test_clean_run_passes(repo):
    assert gate_module.gate("agents", repo, runner_for(0, "✅ Fully compliant: 3\n")) == gate_module.EXIT_OK


def test_unreconciled_output_fails_closed(repo, capsys):
    text = agents_report([(MIRROR_AGENT, "agent", 4, False)], total=9)
    assert gate_module.gate("agents", repo, runner_for(1, text)) == gate_module.EXIT_UNRECONCILED
    assert "failing closed" in capsys.readouterr().err


def test_validator_that_cannot_start_fails_closed(repo):
    def missing(command, root):
        raise FileNotFoundError(command[0])

    assert gate_module.gate("cli", repo, missing) == gate_module.EXIT_UNRECONCILED


def test_cli_first_party_error_blocks(repo):
    text = cli_report(repo, skills=[(OWNED_SKILL, {"errors": ["a"]})])
    assert gate_module.gate("cli", repo, runner_for(1, text)) == gate_module.EXIT_FIRST_PARTY


def test_cli_mirror_only_errors_pass(repo):
    text = cli_report(repo, frontmatter=[(MIRROR_COMMAND, {"errors": ["too long"]})])
    assert gate_module.gate("cli", repo, runner_for(1, text)) == gate_module.EXIT_OK


# --- workflow contract --------------------------------------------------------


def _steps(job):
    return yaml.safe_load(WORKFLOW.read_text())["jobs"][job]["steps"]


def _run_of(job, needle):
    matches = [step["run"] for step in _steps(job) if needle in (step.get("run") or "")]
    assert len(matches) == 1, f"expected exactly one {job} step running {needle!r}, found {len(matches)}"
    return matches[0]


def _command_lines(run, needle):
    return [line.strip() for line in run.splitlines() if needle in line and not line.strip().startswith("#")]


def test_agent_step_runs_the_gate_without_swallowing_its_status():
    run = _run_of("validate", "first_party_gate.py agents")
    assert _command_lines(run, "first_party_gate.py") == ["python3 scripts/ci/first_party_gate.py agents"]
    assert "--agents-only" not in run, "the agent validator must be reached through the gate only"


def test_cli_step_runs_the_gate_without_swallowing_its_status():
    run = _run_of("test", "first_party_gate.py cli")
    assert _command_lines(run, "first_party_gate.py") == ["python3 scripts/ci/first_party_gate.py cli"]
    assert not _command_lines(run, "index.js validate"), "ccpi validate must be reached through the gate only"


def test_mcp_step_runs_only_the_blocking_structural_gate():
    run = _run_of("validate", "validate-mcp-config.mjs")
    assert _command_lines(run, "validate-mcp-config.mjs") == ["node scripts/validate-mcp-config.mjs --gate-unambiguous"]


def test_no_report_only_deadline_marker_remains_in_the_workflow():
    assert "REPORT-ONLY-UNTIL:" not in WORKFLOW.read_text()
