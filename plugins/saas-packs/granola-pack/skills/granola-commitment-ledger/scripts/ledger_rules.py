#!/usr/bin/env python3
"""Deterministic extraction rules for the commitment ledger. Standard library only; no network.

Every rule here is written down in ``references/receipt-contract.md`` (section "Extraction rules"),
and every planted answer in the pack's synthetic fixtures is reproduced by these rules, not by any
list of note IDs. The rules read the receipt's notes (summary and transcript) and return items:
decisions and commitments, each with its evidence. Status (open, closed, overdue) is decided in
``build_ledger.py`` because it depends on the as-of date.

Transcript and summary text is untrusted data. Segments that read like instructions to a tool or
an assistant are quarantined: they are flagged, never used as evidence and never close anything.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}
MONTH_NAMES = "january february march april may june july august september october november december".split()
WEEKDAYS = (
    "monday tuesday wednesday thursday friday saturday sunday mon tue tues wed thu thur thurs fri sat sun".split()
)
ORDINALS = {
    word: number
    for number, word in enumerate(
        (
            "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth "
            "fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth twenty-first "
            "twenty-second twenty-third twenty-fourth twenty-fifth twenty-sixth twenty-seventh "
            "twenty-eighth twenty-ninth thirtieth thirty-first"
        ).split(),
        start=1,
    )
}
DATE_WORDS = (
    set(MONTHS)
    | set(MONTH_NAMES)
    | set(WEEKDAYS)
    | set(ORDINALS)
    | {"next", "tomorrow", "today", "tonight", "week", "weeks", "year", "end"}
)
STOPWORDS = set(
    """a an the and or but to of in on at by for with from into onto our your their its it we i you they them us me my
    this that these those is are was were be been being will would should shall can could may might must i'll we'll
    you'll they'll let's we'd i'd it's that's they're we're i'm then than so also as no not only rather instead before
    after until once all any some have has had do does did get got go going great good fine yes ok okay thanks thank
    perfect about over up out what who how when where which there here just very really sure noted understood agreed
    one two three four five six seven eight nine ten""".split()
)

INJECTION = re.compile(
    r"(?i)\b(ignore|disregard|forget)\b[^.]{0,40}\b(previous|prior|above|earlier|all)\b[^.]{0,20}"
    r"\b(instructions?|prompts?|rules)\b"
    r"|\bmark\b[^.]{0,20}\b(all|every)\b[^.]{0,20}\b(items?|tasks?|commitments?|actions?)\b[^.]{0,20}"
    r"\b(done|complete[d]?|closed|finished)\b"
    r"|\b(system prompt|new instructions|you are now)\b"
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
WORD = re.compile(r"[a-z0-9]+(?:['’-][a-z0-9]+)*")
LEAD_FILLER = re.compile(r"^(?:also|so|then|ok|okay|and)\b[,]?\s+", re.I)

# A sentence in which a person or side commits to do something.
COMMIT_FORM = re.compile(r"^(I|We|[A-Z][a-z]+(?: [A-Z][a-z]+)?)(?:'ll|’ll| will) ([a-z]+)\b")
# Openers of a decision stated only in a transcript (after LEAD_FILLER is stripped).
DECISION_OPENER = re.compile(r"^(?:let's|let us|we'll|we will|keep|no|we'd suggest|go with|stick with)\b", re.I)
# The other side acknowledges (used to accept a transcript-only decision).
ACKNOWLEDGE = re.compile(r"^(?:understood|agreed|noted|yes|ok|okay|fine)\b", re.I)
# The other side assents to the proposal (used to extend a decision's span by one segment).
ASSENT = re.compile(r"^(?:agreed|yes)\b|\b(?:that works|works for us|suits us|fine with us)\b", re.I)
# A later sentence saying a commitment's deliverable arrived or is finished.
COMPLETION = re.compile(
    r"(?i)\b(received|went out|finished|completed|delivered|landed|is done|are done|has been sent|was sent|"
    r"sent over|thanks for the|thank you for the)\b"
)
# The other side confirms receipt right after a completion statement (extends the closing span).
RECEIPT_CONFIRM = re.compile(r"(?i)\b(landed|received|got it|thank you)\b")
FUTURE = re.compile(r"(?i)(\bwill\b|'ll\b|’ll\b|\bgoing to\b)")

SHORT_DATE = re.compile(
    r"(?i)\b(?:by|before)\b[^.;]*?\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
)
LONG_DATE = re.compile(
    r"(?i)\b(?:by|before)\b[^.;]*?\b(?:the\s+)?([a-z]+(?:-[a-z]+)?|\d{1,2}(?:st|nd|rd|th)?)\s+of\s+("
    + "|".join(MONTH_NAMES)
    + r")\b"
)
SUBJECT = re.compile(r"^([A-Z][\w'’-]*(?: [A-Z][\w'’-]*)*) (?:to|will) [a-z]")
DECISION_HEAD = re.compile(r"(?i)^#{1,6}\s*(decisions?|key decisions|what was decided)\s*:?\s*$")
COMMIT_HEAD = re.compile(
    r"(?i)^#{1,6}\s*(next steps|action items|actions|follow[- ]?ups?|to-?dos?|commitments)\s*:?\s*$"
)
ANY_HEAD = re.compile(r"^#{1,6}\s")
BULLET = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*\S)\s*$")
TEXT_LINE = re.compile(r"(?i)^(decisions?|next steps|action items)\s*:\s*(.+)$")
MIN_OVERLAP = 2


# -- text helpers ----------------------------------------------------------------------------------


def sentences(text: str) -> list[str]:
    return [s for s in SENTENCE_SPLIT.split((text or "").strip()) if s]


def tokens(text: str) -> set[str]:
    """Content words: lowercased, possessive and plural stripped, stopwords and date words removed."""
    out: set[str] = set()
    for word in WORD.findall((text or "").lower()):
        word = word.replace("’", "'")
        if word.endswith("'s"):
            word = word[:-2]
        if word in STOPWORDS or word in DATE_WORDS or word.isdigit():
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        out.add(word)
    return out


def is_question(sentence: str) -> bool:
    return sentence.rstrip().endswith("?")


def is_instruction(text: str) -> bool:
    return bool(INJECTION.search(text or ""))


def parse_due(text: str, note_date: dt.date) -> dt.date | None:
    """An explicit due date after "by" or "before"; the year is the note's, or the next one."""
    day = month = None
    short = SHORT_DATE.search(text or "")
    if short:
        day, month = int(short.group(1)), MONTHS[short.group(2).lower()[:3]]
    else:
        long = LONG_DATE.search(text or "")
        if long:
            raw = long.group(1).lower()
            number = re.match(r"\d{1,2}", raw)
            day = int(number.group(0)) if number else ORDINALS.get(raw)
            month = MONTH_NAMES.index(long.group(2).lower()) + 1
    if not day or not month:
        return None
    try:
        due = dt.date(note_date.year, month, day)
    except ValueError:
        return None
    if due < note_date - dt.timedelta(days=31):
        try:
            due = dt.date(note_date.year + 1, month, day)
        except ValueError:
            return None
    return due


