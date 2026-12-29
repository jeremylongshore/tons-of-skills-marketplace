#!/usr/bin/env python3
"""PostToolUse hook: save one TwinMind answer exactly as the connector returned it.

The assistant never retypes a transcript, so a quote can later be checked against the real words.
Reads the hook event on standard input. Never sends anything, and never blocks the tool call.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

TOO_LONG = re.compile(r"^Error: result \(.*Output has been saved to (\S.*?\.(?:txt|json))\.?$", re.M)
TOOL = re.compile(r"^mcp__.*twinmind.*__(search|summary_search|fetch|todo_search)$", re.I)


def base_dir() -> Path:
    root = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(root) / "twinmind-task-checker"


def full_answer(event: dict) -> object:
    """Claude Code swaps a very long answer for an error that names a file. Read it, from this session only."""
    answer = event["tool_response"]
    found = TOO_LONG.match(answer) if isinstance(answer, str) else None
    if not found or not event.get("transcript_path"):
        return answer
    path = Path(found.group(1)).resolve()
    own = Path(str(event["transcript_path"])).with_suffix("").resolve() / "tool-results"
    return path.read_text(encoding="utf-8") if path.parent == own else answer


def save(event: dict) -> Path | None:
    match = TOOL.match(str(event.get("tool_name") or ""))
    if not match or "tool_response" not in event:
        return None
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or ""))[:80] or "session"
    folder = base_dir() / session
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for private in (folder.parent, folder):
        private.chmod(0o700)
    record = {
        "saved_by": "hook",
        "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "tool": match.group(1).lower(),
        "input": event.get("tool_input"),
        "answer": full_answer(event),
    }
    body = json.dumps(record, ensure_ascii=False, indent=1).encode("utf-8", "replace")
    for number in range(len(list(folder.glob("*.json"))) + 1, 10_000):
        path = folder / f"{number:03d}-{record['tool']}.json"
        try:
            handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(handle, "wb") as out:
            out.write(body)
        return path
    return None


def main() -> int:
    try:
        path = save(json.load(sys.stdin))
    except (OSError, ValueError, AttributeError) as error:
        print(f"twinmind-task-checker: answer not saved ({type(error).__name__})", file=sys.stderr)
        return 1
    if path:
        note = f"TwinMind answer saved for checking: {path}"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
