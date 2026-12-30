"""TwinMind task checker: planted answers, refusals, answer shapes and the save hook. Offline."""

import csv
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


def saved(folder, name, tool, answer, by="hook"):
    (folder / name).write_text(json.dumps({"saved_by": by, "saved_at": "now", "tool": tool, "answer": answer}))


def run(tmp_path, transcript, task=None, missing=None, tasks=("Send the report",), fetch=None, by="hook"):
    """One meeting, one task: returns (exit code, stderr or rows, stdout)."""
    answers = tmp_path / "answers"
    answers.mkdir(parents=True)
    owner = (task or {}).get("listed_owner", (task or {}).get("owner"))
    saved(answers, "1.json", "todo_search", {"tasks": [{"title": t, "assignee": owner} for t in tasks]}, by)
    saved(
        answers,
        "2.json",
        "fetch",
        fetch if fetch is not None else {"summary": "Dana owns the budget review", "transcript": transcript},
        by,
    )
    row = {"task": "Send the report", "owner": None, "due": None, "done": False, "meeting": "2.json", "quote": None}
    claims = {
        "tasks": [{**row, **{k: v for k, v in (task or {}).items() if k != "listed_owner"}}],
        "missing": [{**row, **m} for m in missing or []],
    }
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


Q = "I will send the report tomorrow"
TALK = "Marcus: Good morning all.\nPriya: Morning, Marcus."


def verdict(tmp_path, transcript, quote=Q, owner="Priya", **fetch):
    """State, action and exit code for one task that TwinMind gave to the owner."""
    tasks = [f"Send the report {owner or ''}".strip()]
    task = {"task": tasks[0], "owner": owner, "quote": quote}
    code, rows, _ = run(tmp_path, f"{TALK}\n{transcript}\n{PADDING}", task, tasks=tasks, fetch=fetch or None)
    assert code != 2, rows
    return rows[0]["state"], code


@pytest.mark.parametrize(
    ("line", "quote", "expected"),
    [
        ("Priya: I will send the report tomorrow.", Q, "said"),
        ("Priya: I'll send the report, don't worry.", "I'll send the report", "said"),
        ("Priya: I sent the report this morning.", "I sent the report this morning", "said"),
        ("Marcus: Priya, please send the report tomorrow.", "please send the report tomorrow", "said"),
        ("Marcus: Can you send the report? Priya: Sure, I will.", "Can you send the report Sure I will", "said"),
        ("Priya: I won't send the report tomorrow morning.", "send the report tomorrow morning", "maybe"),
        ("Priya: I can't send the report tomorrow.", "I can't send the report tomorrow", "maybe"),
        ("Priya: We are not going to send the report.", "going to send the report", "maybe"),
        ("Marcus: Priya, can you send the report tomorrow?", "can you send the report tomorrow", "maybe"),
        ("Priya: Maybe someday we send the report to Acme.", "send the report to Acme", "maybe"),
        ("Priya: The report was sent last year.", "The report was sent last year", "maybe"),
    ],
)
def test_the_whole_sentence_decides_whether_it_is_a_promise(tmp_path, line, quote, expected):
    assert verdict(tmp_path, line, quote)[0] == expected


@pytest.mark.parametrize(
    "line",
    [
        f"Marcus: Priya, {Q}.",
        f"[00:12:04] Marcus: Priya, {Q}.",
        f"Marcus (12:04): Priya, {Q}.",
        f"Marcus [00:12:04]: Priya, {Q}.",
        f"**Marcus:** Priya, {Q}.",
        f"- Marcus: Priya, {Q}.",
        f"<v Marcus>Priya, {Q}.",
        f"Marcus\nPriya, {Q}.\n\nMarcus\nThat is all.\n\nDana\nThanks.",
        f"Marcus 0:12\nPriya, {Q}.",
        f"Dana: Morning all. Marcus: Yes. Priya, {Q}. Dana: Thanks.",
    ],
)
def test_another_speaker_is_recognised_in_common_layouts(tmp_path, line):
    assert verdict(tmp_path, line) == ("owner-differs", 1)
    assert verdict(tmp_path / "a", line.replace("Marcus", "TMP").replace("Priya, ", "").replace("TMP", "Priya")) == (
        "said",
        0,
    )