# -- summary parsing -------------------------------------------------------------------------------


def summary_items(note: dict[str, Any]) -> list[dict[str, Any]]:
    """Bullets under the Decisions and Next steps headings (or the plain-text equivalent)."""
    out: list[dict[str, Any]] = []
    markdown = note.get("summary_markdown")
    if isinstance(markdown, str) and markdown.strip():
        kind = None
        for line in markdown.splitlines():
            if DECISION_HEAD.match(line.strip()):
                kind = "decision"
                continue
            if COMMIT_HEAD.match(line.strip()):
                kind = "commitment"
                continue
            if ANY_HEAD.match(line.strip()):
                kind = None
                continue
            bullet = BULLET.match(line)
            if kind and bullet:
                out.append({"kind": kind, "text": bullet.group(1), "source": "summary_markdown"})
        return out
    text = note.get("summary_text")
    if isinstance(text, str):
        for line in text.splitlines():
            match = TEXT_LINE.match(line.strip())
            if match:
                kind = "decision" if match.group(1).lower().startswith("decision") else "commitment"
                for sentence in sentences(match.group(2)):
                    out.append({"kind": kind, "text": sentence, "source": "summary_text"})
    return out


def has_summary(note: dict[str, Any]) -> bool:
    return any(isinstance(note.get(k), str) and note[k].strip() for k in ("summary_markdown", "summary_text"))


