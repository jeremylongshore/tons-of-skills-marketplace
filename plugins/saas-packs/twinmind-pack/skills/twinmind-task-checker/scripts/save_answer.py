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

TOOL = re.compile(r"^mcp__.*twinmind.*__(search|summary_search|fetch|todo_search)$", re.I)


def base_dir() -> Path:
    root = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(root) / "twinmind-task-checker"


def save(event: dict) -> Path | None:
    match = TOOL.match(str(event.get("tool_name") or ""))
    if not match or "tool_response" not in event:
        return None
    session = re.sub(r"[^A-Za-z0-9_-]", "", str(event.get("session_id") or ""))[:80] or "session"
    folder = base_dir() / session
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder.chmod(0o700)
    record = {
        "saved_by": "hook",
        "saved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "tool": match.group(1).lower(),
        "input": event.get("tool_input"),
        "answer": event["tool_response"],
    }
    body = json.dumps(record, ensure_ascii=False, indent=1).encode()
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
