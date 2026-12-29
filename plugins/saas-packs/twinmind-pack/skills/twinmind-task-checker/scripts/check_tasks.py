#!/usr/bin/env python3
"""Check a TwinMind task list against what was said, using saved answers. Standard library only.

The assistant proposes, for each task, the words in the meeting that support it. This script accepts
a quote only when those words are in the saved transcript, and then decides the state itself.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

MIN_QUOTE_WORDS = 4
THIN_WORDS = 50
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
HEADING = re.compile(r"(?im)^[#*\s]*(?:full |complete )?transcript(?:ion)?\b[*:\s]*$")
FIRM = re.compile(
    r"\b(?:i'll|we'll|he'll|she'll|they'll|will|i can|we can|let me|going to|gonna|i need to|we need to|must|"
    r"please|can you|could you|by (?:mon|tues|wednes|thurs|fri|satur|sun)day)\b"
)
SOFT = re.compile(
    r"\b(?:maybe|might|could|should|perhaps|consider|think about|look into|someday|at some point|"
    r"if we have time|would be (?:nice|good|great)|what if)\b"
)
FIRST_PERSON = re.compile(r"\bi(?:'ll| will| can| need to|'m going to| am going to)\b|\blet me\b")
LABEL = re.compile(r"^\s*(?:\[?\d{1,2}(?::\d{2}){1,2}\]?\s*[-|]?\s*)?([^\W\d_][\w .'-]{0,40}?)\s*(?:\(\d[\d:]*\))?:\s")
FILLER = set(
    "the a an and or to of for in on at by with from is are be it this that we i you they he she our your my "
    "will send get do make up out about before after new next then so as".split()
)
ACTIONS = {
    "said": "keep",
    "maybe": "confirm",
    "owner-not-named": "confirm",
    "owner-differs": "confirm",
    "source-unclear": "confirm",
    "not-found": "confirm",
    "thin-transcript": "confirm",
    "not-checked": "check the meeting",
    "missing": "add",
}
ORDER = list(ACTIONS)
COLUMNS = ["action", "state", "overdue", "task", "owner", "due", "done", "quote", "closest_words", "meeting", "reason"]


class Refused(Exception):
    pass


def plain(text: str) -> str:
    text = text.replace("\u2019", "'").replace("\u2018", "'").casefold()
    return " ".join(WORD.findall(text))


def decode(value: Any) -> Any:
    """MCP servers often return JSON inside a text block."""
    if isinstance(value, str) and value.lstrip()[:1] in "[{":
        try:
            return decode(json.loads(value))
        except ValueError:
            return value
    if isinstance(value, list):
        return [decode(v) for v in value]
    if isinstance(value, dict):
        return {k: decode(v) for k, v in value.items()}
    return value


def spoken(value: Any) -> list[str]:
    """Transcript text, one entry a line, keeping a speaker that sits in its own field."""
    if isinstance(value, dict):
        text = next((value[k] for k in ("text", "content", "transcript") if isinstance(value.get(k), str)), None)
        who = next((value[k] for k in ("speaker", "speaker_name", "name") if isinstance(value.get(k), str)), None)
        if text is not None:
            return [f"{who}: {text}" if who else text]
        return [s for v in value.values() for s in spoken(v)]
    if isinstance(value, list):
        return [s for v in value for s in spoken(v)]
    return [value] if isinstance(value, str) else []


def speaker_of(quote: str, transcript: str) -> str:
    """The label on the line that holds the quote, when the transcript has one and only one such line."""
    words, found = plain(quote), set()
    for line in transcript.splitlines():
        if has(words, plain(line)):
            label = LABEL.match(line)
            found.add(label.group(1).strip() if label else "")
    return found.pop() if len(found) == 1 else ""


def strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    if isinstance(value, dict):
        return [s for v in value.values() for s in strings(v)]
    return []


def transcript_of(value: Any) -> str | None:
    """Text under a key that says transcript, or after a Transcript heading. None when neither exists."""
    found: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            for key, child in node.items():
                if "transcript" in key.casefold() and spoken(child):
                    found.extend(spoken(child))
                else:
                    walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(value)
    if not found:
        for text in strings(value):
            parts = HEADING.split(text)
            if len(parts) > 1:
                found.append(parts[-1])
    return "\n".join(found) if found else None


def longest_list(value: Any) -> int:
    if isinstance(value, dict):
        return max((longest_list(v) for v in value.values()), default=0)
    if isinstance(value, list):
        own = len(value) if value and all(isinstance(v, dict) and "type" not in v for v in value) else 0
        return max([own, *(longest_list(v) for v in value)])
    return 0


class Answer:
    def __init__(self, path: Path):
        raw = path.read_bytes()
        try:
            data = json.loads(raw)
            self.tool, answer = data["tool"], decode(data["answer"])
        except (ValueError, KeyError, TypeError):
            raise Refused(f"{path.name} is not a saved answer") from None
        self.name = path.name
        self.sha = hashlib.sha256(raw).hexdigest()
        self.by_hook = data.get("saved_by") == "hook"
        self.saved_at = str(data.get("saved_at") or "unknown")
        self.all = plain("\n".join(strings(answer)))
        self.raw_transcript = transcript_of(answer) if self.tool == "fetch" else None
        self.transcript = plain(self.raw_transcript or "")
        self.items = longest_list(answer)


def load_answers(folder: Path) -> dict[str, Answer]:
    answers = {p.name: Answer(p) for p in sorted(folder.glob("*.json"))}
    if not any(a.tool == "todo_search" for a in answers.values()):
        raise Refused("no saved todo_search answer in that folder")
    return answers


def has(words: str, text: str) -> bool:
    return bool(words) and f" {words} " in f" {text} "


def closest(task: str, answer: Answer | None) -> str:
    """The transcript sentence that shares most content words with the task, so a miss can be judged."""
    if answer is None or not answer.raw_transcript:
        return ""
    want = set(plain(task).split()) - FILLER
    best, score = "", 0
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer.raw_transcript):
        got = len(want & set(plain(sentence).split()))
        if got > score:
            best, score = sentence.strip(), got
    return best[:240]


def date_of(value: Any, label: str) -> dt.date | None:
    if value in (None, ""):
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        raise Refused(f"{label}: due must be YYYY-MM-DD or null") from None


def judge(row: dict, answers: dict[str, Answer], listed: bool, label: str, problems: list[str]) -> dict:
    task = str(row.get("task") or "").strip()
    quote = str(row.get("quote") or "").strip()
    owner = str(row.get("owner") or "").strip()
    meeting = row.get("meeting")
    answer = None
    if not task:
        problems.append(f"{label}: task is empty")
    if meeting:
        answer = answers.get(str(meeting))
        if answer is None or answer.tool != "fetch":
            problems.append(f"{label}: {meeting} is not a saved fetch answer")
            answer = None
    lists = " ".join(a.all for a in answers.values() if a.tool == "todo_search")
    in_list = has(plain(task), lists)
    if listed and task and not in_list:
        problems.append(f"{label}: the task text is not in the saved task list; copy it exactly")
    if not listed and in_list:
        problems.append(f"{label}: this is in the task list, so it is not missing")
    state, reason = "said", "The quoted words are in the transcript"
    if quote:
        words = plain(quote)
        if len(words.split()) < MIN_QUOTE_WORDS:
            problems.append(f"{label}: quote at least {MIN_QUOTE_WORDS} words")
        if answer is None:
            problems.append(f"{label}: a quote needs the saved meeting it comes from")
        elif has(words, answer.transcript):
            low = quote.replace("\u2019", "'").casefold()
            first = plain(owner).split()[:1]
            speaker = speaker_of(quote, answer.raw_transcript or "")
            generic = re.match(r"(?i)(speaker|person|unknown|guest)\b", speaker)
            if SOFT.search(low) and not FIRM.search(low):
                state, reason = "maybe", "The words suggest an idea, not a promise"
            elif first and not has(first[0], answer.transcript):
                state, reason = "owner-not-named", "The task was said, but this name is nowhere in the transcript"
            elif (
                first
                and speaker
                and not generic
                and FIRST_PERSON.search(low)
                and first[0] not in plain(speaker).split()
            ):
                state, reason = "owner-differs", f"{speaker} says this about themselves, not {owner}"
        elif answer.raw_transcript is None and has(words, answer.all):
            state = "source-unclear"
            reason = "The words are in the answer, but it does not show which part is the transcript"
        elif has(words, answer.all):
            problems.append(f"{label}: the quote is from TwinMind's own summary, not the transcript")
        else:
            problems.append(f"{label}: the quoted words are not in {answer.name}")
    elif not listed:
        problems.append(f"{label}: a missing commitment needs a quote")
    elif answer is None:
        state, reason = "not-checked", "The meeting was not opened"
    elif len((answer.transcript or answer.all).split()) < THIN_WORDS:
        state, reason = (
            "thin-transcript",
            f"The transcript has under {THIN_WORDS} words, so the recording may have failed",
        )
    else:
        state, reason = "not-found", "No supporting words were found in the transcript"
    if not listed and state == "said":
        state, reason = "missing", "Promised in the meeting, but not in the task list"
    return {
        "task": task,
        "owner": owner,
        "due": date_of(row.get("due"), label),
        "done": bool(row.get("done")),
        "quote": quote,
        "closest_words": closest(task, answer) if state == "not-found" else "",
        "meeting": str(meeting or ""),
        "state": state,
        "reason": reason,
    }


def cell(value: Any) -> str:
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def write_private(path: Path, text: str) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", newline="") as f:
        f.write(text)


def report(rows: list[dict], answers: dict[str, Answer], as_of: dt.date, notes: list[str]) -> str:
    count = {s: sum(r["state"] == s for r in rows) for s in ORDER}
    lines = ["# TwinMind task check", "", f"As of {as_of}. {len(rows)} rows.", ""]
    lines += [f"- **{ACTIONS[s]}**: {n} `{s}`" for s, n in count.items() if n]
    late = sum(r["overdue"] == "yes" for r in rows)
    lines += [f"- Overdue and not done: {late}", ""]
    if notes:
        lines += ["## Read this first", "", *(f"- {n}" for n in notes), ""]

    def md(text: str) -> str:
        return " ".join(text.split()).replace("|", "\\|").replace("<", "&lt;")

    lines += [
        "## Rows",
        "",
        "| Action | State | Task | Owner | Due | Words in the meeting |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        words = (
            f"\u201c{md(r['quote'])}\u201d"
            if r["quote"]
            else (f"closest: {md(r['closest_words'])}" if r["closest_words"] else "")
        )
        due = f"{r['due'] or ''}{' (overdue)' if r['overdue'] == 'yes' else ''}"
        lines.append(f"| {r['action']} | {r['state']} | {md(r['task'])} | {md(r['owner'])} | {due} | {words} |")
    lines += [
        "",
        "## What was checked",
        "",
        "| Saved answer | Saved at | Saved by | SHA-256 |",
        "| --- | --- | --- | --- |",
    ]
    lines += [
        f"| {a.name} | {md(a.saved_at)} | {'the hook, unchanged' if a.by_hook else 'the assistant, copied'} | `{a.sha[:16]}` |"
        for a in answers.values()
    ]
    lines += [
        "",
        "The transcript itself can contain recognition errors. This report compares words; it does not hear the recording.",
        "",
    ]
    return "\n".join(lines)


def run(args: argparse.Namespace) -> int:
    answers = load_answers(args.answers)
    try:
        claims = json.loads(args.claims.read_text(encoding="utf-8"))
        tasks, missing = claims["tasks"], claims.get("missing", [])
        if not all(isinstance(r, dict) for r in [*tasks, *missing]):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        raise Refused("the claims file needs a tasks list and an optional missing list") from None
    problems: list[str] = []
    rows = [judge(r, answers, True, f"task {i}", problems) for i, r in enumerate(tasks, 1)]
    rows += [judge(r, answers, False, f"missing {i}", problems) for i, r in enumerate(missing, 1)]
    if problems:
        raise Refused("\n  ".join(["the claims do not match the saved answers", *problems]))
    if not rows:
        raise Refused("nothing to check: both lists are empty")
    for r in rows:
        r["action"] = ACTIONS[r["state"]]
        r["overdue"] = "yes" if r["due"] and r["due"] < args.as_of and not r["done"] else "no"
    rows.sort(key=lambda r: (-ORDER.index(r["state"]), r["overdue"] == "no", str(r["due"] or "9999")))
    notes = []
    listed = sum(a.items for a in answers.values() if a.tool == "todo_search")
    if listed > len(tasks):
        notes.append(f"The task list has {listed} entries and {len(tasks)} were checked.")
    elif not listed:
        notes.append("The number of tasks in TwinMind's answer could not be counted, so some may be left out.")
    if any(not a.by_hook for a in answers.values()):
        notes.append("Some answers were copied by the assistant, so a quote proves less for those.")
    if any(a.tool == "fetch" and a.raw_transcript is None for a in answers.values()):
        notes.append("At least one meeting answer has no part marked as the transcript.")
    text = report(rows, answers, args.as_of, notes)
    if args.out_dir:
        try:
            args.out_dir.mkdir(mode=0o700, parents=True)
        except FileExistsError:
            raise Refused(f"{args.out_dir} already exists; choose a new folder") from None
        import io

        buffer = io.StringIO()
        table = csv.DictWriter(buffer, COLUMNS, extrasaction="ignore")
        table.writeheader()
        table.writerows({k: cell(r[k]) for k in COLUMNS} for r in rows)
        write_private(args.out_dir / "tasks.csv", buffer.getvalue())
        write_private(args.out_dir / "report.md", text)
    print(text)
    return 0 if all(r["action"] == "keep" for r in rows) and not notes else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path, help="folder of saved answers")
    parser.add_argument("claims", type=Path, help="JSON file with tasks and missing")
    parser.add_argument("--as-of", type=dt.date.fromisoformat, default=dt.date.today(), help="YYYY-MM-DD")
    parser.add_argument("--out-dir", type=Path, help="new private folder for tasks.csv and report.md")
    try:
        return run(parser.parse_args(argv))
    except (Refused, OSError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
