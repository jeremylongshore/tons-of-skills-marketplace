"""TwinMind task checker: planted answers, refusals, answer shapes and the save hook. Offline."""

import csv
import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/saas-packs/twinmind-pack/skills/twinmind-task-checker"
CHECK = SKILL / "scripts/check_tasks.py"
HOOK = SKILL / "scripts/save_answer.py"
TRUTH = json.loads((SKILL / "fixtures/ground-truth.json").read_text())
PADDING = "\n".join(f"Dana: This is ordinary talk number {n} about the weather and lunch." for n in range(8))

spec = importlib.util.spec_from_file_location("twinmind_check_tasks", CHECK)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def saved(folder, name, tool, answer, by="hook"):
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(json.dumps({"saved_by": by, "saved_at": "now", "tool": tool, "answer": answer}))


def run(tmp_path, transcript, task=None, missing=None, tasks=("Send the report",), fetch=None, by="hook"):
    """One meeting, one task: returns (exit code, stderr or rows, stdout)."""
    answers = tmp_path / "answers"
    saved(answers, "1.json", "todo_search", {"tasks": [{"title": t} for t in tasks]}, by)
    saved(answers, "2.json", "fetch", fetch or {"summary": "Dana owns the budget review", "transcript": transcript}, by)
    row = {"task": "Send the report", "owner": None, "due": None, "done": False, "meeting": "2.json", "quote": None}
    claims = {"tasks": [{**row, **(task or {})}], "missing": [{**row, **m} for m in missing or []]}
    (tmp_path / "claims.json").write_text(json.dumps(claims))
    out = tmp_path / "out"
    done = subprocess.run(
        [sys.executable, CHECK, answers, tmp_path / "claims.json", "--as-of", "2026-12-14", "--out-dir", out],
        capture_output=True,
        text=True,
    )
    if done.returncode == 2:
        return 2, done.stderr, done.stdout
    return done.returncode, list(csv.DictReader((out / "tasks.csv").open())), done.stdout


def state(tmp_path, transcript, **task):
    code, rows, _ = run(tmp_path, transcript + "\n" + PADDING, task)
    assert code != 2, rows
    return rows[0]["state"]


def test_every_planted_answer_is_reproduced(tmp_path):
    out = tmp_path / "out"
    args = [sys.executable, CHECK, SKILL / "fixtures/answers", SKILL / "fixtures/claims.json"]
    done = subprocess.run([*args, "--as-of", TRUTH["as_of"], "--out-dir", out], capture_output=True, text=True)
    rows = list(csv.DictReader((out / "tasks.csv").open()))
    assert done.returncode == 1
    assert {r["task"]: r["state"] for r in rows} == TRUTH["states"]
    assert [r["task"] for r in rows if r["overdue"] == "yes"] == TRUTH["overdue"]
    billing = next(r for r in rows if "billing" in r["task"])
    assert "stays where it is until March" in billing["closest_words"]


def test_the_worked_example_is_real_output():
    done = subprocess.run(
        [sys.executable, CHECK, SKILL / "fixtures/answers", SKILL / "fixtures/claims.json", "--as-of", TRUTH["as_of"]],
        capture_output=True,
        text=True,
    )
    example = (SKILL / "references/worked-example.md").read_text()
    table = done.stdout.split("## Rows\n\n")[1].split("\n\n")[0]
    assert re.sub(r"[ -]+", " ", table) in re.sub(r"[ -]+", " ", example)


def test_an_all_good_list_exits_zero(tmp_path):
    code, rows, _ = run(
        tmp_path,
        "Dana: I'll send the report tomorrow.\n" + PADDING,
        {"quote": "I'll send the report tomorrow", "owner": "Dana"},
    )
    assert code == 0 and rows[0]["action"] == "keep"


def test_owner_differs_only_when_the_speaker_promises_for_themselves(tmp_path):
    line = "Marcus: Priya, I will send the report tomorrow."
    assert state(tmp_path / "a", line, owner="Priya", quote="I will send the report tomorrow") == "owner-differs"
    line = "Marcus: Priya will send the report tomorrow."
    assert state(tmp_path / "b", line, owner="Priya", quote="Priya will send the report tomorrow") == "said"