@pytest.mark.parametrize(
    "segment",
    [
        {"speaker": "Marcus", "text": f"Priya,\n{Q}."},
        {"speaker_label": "Marcus", "utterance": f"Priya, {Q}."},
        {"speakerName": "Marcus", "speaker_id": 4, "content": f"Priya, {Q}."},
        {"speaker": {"id": "x", "name": "Marcus"}, "text": f"Priya, {Q}."},
    ],
)
def test_a_segment_list_keeps_its_speakers(tmp_path, segment):
    key = next(k for k, v in segment.items() if "speaker" in k and v != 4)
    rest = [
        {**segment, key: segment[key], "text": line, "utterance": line, "content": line}
        for line in PADDING.splitlines()
    ]
    assert verdict(tmp_path, "", transcript_segments=[segment, *rest], status="ready") == ("owner-differs", 1)


@pytest.mark.parametrize(
    "label",
    ["SPEAKER_00", "Speaker 1", "Speaker1", "S1", "Participant 1", "Host", "Me", "You", "One more thing", "Budget"],
)
def test_an_unknown_speaker_never_accuses_and_never_passes_silently(tmp_path, label):
    assert verdict(tmp_path, f"{label}: Priya, {Q}.") == ("said", 1)


@pytest.mark.parametrize(
    "line",
    [
        "I can confirm Priya will send the report.",
        "Let me ask Priya to send the report.",
        "I need to get the report from you by Friday.",
    ],
)
def test_i_without_taking_the_task_is_not_an_accusation(tmp_path, line):
    assert verdict(tmp_path, f"Marcus: {line}", line)[0] == "owner-unclear"


@pytest.mark.parametrize(
    ("speaker", "owner", "expected"),
    [
        ("Jose", "Jos\u00e9", "said"),
        ("\u0141ukasz", "Lukasz", "said"),
        ("Priya", "Dr. Priya Shah", "said"),
        ("Priya", "Shah, Priya", "said"),
        ("Priya S", "Priya Shah", "said"),
        ("Priya Kapoor", "Priya Shah", "owner-differs"),
        ("Tom", "Tomas", "owner-unclear"),
        ("Dana", "Gregor", "owner-differs"),
    ],
)
def test_names_are_compared_like_a_person_would(tmp_path, speaker, owner, expected):
    lines = f"{speaker}: {Q}.\n{speaker}: That is all from me."
    assert verdict(tmp_path, lines, owner=owner)[0] == expected


def test_an_unnamed_or_other_owner_is_unclear(tmp_path):
    assert (
        verdict(tmp_path / "a", "Dana: We will send the report.", "We will send the report", "Gregor")[0]
        == "owner-unclear"
    )
    assert (
        verdict(tmp_path / "b", "Marcus: Hello.\nDana: Marcus will send the report.", "Marcus will send the report")[0]
        == "owner-unclear"
    )
    assert verdict(tmp_path / "c", "Dana: We will send the report.", "We will send the report") == ("said", 1)


@pytest.mark.parametrize(
    "fetch",
    [
        {"text": f"## Transcript\n{TALK}\n{PADDING}\n## Summary\nPriya will send the report tomorrow."},
        {"text": f"Transcript:\n{TALK}\n{PADDING}\n**Action items:** Priya will send the report tomorrow."},
        {"transcript_summary": "Priya will send the report tomorrow", "transcript": PADDING},
    ],
)
def test_a_summary_is_never_evidence(tmp_path, fetch):
    code, error, _ = run(tmp_path, "", {"quote": "Priya will send the report tomorrow"}, fetch=fetch)
    assert code == 2 and "own summary" in error


@pytest.mark.parametrize(
    ("fetch", "expected"),
    [
        ({"summary": PADDING, "transcript": ""}, "thin-transcript"),
        ({"summary": PADDING, "transcript": None}, "thin-transcript"),
        ({"text": f"{PADDING}\n## Transcript\n"}, "thin-transcript"),
        ({"text": "Daily tool call limit reached. Try again tomorrow."}, "source-unclear"),
        ({"summary": PADDING}, "source-unclear"),
        ({"transcript_id": "tr_9", "content": f"## Transcript\n{PADDING}"}, "not-found"),
    ],
)
def test_no_words_found_is_told_apart_from_no_transcript(tmp_path, fetch, expected):
    _, rows, _ = run(tmp_path, "", {}, fetch=fetch)
    assert rows[0]["state"] == expected