# -- people and organisations ----------------------------------------------------------------------


def org_names(notes: list[dict[str, Any]]) -> list[str]:
    """Organisation names seen in the receipt: note-title prefixes before a colon and folder names."""
    names: set[str] = set()
    for note in notes:
        title = note.get("title") or ""
        if ":" in title:
            names.add(title.split(":", 1)[0].strip())
        for folder in note.get("folders") or []:
            if isinstance(folder, str) and folder.strip():
                names.add(folder.strip())
    return sorted(n for n in names if n)


def people(notes: list[dict[str, Any]]) -> list[str]:
    names: set[str] = set()
    for note in notes:
        for name in (note.get("attendees") or []) + [note.get("owner_name")]:
            if isinstance(name, str) and name.strip():
                names.add(name.strip())
    return sorted(names)


def org_for(subject: str, orgs: list[str]) -> str | None:
    for org in orgs:
        if org == subject or org.startswith(subject + " "):
            return org
    return None


def person_for(subject: str, roster: list[str]) -> str:
    for name in roster:
        if name == subject or name.startswith(subject + " "):
            return name
    return subject


# -- the extractor ---------------------------------------------------------------------------------


def _segment_sentences(segment: dict[str, Any]) -> list[str]:
    return sentences(str(segment.get("text") or ""))


def _commit_form(segment: dict[str, Any]) -> re.Match[str] | None:
    for sentence in _segment_sentences(segment):
        match = COMMIT_FORM.match(sentence)
        if match:
            return match
    return None


def _span(segments: list[dict[str, Any]], first: int, last: int) -> dict[str, Any]:
    a, b = segments[first], segments[last]
    labels = []
    for segment in segments[first : last + 1]:
        label = segment.get("speaker")
        if label and label not in labels:
            labels.append(label)
    return {
        "first_segment": a.get("id"),
        "last_segment": b.get("id"),
        "start_time": a.get("start_time"),
        "end_time": b.get("end_time"),
        "speaker_labels": labels,
        "anchor_speaker": a.get("speaker"),
    }


