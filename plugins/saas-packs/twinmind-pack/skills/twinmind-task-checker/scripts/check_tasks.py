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
import io
import re
import sys
from pathlib import Path
from typing import Any

from transcript import Sentence, clean, decode, name_parts, plain, same_person, sentences, strings, transcript_of

MIN_QUOTE_WORDS = 4
THIN_WORDS = 50
LONG_SENTENCE = 40
DONE = (
    "sent|done|did|finished|completed|shared|booked|ordered|wrote|made|fixed|updated|posted|signed|paid|called|"
    "emailed|submitted|created|uploaded"
)
IDIOMS = re.compile(r"\b(?:don't worry|not a problem|no problem|why not|can't wait|not only)\b")
NEGATIVE = re.compile(r"\b(?:not|never|no longer|cannot|unable|nobody|[a-z]+n't)\b")
FIRM = re.compile(
    r"\b(?:i'll|we'll|he'll|she'll|they'll|will|i can|we can|let me|going to|gonna|i need to|we need to|must|please|"
    rf"happy to|(?:i|we)(?:'ve| have)? (?:already |just )?(?:{DONE})|(?:is|are|been) (?:{DONE}))\b"
)
SOFT = re.compile(
    r"\b(?:maybe|might|could|should|perhaps|consider|think about|look into|someday|at some point|"
    r"if we have time|would be (?:nice|good|great)|what if)\b"
)
FIRST_PERSON = re.compile(
    r"\b(?:i'll|i will|i can|i need to|(?:i'm|i am) (?:going to|gonna|happy to|sending)|let me|"
    rf"i(?:'ve| have)? (?:already |just )?(?:{DONE}))\b"
)
NO_PERSON = {"", "me", "you", "i", "us", "we", "team", "everyone", "all", "unassigned", "none", "unknown", "nobody"}
FILLER = set(
    "the a an and or to of for in on at by with from is are be it this that we i you they he she our your my "
    "will send get do make up out about before after new next then so as".split()
)
ACTIONS = {
    "said": "keep",
    "maybe": "confirm",
    "owner-unclear": "confirm",
    "owner-differs": "confirm",
    "source-unclear": "confirm",
    "not-found": "confirm",
    "thin-transcript": "confirm",
    "not-checked": "check the meeting",
    "missing": "add",
}
ORDER = list(ACTIONS)
COLUMNS = ["action", "state", "overdue", "task", "owner", "due", "done", "quote", "said_by", "closest_words"]
COLUMNS += ["meeting", "reason"]


class Refused(Exception):
    pass


def longest_list(value: Any) -> list:
    """The longest list of records, which is where a task list keeps its tasks."""
    if isinstance(value, dict):
        return max((longest_list(v) for v in value.values()), key=len, default=[])
    if isinstance(value, list):
        own = value if all(isinstance(v, dict) and "type" not in v for v in value) else []
        return max([own, *(longest_list(v) for v in value)], key=len)
    return []


class Answer:
    def __init__(self, path: Path):
        raw = path.read_bytes()
        try:
            data = json.loads(raw)
            self.tool, answer = str(data["tool"]), clean(decode(data["answer"]))
        except (ValueError, KeyError, TypeError, RecursionError):
            raise Refused(f"{path.name} is not a saved answer") from None
        self.name = path.name
        self.sha = hashlib.sha256(raw).hexdigest()
        self.by_hook = data.get("saved_by") == "hook"
        self.saved_at = str(data.get("saved_at") or "unknown")
        self.texts = strings(answer)
        self.all = plain("\n".join(self.texts))
        self.items = longest_list(answer)
        self.parts = transcript_of(answer) if self.tool == "fetch" else None
        self.said: list[Sentence] = []
        self.words = ""

    def read(self, people: list[str]) -> None:
        self.said = sentences(self.parts or [], people)
        self.words = " ".join(w for s in self.said for w in s.words)


def load_answers(folder: Path) -> dict[str, Answer]:
    answers = {p.name: Answer(p) for p in sorted(folder.glob("*.json"))}
    if not any(a.tool == "todo_search" for a in answers.values()):
        raise Refused("no saved todo_search answer in that folder")
    return answers


def has(words: str, text: str) -> bool:
    return bool(words) and f" {words} " in f" {text} "


def places(quote: str, said: list[Sentence]) -> list[list[Sentence]]:
    """For each place the quote occurs, the sentences it touches, whole."""
    want = quote.split()
    flat = [(word, i) for i, s in enumerate(said) for word in s.words]
    found = []
    for at in range(len(flat) - len(want) + 1):
        if [w for w, _ in flat[at : at + len(want)]] == want:
            touched = [said[i] for i in range(flat[at][1], flat[at + len(want) - 1][1] + 1)]
            if len(touched) == 1 and len(touched[0].words) > LONG_SENTENCE:
                near = " ".join(w for w, _ in flat[max(0, at - 12) : at + len(want) + 12])
                touched = [Sentence(touched[0].speaker, near, near.split())]
            found.append(touched)
    return found