def test_both_parts_of_a_repeated_transcript_heading_count(tmp_path):
    text = f"## Transcript\nDana: I'll send the report tomorrow.\n## Notes\nNone\n## Transcript\n{PADDING}"
    _, rows, _ = run(tmp_path, "", {"quote": "I'll send the report tomorrow"}, fetch={"text": text})
    assert rows[0]["state"] == "said"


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
        ({"done": "false"}, "true or false"),
        ({"owner": "Priya", "listed_owner": "Marcus"}, "does not give this task to Priya"),
    ],
)
def test_claims_that_do_not_match_are_refused_and_write_nothing(tmp_path, task, message):
    code, error, out = run(tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, task)
    assert code == 2 and message in error and not out and not (tmp_path / "out").exists()


def test_a_listed_task_cannot_be_called_missing(tmp_path):
    found = [{"quote": "I'll send the report tomorrow"}]
    code, error, _ = run(tmp_path, "Dana: I'll send the report tomorrow.\n" + PADDING, missing=found)
    assert code == 2 and "not missing" in error


def test_a_missing_promise_may_resemble_a_listed_task_but_needs_the_right_owner(tmp_path):
    transcript = f"{TALK}\nPriya: I will send the report tomorrow.\n{PADDING}"
    found = {"task": "Send the report", "owner": "Priya", "quote": Q}
    listed = {"task": "Send the report to Acme"}
    code, rows, _ = run(tmp_path / "a", transcript, listed, [found], tasks=["Send the report to Acme"])
    assert code == 1 and "missing" in {r["state"] for r in rows}
    code, error, _ = run(
        tmp_path / "b", transcript, listed, [{**found, "owner": "Marcus"}], tasks=["Send the report to Acme"]
    )
    assert code == 2 and "correct the owner" in error


def test_reading_the_list_twice_does_not_count_tasks_twice(tmp_path):
    task = {"quote": "I'll send the report tomorrow"}
    transcript = "Dana: I'll send the report tomorrow.\n" + PADDING
    run(tmp_path, transcript, task)
    (tmp_path / "answers/3.json").write_text((tmp_path / "answers/1.json").read_text())
    args = [sys.executable, CHECK, tmp_path / "answers", tmp_path / "claims.json"]
    assert subprocess.run(args, capture_output=True).returncode == 0


def test_half_an_emoji_and_a_narrow_console_do_not_crash(tmp_path):
    transcript = "\u0141ukasz: I'll send the report tomorrow \ud83d.\n" + PADDING
    run(tmp_path, transcript, {"quote": "I'll send the report tomorrow", "owner": "\u0141ukasz"})
    args = [sys.executable, CHECK, tmp_path / "answers", tmp_path / "claims.json"]
    done = subprocess.run(args, capture_output=True, env={**os.environ, "PYTHONIOENCODING": "cp1252"})
    assert done.returncode in (0, 1) and b"Traceback" not in done.stderr
    assert (tmp_path / "out/tasks.csv").stat().st_size > 100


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


def test_curly_quotes_case_and_split_accents_do_not_matter(tmp_path):
    line = "Dana: I\u2019LL send the   re\u0301port, tomorrow."
    assert verdict(tmp_path, line, "i'll send the r\u00e9port tomorrow", None) == ("said", 0)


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
    again = [sys.executable, CHECK, tmp_path / "answers", tmp_path / "claims.json", "--out-dir", out]
    done = subprocess.run(again, capture_output=True, text=True)
    assert done.returncode == 2 and "already exists" in done.stderr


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
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert {stat.S_IMODE(p.stat().st_mode) for p in (path.parent, path.parent.parent)} == {0o700}


def test_a_very_long_answer_is_read_from_this_session_only(tmp_path):
    for owner, expected in (("s", "Dana: the long transcript"), ("other", None)):
        saved_to = tmp_path / owner / "tool-results/mcp-twinmind-fetch-x.txt"
        saved_to.parent.mkdir(parents=True)
        saved_to.write_text("Dana: the long transcript")
        error = f"Error: result (310,964 characters) exceeds maximum allowed tokens. Output has been saved to {saved_to}.\nFormat"
        event = {"session_id": owner, "tool_name": "mcp__twinmind__fetch", "tool_response": error}
        done = hook(tmp_path, json.dumps({**event, "transcript_path": str(tmp_path / "s.jsonl")}))
        path = Path(json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"].split(": ", 1)[1])
        assert json.loads(path.read_text())["answer"] == (expected or error)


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