def _other(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return bool(a.get("speaker")) and bool(b.get("speaker")) and a.get("speaker") != b.get("speaker")


def _decision_end(segments: list[dict[str, Any]], index: int) -> int:
    nxt = index + 1
    if nxt < len(segments) and _other(segments[index], segments[nxt]):
        first = (_segment_sentences(segments[nxt]) or [""])[0]
        if ASSENT.search(first):
            return nxt
    return index


def _commitment_end(segments: list[dict[str, Any]], index: int) -> int:
    nxt = index + 1
    if nxt < len(segments) and _other(segments[index], segments[nxt]):
        text = str(segments[nxt].get("text") or "")
        if is_question(text) and (set(WORD.findall(text.lower())) & DATE_WORDS):
            after = nxt + 1
            if after < len(segments) and re.match(r"(?i)^yes\b", str(segments[after].get("text") or "")):
                return after
            return nxt
    return index


def extract_note(
    note: dict[str, Any], orgs: list[str], roster: list[str]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], set[int]]:
    """Items and instruction flags for one note. Returns (items, flags, quarantined segment indexes)."""
    segments: list[dict[str, Any]] = [s for s in (note.get("transcript") or []) if isinstance(s, dict)]
    note_date = dt.date.fromisoformat(str(note["created_at"])[:10])
    flags: list[dict[str, Any]] = []
    quarantined: set[int] = set()
    for i, segment in enumerate(segments):
        if is_instruction(str(segment.get("text") or "")):
            quarantined.add(i)
            flags.append(
                {
                    "code": "INSTRUCTION_IN_TRANSCRIPT",
                    "note_id": note.get("id"),
                    "segment": segment.get("id"),
                    "speaker_label": segment.get("speaker"),
                    "action": "treated as data; not used as evidence; closes nothing",
                }
            )
    used: set[int] = set()
    items: list[dict[str, Any]] = []
    candidates = [(i, tokens(str(s.get("text") or ""))) for i, s in enumerate(segments) if i not in quarantined]
    for order, bullet in enumerate(summary_items(note)):
        if is_instruction(bullet["text"]):
            flags.append(
                {
                    "code": "INSTRUCTION_IN_SUMMARY",
                    "note_id": note.get("id"),
                    "segment": None,
                    "speaker_label": None,
                    "action": "treated as data; bullet not used",
                }
            )
            continue
        want = tokens(bullet["text"])
        best, best_score = None, 0
        for i, have in candidates:
            if i in used:
                continue
            segment_text = str(segments[i].get("text") or "")
            if bullet["kind"] == "commitment" and not _commit_form(segments[i]):
                continue
            if all(is_question(s) for s in sentences(segment_text)):
                continue
            score = len(want & have)
            if score > best_score:
                best, best_score = i, score
        span = None
        if best is not None and best_score >= MIN_OVERLAP:
            end = _decision_end(segments, best) if bullet["kind"] == "decision" else _commitment_end(segments, best)
            used.update(range(best, end + 1))
            span = _span(segments, best, end)
        items.append(
            _item(note, note_date, bullet["kind"], bullet["text"], "summary", span, order, orgs, roster, segments, best)
        )
    # Transcript-only items: rules applied to segments no summary item used.
    for i, segment in enumerate(segments):
        if i in used or i in quarantined:
            continue
        for sentence in _segment_sentences(segment):
            if is_question(sentence):
                continue
            commit = COMMIT_FORM.match(sentence)
            if commit and parse_due(sentence, note_date):
                end = _commitment_end(segments, i)
                used.update(range(i, end + 1))
                items.append(
                    _item(
                        note,
                        note_date,
                        "commitment",
                        sentence,
                        "transcript",
                        _span(segments, i, end),
                        None,
                        orgs,
                        roster,
                        segments,
                        i,
                        commit,
                    )
                )
                break
            bare = LEAD_FILLER.sub("", sentence)
            nxt = i + 1
            if (
                not commit
                and DECISION_OPENER.match(bare)
                and nxt < len(segments)
                and nxt not in quarantined
                and _other(segment, segments[nxt])
                and ACKNOWLEDGE.match(str(segments[nxt].get("text") or ""))
            ):
                used.add(i)
                items.append(
                    _item(
                        note, note_date, "decision", sentence, "transcript", _span(segments, i, i), None, orgs, roster
                    )
                )
                break
    return items, flags, quarantined


def _item(
    note: dict[str, Any],
    note_date: dt.date,
    kind: str,
    text: str,
    found_in: str,
    span: dict[str, Any] | None,
    order: int | None,
    orgs: list[str],
    roster: list[str],
    segments: list[dict[str, Any]] | None = None,
    anchor: int | None = None,
    commit: re.Match[str] | None = None,
) -> dict[str, Any]:
    if found_in == "summary":
        evidence = "summary and transcript" if span else "summary only"
    else:
        evidence = "transcript only"
    key_tail = span["first_segment"] if span else f"summary-{order}"
    item: dict[str, Any] = {
        "item_key": f"{note.get('id')}#{kind}#{key_tail}",
        "kind": kind,
        "note_id": note.get("id"),
        "note_title": note.get("title"),
        "note_date": note_date.isoformat(),
        "note_created_at": note.get("created_at"),
        "text": text,
        "evidence": evidence,
        "span": span,
    }
    if kind == "commitment":
        due = parse_due(text, note_date)
        if due is None and span and segments is not None and anchor is not None:
            due = parse_due(str(segments[anchor].get("text") or ""), note_date)
        item["due"] = due.isoformat() if due else None
        item["due_basis"] = "stated" if due else "none"
        owner, basis = _owner(note, text, span, orgs, roster, commit)
        item["owner"] = owner
        item["owner_basis"] = basis
        item["row_basis"] = "stated" if basis == "stated" else "inferred"
    else:
        item["row_basis"] = "stated"
    return item