def weak_wording(touched: list[Sentence]) -> str:
    """Why these sentences are not a promise, or an empty string when one of them is."""
    firm = question = soft = False
    for sentence in touched:
        words = IDIOMS.sub(" ", " ".join(sentence.words))
        if NEGATIVE.search(words):
            return "The sentence says that something is not done or will not be done"
        promise, idea = FIRM.search(words), SOFT.search(words)
        asked = sentence.text.rstrip("\"')").endswith("?")
        firm |= bool(promise) and not asked and not (idea and idea.start() < promise.start())
        question |= asked
        soft |= bool(idea)
    if firm:
        return ""
    if question:
        return "This is a question, and no answer is quoted"
    return "The words suggest an idea, not a promise" if soft else "No words here promise it"


def check_owner(owner: str, touched: list[Sentence], answer: Answer, people: list[str]) -> tuple[str, str, bool]:
    """State, reason, and whether the owner was really confirmed."""
    speakers = {s.speaker for s in touched if s.speaker}
    speaker = speakers.pop() if len(speakers) == 1 else ""
    context = " ".join(w for s in touched for w in s.words)
    parts = name_parts(owner)
    named_here = any(has(p, context) for p in parts)
    promise = FIRST_PERSON.search(context)
    if plain(owner) in NO_PERSON:
        return "said", "The quoted words are in the transcript, but the task has no named owner", False
    if promise and "from you" in context:
        return "owner-unclear", "The speaker may be asking somebody else for this", False
    if promise and speaker:
        match = same_person(owner, speaker)
        if match == "yes":
            return "said", f"{speaker} says this about themselves", True
        if match == "maybe":
            return "owner-unclear", f"{speaker} says this and may be {owner}", False
        if any(has(p, context[promise.end() :]) for p in parts):
            return "owner-unclear", f"{speaker} says this and names {owner} in the same sentence", False
        return "owner-differs", f"{speaker} says this about themselves, not {owner}", False
    everyone = [s.speaker for s in answer.said if s.speaker]
    if not any(has(p, answer.words) for p in parts) and not any(same_person(owner, s) == "yes" for s in everyone):
        return "owner-unclear", f"Nobody in the transcript is called {owner}", False
    if not promise and named_here:
        return "said", f"The quoted words are in the transcript and name {owner}", True
    others = {p for p in [*people, *everyone] if same_person(owner, p) == "no"}
    other = next((p for p in sorted(others) if any(has(x, context) for x in name_parts(p))), "")
    if not promise and other:
        return "owner-unclear", f"The sentence names {other}, not {owner}", False
    return "said", "The quoted words are in the transcript, but it does not show who takes the task", False


def closest(task: str, answer: Answer) -> str:
    """The transcript sentence that shares most content words with the task, so a miss can be judged."""
    want = set(plain(task).split()) - FILLER
    best = max(answer.said, key=lambda s: len(want & set(s.words)), default=None)
    return best.text[:240] if best and want & set(best.words) else ""


def date_of(value: Any, label: str, problems: list[str]) -> dt.date | None:
    if value in (None, ""):
        return None
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except ValueError:
        problems.append(f"{label}: due must be YYYY-MM-DD or null")
        return None


def judge_quote(quote: str, owner: str, answer: Answer, people: list[str]) -> tuple[str, str, bool, str]:
    """The most cautious result over every place the quote occurs, with the speaker."""
    results = []
    for touched in places(plain(quote), answer.said):
        who = ", ".join(dict.fromkeys(s.speaker for s in touched if s.speaker))
        weak = weak_wording(touched)
        result = ("maybe", weak, False) if weak else check_owner(owner, touched, answer, people)
        results.append((*result, who))
    return max(results, key=lambda r: (ORDER.index(r[0]), not r[2]))