@pytest.fixture(autouse=True)
def _folders(tmp_path):
    for name in "abcd":
        (tmp_path / name).mkdir()


def test_numbered_speakers_and_unlabelled_lines_never_accuse(tmp_path):
    quote = "I will send the report tomorrow"
    assert state(tmp_path / "a", f"Speaker 1: Priya, {quote}.", owner="Priya", quote=quote) == "said"
    assert state(tmp_path / "b", f"Thanks Priya. {quote}.", owner="Priya", quote=quote) == "said"


def test_timestamps_before_the_speaker_are_understood(tmp_path):
    quote = "I will send the report tomorrow"
    assert state(tmp_path / "a", f"[00:12:04] Marcus: Priya, {quote}.", owner="Priya", quote=quote) == "owner-differs"
    assert state(tmp_path / "b", f"Marcus (12:04): Priya, {quote}.", owner="Priya", quote=quote) == "owner-differs"


def test_a_segment_list_keeps_its_speakers(tmp_path):
    parts = [{"speaker": "Marcus", "text": "Priya, I will send the report tomorrow."}]
    parts += [{"speaker": "Dana", "text": line} for line in PADDING.splitlines()]
    task = {"owner": "Priya", "quote": "I will send the report tomorrow"}
    code, rows, _ = run(tmp_path, "", task, fetch={"transcript_segments": parts})
    assert rows[0]["state"] == "owner-differs" and code == 1


def test_an_idea_is_not_a_promise_but_a_firm_answer_is(tmp_path):
    assert (
        state(tmp_path / "a", "Dana: Maybe we could send the report.", quote="Maybe we could send the report")
        == "maybe"
    )
    assert (
        state(tmp_path / "b", "Dana: I'll send it, maybe on Friday.", quote="I'll send it, maybe on Friday") == "said"
    )


def test_an_unnamed_owner_is_reported(tmp_path):
    assert (
        state(tmp_path / "a", "Dana: We will send the report.", owner="Gregor", quote="We will send the report")
        == "owner-not-named"
    )


def test_text_answers_use_the_part_after_the_transcript_heading(tmp_path):
    text = (
        "# Weekly\nSummary: Dana will send the summary report.\n\n## Transcript\nDana: I'll send the report tomorrow.\n"
        + PADDING
    )
    code, rows, _ = run(
        tmp_path / "a", "", {"quote": "I'll send the report tomorrow"}, fetch=[{"type": "text", "text": text}]
    )
    assert rows[0]["state"] == "said"
    code, error, _ = run(
        tmp_path / "b", "", {"quote": "Dana will send the summary report"}, fetch=[{"type": "text", "text": text}]
    )
    assert code == 2 and "own summary" in error


def test_an_unmarked_answer_is_never_called_a_transcript(tmp_path):
    code, rows, out = run(
        tmp_path, "", {"quote": "Dana will send the report"}, fetch="Notes. Dana will send the report. " + PADDING
    )
    assert rows[0]["state"] == "source-unclear" and "no part marked as the transcript" in out


@pytest.mark.parametrize(
    ("task", "message"),
    [
        ({"quote": "I promise to send the report"}, "not in 2.json"),
        ({"quote": "Dana owns the budget review"}, "own summary"),
        ({"quote": "send the report"}, "at least 4 words"),
        ({"quote": "I'll send the report tomorrow", "meeting": None}, "needs the saved meeting"),
        ({"task": "Send a report"}, "not in the saved task list"),
        ({"meeting": "9.json"}, "not a saved fetch answer"),
        ({"due": "Friday"}, "YYYY-MM-DD"),
    ],
)
def test_claims_that_do_not_match_are_refused_and_write_nothing(tmp_path, task, message):
    code, error, out = run(tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, task)
    assert code == 2 and message in error and not out and not (tmp_path / "out").exists()


def test_a_listed_task_cannot_be_called_missing(tmp_path):
    found = [{"quote": "I'll send the report tomorrow"}]
    code, error, _ = run(tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, missing=found)
    assert code == 2 and "not missing" in error