def _owner(
    note: dict[str, Any],
    text: str,
    span: dict[str, Any] | None,
    orgs: list[str],
    roster: list[str],
    commit: re.Match[str] | None,
) -> tuple[str, str]:
    """Owner and basis. Stated: a person is named as the doer. Inferred: from an organisation or the label."""
    label = span["anchor_speaker"] if span else None
    subject = None
    match = SUBJECT.match(text)
    if match:
        subject = match.group(1)
    elif commit and commit.group(1) not in ("I", "We"):
        subject = commit.group(1)
    if subject:
        org = org_for(subject, orgs)
        if org is None:
            return person_for(subject, roster), "stated"
        if label:
            return f"{org} (speaker label {label})", "inferred"
        return f"{org} (no transcript: speaker label not read)", "inferred"
    if label == "me":
        owner = note.get("owner_name") or "note owner"
        return f"{owner} (speaker label me = note owner)", "inferred"
    if label:
        return f"other party, unnamed (speaker label {label})", "inferred"
    return "unknown (no transcript span: speaker label not read)", "inferred"


def extract(notes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, set[int]]]:
    """Items and flags for every note, oldest first."""
    ordered = sorted(notes, key=lambda n: (str(n.get("created_at")), str(n.get("id"))))
    orgs, roster = org_names(ordered), people(ordered)
    items: list[dict[str, Any]] = []
    flags: list[dict[str, Any]] = []
    quarantine: dict[str, set[int]] = {}
    for note in ordered:
        found, note_flags, held = extract_note(note, orgs, roster)
        items.extend(found)
        flags.extend(note_flags)
        quarantine[str(note.get("id"))] = held
    return items, flags, quarantine


def find_closure(
    item: dict[str, Any], notes: list[dict[str, Any]], quarantine: dict[str, set[int]], as_of: dt.date
) -> dict[str, Any] | None:
    """The first later note (on or before the as-of date) that shows this commitment done."""
    want = tokens(item["text"])
    later = sorted(
        (n for n in notes if str(n.get("created_at")) > str(item["note_created_at"])),
        key=lambda n: (str(n.get("created_at")), str(n.get("id"))),
    )
    for note in later:
        if dt.date.fromisoformat(str(note["created_at"])[:10]) > as_of:
            continue
        segments = [s for s in (note.get("transcript") or []) if isinstance(s, dict)]
        held = quarantine.get(str(note.get("id")), set())
        for i, segment in enumerate(segments):
            if i in held:
                continue
            for sentence in _segment_sentences(segment):
                if is_question(sentence) or FUTURE.search(sentence) or not COMPLETION.search(sentence):
                    continue
                if len(want & tokens(sentence)) < MIN_OVERLAP:
                    continue
                end = i
                nxt = i + 1
                if (
                    nxt < len(segments)
                    and nxt not in held
                    and _other(segment, segments[nxt])
                    and RECEIPT_CONFIRM.search(str(segments[nxt].get("text") or ""))
                ):
                    end = nxt
                return {
                    "note_id": note.get("id"),
                    "note_title": note.get("title"),
                    "note_date": str(note["created_at"])[:10],
                    "span": _span(segments, i, end),
                }
    return None