def judge(row: dict, answers: dict[str, Answer], listed: bool, label: str, people: list[str], problems: list) -> dict:
    task, quote, owner = (str(row.get(k) or "").strip() for k in ("task", "quote", "owner"))
    meeting, done = row.get("meeting"), row.get("done", False)
    lists = [a for a in answers.values() if a.tool == "todo_search"]
    entries = [plain(" ".join(strings(i))) for a in lists for i in a.items if plain(task) in map(plain, strings(i))]
    answer = answers.get(str(meeting)) if meeting else None
    if meeting and (answer is None or answer.tool != "fetch"):
        problems.append(f"{label}: {meeting} is not a saved fetch answer")
        answer = None
    if not task:
        problems.append(f"{label}: task is empty")
    elif listed and not any(has(plain(task), a.all) for a in lists):
        problems.append(f"{label}: the task text is not in the saved task list; copy it exactly")
    elif listed and owner and not any(has(plain(owner), t) for t in entries or [a.all for a in lists]):
        problems.append(f"{label}: TwinMind does not give this task to {owner}; copy the owner, or use null")
    elif not listed and entries:
        problems.append(f"{label}: this is in the task list, so it is not missing")
    if not isinstance(done, bool):
        problems.append(f"{label}: done must be true or false")
    state, reason, sure, who = "not-checked", "The meeting was not opened", True, ""
    if quote and len(plain(quote).split()) < MIN_QUOTE_WORDS:
        problems.append(f"{label}: quote at least {MIN_QUOTE_WORDS} words")
    elif quote and answer is None:
        problems.append(f"{label}: a quote needs the saved meeting it comes from")
    elif quote and has(plain(quote), answer.words):
        state, reason, sure, who = judge_quote(quote, owner, answer, people)
    elif quote and not has(plain(quote), answer.all):
        problems.append(f"{label}: the quoted words are not in {answer.name}")
    elif quote and answer.parts is not None:
        problems.append(f"{label}: the quote is from TwinMind's own summary, not the transcript")
    elif not listed and not quote:
        problems.append(f"{label}: a missing commitment needs a quote")
    elif answer is not None and answer.parts is None:
        state, reason = "source-unclear", "TwinMind's answer does not show which part is the transcript"
    elif answer is not None and len(answer.words.split()) < THIN_WORDS:
        state = "thin-transcript"
        reason = f"The transcript has under {THIN_WORDS} words, so the recording may have failed"
    elif answer is not None:
        state, reason = "not-found", "No supporting words were found in the transcript"
    if not listed and state == "owner-differs":
        problems.append(f"{label}: {reason}; correct the owner")
    if not listed and state == "said":
        state, reason = "missing", "Promised in the meeting, but not in the task list"
    return {
        "task": task,
        "owner": owner,
        "due": date_of(row.get("due"), label, problems),
        "done": done,
        "quote": quote,
        "said_by": who,
        "closest_words": closest(task, answer) if state == "not-found" and answer else "",
        "meeting": str(meeting or ""),
        "state": state,
        "reason": reason,
        "unsure": bool(owner) and state in ("said", "missing") and not sure,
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
        "| Action | State | Task | Owner | Due | Why | Words in the meeting |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        words = (
            f"\u201c{md(r['quote'])}\u201d"
            if r["quote"]
            else (f"closest: {md(r['closest_words'])}" if r["closest_words"] else "")
        )
        due = f"{r['due'] or ''}{' (overdue)' if r['overdue'] == 'yes' else ''}"
        lines.append(
            f"| {r['action']} | {r['state']} | {md(r['task'])} | {md(r['owner'])} | {due} | {md(r['reason'])} | {words} |"
        )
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
        claims = clean(json.loads(args.claims.read_text(encoding="utf-8")))
        tasks, missing = claims["tasks"], claims.get("missing", [])
        if not all(isinstance(r, dict) for r in [*tasks, *missing]):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        raise Refused("the claims file needs a tasks list and an optional missing list") from None
    people = sorted({str(r.get("owner")).strip() for r in [*tasks, *missing] if r.get("owner")})
    for answer in answers.values():
        answer.read(people)
    problems: list[str] = []
    rows = [judge(r, answers, True, f"task {i}", people, problems) for i, r in enumerate(tasks, 1)]
    rows += [judge(r, answers, False, f"missing {i}", people, problems) for i, r in enumerate(missing, 1)]
    if problems:
        raise Refused("\n  ".join(["the claims do not match the saved answers", *problems]))
    if not rows:
        raise Refused("nothing to check: both lists are empty")
    for r in rows:
        r["action"] = ACTIONS[r["state"]]
        r["overdue"] = "yes" if r["due"] and r["due"] < args.as_of and not r["done"] else "no"
    rows.sort(key=lambda r: (-ORDER.index(r["state"]), r["overdue"] == "no", str(r["due"] or "9999")))
    notes = []
    listed = len({json.dumps(i, sort_keys=True) for a in answers.values() if a.tool == "todo_search" for i in a.items})
    unsure = sum(r["unsure"] for r in rows)
    if unsure:
        notes.append(f"{unsure} owners were not confirmed: the transcript does not show who takes the task.")
    if listed > len(tasks):
        notes.append(f"The task list has {listed} entries and {len(tasks)} were checked.")
    elif not listed:
        notes.append("The number of tasks in TwinMind's answer could not be counted, so some may be left out.")
    if any(not a.by_hook for a in answers.values()):
        notes.append("Some answers were copied by the assistant, so a quote proves less for those.")
    if any(a.tool == "fetch" and a.parts is None for a in answers.values()):
        notes.append("At least one meeting answer has no part marked as the transcript.")
    text = report(rows, answers, args.as_of, notes)
    if args.out_dir:
        try:
            args.out_dir.mkdir(mode=0o700, parents=True)
        except FileExistsError:
            raise Refused(f"{args.out_dir} already exists; choose a new folder") from None
        buffer = io.StringIO()
        table = csv.DictWriter(buffer, COLUMNS, extrasaction="ignore")
        table.writeheader()
        table.writerows({k: cell(r[k]) for k in COLUMNS} for r in rows)
        write_private(args.out_dir / "tasks.csv", buffer.getvalue())
        write_private(args.out_dir / "report.md", text)
    print(text)
    return 0 if all(r["action"] == "keep" for r in rows) and not notes else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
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
