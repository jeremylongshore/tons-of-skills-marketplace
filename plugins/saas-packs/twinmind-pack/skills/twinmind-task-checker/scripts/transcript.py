"""Find the transcript in a TwinMind answer and work out who said what. Standard library only.

TwinMind does not publish the structure of its answers, so this reads several common layouts. When a
layout does not show the speaker, it says so instead of guessing.
"""

from __future__ import annotations

import json
import re
import unicodedata
from typing import Any, NamedTuple

WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)*")
KEYS = {"transcript", "transcripts", "transcription", "transcripttext", "transcriptsegments", "transcriptlines"}
KEYS |= {"fulltranscript", "rawtranscript"}
TEXT_KEYS = {"text", "content", "utterance", "sentence", "transcript"}
SPEAKER_KEYS = {"speaker", "speakername", "speakerlabel", "speakerid", "participant", "name"}
START = re.compile(r"^[#*\s]*(?:full |complete |meeting )?transcript(?:ion)?[*\s]*(?::[*\s]*(.*))?$", re.I)
END = re.compile(
    r"^[#*\s]*(?:ai |meeting |key |short )?(?:summary|notes|overview|action items?|tasks|to-?dos?|points|takeaways|"
    r"decisions|next steps|highlights|topics)[*\s]*(?::.*)?$",
    re.I,
)
TIME = re.compile(r"[\[(]?\b\d{1,2}(?::\d{2}){1,2}(?:[.,]\d+)?\b[\])]?(?:\s*[ap]m\b)?", re.I)
NAME = r"[^\W\d_][^\W_]*(?:[ .,'_-]{1,2}[^\W_]+){0,3}"
LABEL = re.compile(rf"(?:^|(?<=[.!?] ))({NAME})\s*:(?=\s|$)")
GENERIC = re.compile(r"(?:speaker|participant|person|guest|unknown|user|host|me|you|i|s)[ _-]*\d*", re.I)
NOT_NAMES = set(
    "action agenda answer decision date note notes question summary task time todo topic update yes yeah yep no nope ok "
    "okay thanks right sure hello hi hey great good exactly cool so well next today tomorrow".split()
)
LETTERS = str.maketrans(
    {"ł": "l", "ø": "o", "đ": "d", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i", "\u2019": "'", "\u2018": "'"}
)


class Sentence(NamedTuple):
    speaker: str
    text: str
    words: list[str]


def clean(value: Any) -> Any:
    """Replace half characters, which cannot be written to a file."""
    if isinstance(value, str):
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [clean(v) for v in value]
    return {clean(k): clean(v) for k, v in value.items()} if isinstance(value, dict) else value


def decode(value: Any) -> Any:
    """MCP servers often return JSON inside a text block."""
    if isinstance(value, str) and value.lstrip()[:1] in ("[", "{"):
        try:
            return decode(json.loads(value))
        except ValueError:
            return value
    if isinstance(value, list):
        return [decode(v) for v in value]
    return {k: decode(v) for k, v in value.items()} if isinstance(value, dict) else value


def plain(text: str) -> str:
    """Lower case, no accents, no punctuation, single spaces."""
    text = unicodedata.normalize("NFKD", text.casefold().translate(LETTERS))
    return " ".join(WORD.findall("".join(c for c in text if not unicodedata.combining(c))))


def strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    children = value if isinstance(value, list) else value.values() if isinstance(value, dict) else []
    return [s for child in children for s in strings(child)]


def key_of(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.casefold())


def segments(value: Any) -> list[tuple[str, str]]:
    """(speaker, text) pairs from a transcript field. The speaker is empty when no field gives one."""
    if isinstance(value, str):
        return [("", value)]
    if isinstance(value, list):
        return [s for v in value for s in segments(v)]
    if not isinstance(value, dict):
        return []
    fields = {key_of(k): v for k, v in value.items()}
    text = next((fields[k] for k in TEXT_KEYS if isinstance(fields.get(k), str)), None)
    if text is None:
        return [s for v in value.values() if isinstance(v, (dict, list)) for s in segments(v)]
    who = next((fields[k] for k in ("speakername", *sorted(SPEAKER_KEYS)) if fields.get(k) not in (None, "")), "")
    if isinstance(who, dict):
        who = next((v for k, v in who.items() if "name" in key_of(k) and isinstance(v, str)), "")
    return [(f"Speaker {who}" if isinstance(who, int) else str(who), text)]


def transcript_of(answer: Any) -> list[tuple[str, str]] | None:
    """Segments from a transcript field, or from the part under a Transcript heading. None if neither exists."""
    found: list[tuple[str, str]] = []
    marked = False

    def walk(node: Any) -> None:
        nonlocal marked
        if isinstance(node, dict):
            for key, child in node.items():
                if key_of(key) in KEYS and not isinstance(child, (bool, int, float)):
                    marked = True
                    found.extend((who, cut(text, True)) for who, text in segments(child))
                else:
                    walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(answer)
    if not any(text.strip() for _, text in found):
        parts = [cut(text, False) for text in strings(answer)]
        parts = [p for p in parts if p is not None]
        marked = marked or bool(parts)
        found = [("", p) for p in parts]
    return found if marked else None


def cut(text: str, inside: bool) -> str | None:
    """Only the transcript part of a text that can also hold a summary, notes or tasks."""
    kept: list[str] = []
    seen = inside
    for line in text.splitlines():
        start = START.match(line)
        if start and (not start.group(1) or len(start.group(1).split()) >= MIN_INLINE):
            inside = seen = True
            kept.append(start.group(1) or "")
        elif END.match(line):
            inside = False
        elif inside:
            kept.append(line)
    return "\n".join(kept) if seen else None


MIN_INLINE = 5
TITLES = {"dr", "mr", "mrs", "ms", "prof", "and", "the"}


def name_parts(name: str) -> set[str]:
    return set(plain(name).split()) - TITLES


def same_person(a: str, b: str) -> str:
    """'yes', 'maybe' (Tom and Tomas) or 'no'."""
    small, large = sorted((name_parts(a), name_parts(b)), key=len)
    exact = small & large
    if not small or small == exact:
        return "yes" if small else "no"
    rest = [any(x.startswith(y) or y.startswith(x) for y in large - exact) for x in small - exact]
    if not all(rest):
        return "no"
    return "yes" if exact else "maybe" if all(len(x) >= 3 for x in small) else "no"


def is_name(label: str) -> bool:
    words = WORD.findall(label)
    return bool(words) and all(not w[0].islower() for w in words) and not set(plain(label).split()) & NOT_NAMES


def sentences(parts: list[tuple[str, str]], people: list[str]) -> list[Sentence]:
    """Every sentence with its speaker. A label counts as a name only if it repeats or is a known person."""
    lines: list[tuple[str, str, bool]] = []  # speaker field, text, had a time
    for who, text in parts:
        for line in [" ".join(text.split())] if who else text.splitlines():
            if "-->" in line:
                continue
            line = re.sub(r"<v(?:\.\w+)? ([^>]+)>", r"\1: ", line)
            bare = TIME.sub(" ", re.sub(r"[*_]{2}|</?\w+>", "", line))
            bare = re.sub(r"\s+:", ":", re.sub(r"^[\s>#*\-|\u2022\u2013]+", "", " ".join(bare.split())))
            lines.append((who, bare.strip(), bool(TIME.search(line))))
    counts: dict[str, int] = {}
    for who, line, timed in lines:
        labels = [who] if who else LABEL.findall(line)
        if not who and re.fullmatch(NAME, line):
            labels = [line, line] if timed else [line]
        for label in labels:
            counts[plain(label)] = counts.get(plain(label), 0) + 1

    def trusted(label: str) -> bool:
        known = any(same_person(label, p) == "yes" for p in people)
        return is_name(label) and (known or counts.get(plain(label), 0) >= 2)

    result: list[Sentence] = []

    def add(speaker: str, text: str) -> None:
        if GENERIC.fullmatch(speaker.strip()):
            speaker = ""
        text = re.sub(r"\b(Dr|Mr|Mrs|Ms|Prof|St|vs)\.", r"\1", text)
        for sentence in re.split(r"(?<=[.!?\u2026])[\"')\]]*\s+", text):
            words = plain(sentence).split()
            if words:
                result.append(Sentence(speaker, sentence.strip(), words))

    heading = ""
    for who, line, _ in lines:
        if who:
            add(who, line)
            continue
        if re.fullmatch(NAME, line) and (trusted(line) or GENERIC.fullmatch(line)):
            heading = line
            continue
        spots = [m for m in LABEL.finditer(line) if trusted(m.group(1)) or GENERIC.fullmatch(m.group(1))]
        add(heading, line[: spots[0].start()] if spots else line)
        for spot, after in zip(spots, [*spots[1:], None]):
            add(spot.group(1), line[spot.end() : after.start() if after else None])
    return result