def test_tasks_left_out_of_the_claims_are_counted(tmp_path):
    task = {"quote": "I'll send the report tomorrow"}
    code, _, out = run(
        tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, task, tasks=("Send the report", "B", "C")
    )
    assert code == 1 and "3 entries and 1 were checked" in out


def test_copied_answers_are_marked_and_never_exit_zero(tmp_path):
    task = {"quote": "I'll send the report tomorrow"}
    code, _, out = run(tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, task, by="assistant")
    assert code == 1 and "the assistant, copied" in out


def test_curly_quotes_and_case_do_not_matter(tmp_path):
    assert (
        state(tmp_path / "a", "Dana: I\u2019LL send the   report, tomorrow.", quote="i'll send the report tomorrow")
        == "said"
    )


def test_part_of_a_word_is_not_a_match(tmp_path):
    code, error, _ = run(tmp_path, "Dana: I'll send the reporters home.\n" + PADDING, {"quote": "I'll send the report"})
    assert code == 2 and "not in 2.json" in error


def test_output_is_private_safe_for_spreadsheets_and_never_overwritten(tmp_path):
    transcript = "Dana: =cmd I will send the report tomorrow.\n" + PADDING
    code, rows, _ = run(tmp_path, transcript, {"quote": "=cmd I will send the report tomorrow"})
    assert rows[0]["quote"].startswith("'=") and rows[0]["owner"] == ""
    out = tmp_path / "out"
    assert stat.S_IMODE(out.stat().st_mode) == 0o700
    assert {stat.S_IMODE(p.stat().st_mode) for p in out.iterdir()} == {0o600}
    code, error, _ = run(tmp_path, transcript, {})
    assert code == 2 and "already exists" in error


def hook(tmp_path, event, script=HOOK):
    env = {**os.environ, "XDG_STATE_HOME": str(tmp_path / "state")}
    return subprocess.run([sys.executable, script], input=event, capture_output=True, text=True, env=env)


def test_the_hook_saves_the_answer_unchanged_and_privately(tmp_path):
    answer = [{"type": "text", "text": "Dana: I\u2019ll send it. \u2705"}]
    event = {
        "session_id": "../s-1",
        "tool_name": "mcp__claude_ai_TwinMind__fetch",
        "tool_input": {"id": "m"},
        "tool_response": answer,
    }
    for number in (1, 2):
        done = hook(tmp_path, json.dumps(event))
        path = Path(json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"].split(": ", 1)[1])
        assert path == tmp_path / f"state/twinmind-task-checker/s-1/{number:03d}-fetch.json"
        assert json.loads(path.read_text())["answer"] == answer
        assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700


@pytest.mark.parametrize("tool", ["mcp__github__fetch", "Bash", "mcp__twinmind__delete"])
def test_the_hook_ignores_other_tools(tmp_path, tool):
    done = hook(tmp_path, json.dumps({"tool_name": tool, "tool_response": "x"}))
    assert done.returncode == 0 and not done.stdout and not (tmp_path / "state").exists()


@pytest.mark.parametrize("event", ["", "[]", "{"])
def test_a_broken_event_never_blocks_the_tool(tmp_path, event):
    assert hook(tmp_path, event).returncode in (0, 1)


def test_the_skill_registers_the_hook_and_survives_without_the_plugin(tmp_path):
    front = yaml.safe_load((SKILL / "SKILL.md").read_text().split("---\n")[1])
    entry = front["hooks"]["PostToolUse"][0]
    for name in ("mcp__twinmind__fetch", "mcp__claude_ai_TwinMind__todo_search"):
        assert re.fullmatch(entry["matcher"], name)
    assert not re.fullmatch(entry["matcher"], "mcp__github__fetch")
    command = entry["hooks"][0]["command"]
    event = json.dumps({"session_id": "s", "tool_name": "mcp__twinmind__fetch", "tool_response": "x"})
    for root, saves in ((SKILL.parents[1], True), (tmp_path, False)):
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(root), "XDG_STATE_HOME": str(tmp_path / "state")}
        done = subprocess.run(["sh", "-c", command], input=event, capture_output=True, text=True, env=env)
        assert done.returncode == 0 and bool(done.stdout) is saves
