#!/usr/bin/env python3
"""Check a Firecrawl webhook receiver.

  scan PATH [PATH ...]   read the code for events that do not exist and missing signature checks
  probe URL              send nine synthetic deliveries to a receiver on this computer

--out FILE saves the report as a record of what was checked.

``probe`` refuses any address that is not local, because a receiver acts on what it accepts. The secret
comes from FIRECRAWL_WEBHOOK_SECRET; use a test value, set the same way in the receiver.
Exit codes: 0 no findings, 1 findings, 2 nothing could be checked.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import http.client
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", ".next", "vendor"}
SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".rb", ".php", ".json"}
MAX_BYTES = 2_000_000
DEADLINE_SECONDS = 10
JOB = "00000000-0000-4000-8000-000000000000"
LOCAL = {"127.0.0.1", "localhost", "::1"}
EVENT = re.compile(
    r"[\"'`](?P<name>(?:crawl|batch_scrape|extract|agent|monitor)\.(?!(?:log|jsonl?|csv|txt|html?|md|py|tsx?|jsx?|ya?ml|toml|xml|sql|db|sh)\b)[a-z_.]+)[\"'`]"
)
KNOWN = {
    "crawl.started", "crawl.page", "crawl.completed",
    "batch_scrape.started", "batch_scrape.page", "batch_scrape.completed",
    "agent.started", "agent.action", "agent.completed", "agent.failed", "agent.cancelled",
    "monitor.page", "monitor.check.completed",
}  # fmt: skip
DISTINCT = {name for name in KNOWN if name.startswith(("crawl.", "batch_scrape."))} | {
    "crawl.failed",
    "batch_scrape.failed",
}
SIGNATURE = "x-firecrawl-signature"
# A crawl started with a filter such as events: ["completed", "failed"]. Agent jobs do send "failed".
FILTER = re.compile(r"[\"']?events[\"']?\s*[:=]\s*\[[^\]]{0,300}[\"']failed[\"']")
START = re.compile(
    r"(?P<agent>/v2/agent\b|start_?agent|\.agent\s*\()"
    r"|/v[12]/(?:crawl|batch/scrape)\b|(?:start|async)_?(?:crawl|batch)|\.(?:crawl|batch_?scrape)\w*\s*\(",
    re.I,
)
SAFE_COMPARE = re.compile(
    r"compare_digest|timingSafeEqual|hmac\.Equal|hash_equals|secure_compare|constant_time|ct_eq|verify_slice"
)
HMAC = re.compile(r"createHmac|hmac\.new|hash_hmac|HMAC", re.I)
WORD = r"\w*(?:signature|digest|expected|computed|hash|hmac)\w*"
PLAIN_COMPARE = re.compile(
    rf"\b{WORD}(?:\([^)\n]*\))?\s*[!=]==?\s*(?!null\b|undefined\b|None\b|[\"'`\d])|[!=]==?\s*{WORD}\b(?!\.length)", re.I
)
HELPER = re.compile(r"(?:verif|valid)\w*(?:hmac|signature|webhook)\w*\s*\(", re.I)
# "if the secret is set, check": without the secret everything is accepted.
OPTIONAL_CHECK = re.compile(r"\bif\s*\(?\s*(?:[\w.]+\.)?\w*secret\w*\s*(?:\)|:|&&|and\b)", re.I)
JOB_LOOKUP = re.compile(
    r"get_?crawl_?(?:status|errors)|get_?batch_?scrape_?(?:status|errors)|check_?crawl_?status|/v[12]/(?:crawl|batch/scrape)/",
    re.I,
)
STRING = r"\"\"\".*?\"\"\"|'''.*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"
# A slash after a backslash belongs to a JavaScript regular expression, not to a comment.
SLASH = re.compile(f"(?P<keep>{STRING})|(?<!\\\\)//[^\n]*|(?<!\\\\)/\\*.*?\\*/", re.S)
HASH = re.compile(f"(?P<keep>{STRING})|(?<![^\\s])#[^\n]*", re.S)
# These are read from the code itself. The others depend on code the scan may not see.
CERTAIN = {"never-sent", "retired"}
NEVER = (
    "the webhook events page says it is never sent: a failed job sends completed, so read the job's status and /errors"
)


def strip_comments(text: str, suffix: str) -> str:
    """Blank out comments, keeping line numbers, so a commented-out check does not count."""
    if suffix == ".json":
        return text
    pattern = HASH if suffix in {".py", ".rb"} else SLASH
    return pattern.sub(lambda m: m.group() if m.group("keep") else re.sub(r"[^\n]", " ", m.group()), text)


def scan_text(text: str, suffix: str = ".py") -> list[tuple[int, str, str]]:
    text, found = strip_comments(text, suffix), []

    def line_of(at: int) -> int:
        return text.count("\n", 0, at) + 1

    events = [(line_of(m.start()), m["name"]) for m in EVENT.finditer(text)]
    for line, name in events:
        if name.startswith("extract."):
            found.append((line, "retired", f"{name}: /extract was shut down on 2026-12-17"))
        elif name in {"crawl.failed", "batch_scrape.failed"}:
            found.append((line, "never-sent", f"{name}: {NEVER}"))
        elif name not in KNOWN:
            found.append((line, "unknown-event", f"{name} is not a documented event"))
    for match in FILTER.finditer(text):
        starts = list(START.finditer(text))
        near = min(starts, key=lambda s: abs(s.start() - match.start()), default=None)
        if near and not near["agent"]:
            found.append((line_of(match.start()), "never-sent", f'"failed" in a crawl or batch filter: {NEVER}'))
        elif near is None:
            detail = '"failed" in an events filter, and no job start in this file: only agent jobs send it'
            found.append((line_of(match.start()), "check-filter", detail))
    if not events or suffix == ".json":
        return found
    line = events[0][0]
    if SIGNATURE not in text.lower():
        if not HELPER.search(text):
            found.append((line, "no-signature", "this file handles events and never checks X-Firecrawl-Signature"))
    else:
        plain = PLAIN_COMPARE.search(text)
        if plain and HMAC.search(text) and not SAFE_COMPARE.search(text):
            detail = "the signature seems to be compared with ==: use compare_digest or timingSafeEqual"
            found.append((line_of(plain.start()), "unsafe-compare", detail))
        optional = OPTIONAL_CHECK.search(text)
        if optional:
            detail = "the check seems to run only when a secret is set: without one, does it refuse everything?"
            found.append((line_of(optional.start()), "optional-check", detail))
    done = [at for at, name in events if name in {"crawl.completed", "batch_scrape.completed"}]
    if done and not JOB_LOOKUP.search(text):
        detail = "no job lookup in this file: completed always says success, so check that status and errors are read"
        found.append((done[0], "trusts-completed", detail))
    return found


def scan(paths: list[Path]) -> dict:
    findings, files, unread = [], 0, []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(path)
        if path.is_file():
            children = [path]
        else:
            children = []
            for root, folders, names in os.walk(path):
                folders[:] = sorted(f for f in folders if f not in SKIP_DIRS)
                children += [Path(root) / n for n in sorted(names) if not (Path(root) / n).is_symlink()]
        for file in children:
            if file.suffix not in SUFFIXES:
                continue
            try:
                if file.stat().st_size > MAX_BYTES:
                    raise ValueError("larger than 2 MB")
                text = file.read_text(encoding="utf-8")
            except (OSError, ValueError) as error:
                unread.append({"file": str(file), "reason": type(error).__name__})
                continue
            named = "firecrawl" in text.lower()
            events = {m["name"] for m in EVENT.finditer(text)}
            # A receiver may never name Firecrawl. These event names are distinctive enough to read it anyway.
            if not (events & DISTINCT or named and (events or FILTER.search(text) or SIGNATURE in text.lower())):
                continue
            files += 1
            findings += [
                {
                    "where": f"{file}:{line}",
                    "kind": kind,
                    "certain": named and kind in CERTAIN,
                    "detail": detail + ("" if named else " (this file never names Firecrawl)"),
                }
                for line, kind, detail in scan_text(text, file.suffix)
            ]
    return {"mode": "scan", "checked": files, "findings": findings, "unread": unread}


def sign(secret: bytes, body: bytes) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def deliveries(secret: bytes, job: str = JOB) -> list[tuple[str, bytes, str | None, bool, str]]:
    """(name, body, signature, should be accepted, what a wrong answer means)."""

    def event(kind, number, **extra):
        return {"success": True, "type": kind, "id": job, "webhookId": f"synthetic-{number}", "data": [],
                "metadata": {"synthetic": True}, **extra}  # fmt: skip

    plain = json.dumps(event("crawl.started", 1)).encode()
    spaced = json.dumps(
        event("crawl.page", 2, data=[{"markdown": "caf\u00e9 1.0"}]), indent=3, ensure_ascii=False
    ).encode()
    failed = json.dumps(event("crawl.page", 3, success=False, error="SYNTHETIC timeout")).encode()
    unknown = json.dumps(event("crawl.synthetic_new_event", 4)).encode()
    good = sign(secret, plain)
    wrong = sign(b"not-the-secret", plain)
    return [
        ("signed event", plain, good, True, "real deliveries are refused"),
        ("same delivery again", plain, good, True, "a retry is refused, so Firecrawl keeps retrying"),
        (
            "unusual spacing and accents",
            spaced,
            sign(secret, spaced),
            True,
            "the signature is checked on re-written JSON, not on the raw body",
        ),
        ("failed page event", failed, sign(secret, failed), True, "failed pages are refused and lost"),
        (
            "event type not seen before",
            unknown,
            sign(secret, unknown),
            True,
            "a new Firecrawl event would cause retries",
        ),
        ("no signature", plain, None, False, "anyone can post events"),
        ("wrong secret", plain, wrong, False, "anyone can post events"),
        (
            "body changed after signing",
            plain.replace(b"started", b"complete"),
            good,
            False,
            "the body is not covered by the check",
        ),
        ("malformed signature", plain, "sha256=", False, "an empty signature is accepted"),
    ]


def post(url: str, body: bytes, signature: str | None) -> tuple[int | None, float]:
    parts = urlsplit(url)
    kind = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    connection = kind(parts.hostname, parts.port, timeout=DEADLINE_SECONDS)
    headers = {"Content-Type": "application/json", "User-Agent": "firecrawl-webhook-verifier/2.0"}
    if signature is not None:
        headers["X-Firecrawl-Signature"] = signature
    start = time.monotonic()
    try:
        connection.request("POST", (parts.path or "/") + (f"?{parts.query}" if parts.query else ""), body, headers)
        status = connection.getresponse().status
    except (OSError, http.client.HTTPException):
        status = None
    finally:
        connection.close()
    return status, time.monotonic() - start


def probe(url: str, secret: str, send=post, job: str = JOB) -> dict:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or parts.hostname not in LOCAL:
        raise ValueError("only a receiver on this computer can be probed")
    if not secret:
        raise ValueError("FIRECRAWL_WEBHOOK_SECRET is not set")
    rows = []
    for name, body, signature, wanted, meaning in deliveries(secret.encode(), job):
        status, seconds = send(url, body, signature)
        if status is None:
            passed, note = False, "no answer within 10 seconds"
        elif wanted:
            passed = 200 <= status < 300 and seconds < DEADLINE_SECONDS
            note = "" if passed else meaning
        else:
            passed = 400 <= status < 500
            note = "" if passed else meaning if status < 400 else "refused with a server error: answer 401 instead"
        rows.append(
            {
                "delivery": name,
                "wanted": "accept" if wanted else "refuse",
                "http": status,
                "passed": passed,
                "note": note,
            }
        )
    if all(row["http"] is None for row in rows):
        raise ValueError("the receiver did not answer")
    same = rows[0]["http"] if len({row["http"] for row in rows}) == 1 else None
    if same in {404, 405} or 300 <= (same or 0) < 400:
        raise ValueError(
            f"every delivery got {same}, signed or not: this URL is not the receiver. Check path and slash"
        )
    real = [row for row in rows if row["wanted"] == "accept"]
    answers = {row["http"] for row in real}
    if len(answers) == 1 and not real[0]["passed"] and answers.isdisjoint({None, 400, 401, 403}):
        if all(row["passed"] for row in rows if row["wanted"] == "refuse"):
            for row in real:
                row["note"] = (
                    "the signature check works, but the receiver refused the event: it may not know this job ID"
                )
    elif not real[0]["passed"]:
        # Everything is refused, so spacing is not the cause.
        for row in real:
            row["note"] = row["note"] and "real deliveries are refused: do both sides use the same test secret?"
    return {"mode": "probe", "checked": len(rows), "rows": rows, "findings": [r for r in rows if not r["passed"]]}


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    count, stamp = len(report["findings"]), f"**Checked:** {report.get('checked_at', 'just now')}."
    if report["mode"] == "probe":
        lines = ["# Firecrawl webhook probe", "", f"**Result:** {report['checked'] - count} of {report['checked']} deliveries handled correctly.", stamp, "",
                 "| Delivery | Should | HTTP | Result | Meaning |", "| --- | --- | --- | --- | --- |"]  # fmt: skip
        lines += [f"| {r['delivery']} | {r['wanted']} | {r['http'] or 'none'} | {'pass' if r['passed'] else 'FAIL'} | {r['note'] or '-'} |"
                  for r in report["rows"]]  # fmt: skip
        lines += [
            "",
            "Accepting the same delivery twice is correct. Whether the work ran twice cannot be seen from outside: check the receiver's records.",
        ]
    else:
        lines = [
            "# Firecrawl webhook scan",
            "",
            f"**Result:** {count} findings. Files read: {report['checked']}.",
            stamp,
        ]
        if count:
            lines += ["", "| Where | Finding | Sure? | Detail |", "| --- | --- | --- | --- |"]
            lines += [
                f"| {cell(f['where'])} | {f['kind']} | {'yes' if f['certain'] else 'read the code'} | {cell(f['detail'])} |"
                for f in report["findings"]
            ]
        else:
            lines += ["", "Nothing matched. That does not show the receiver is correct: run probe."]
        if report["unread"]:
            lines += ["", "## Could not be read", ""] + [
                f"- {cell(u['file'])}: {u['reason']}" for u in report["unread"]
            ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, help="also save the report in this new file")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("scan").add_argument("paths", nargs="+", type=Path)
    mode = modes.add_parser("probe")
    mode.add_argument("url")
    mode.add_argument("--job-id", default=JOB, help="a job the receiver's test storage knows")
    args = parser.parse_args(argv)
    try:
        report = (
            scan(args.paths)
            if args.mode == "scan"
            else probe(args.url, os.environ.get("FIRECRAWL_WEBHOOK_SECRET", ""), job=args.job_id)
        )
        report["checked_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        text = json.dumps(report, indent=2) + "\n" if args.json else markdown(report)
        if args.out:
            with args.out.open("x", encoding="utf-8") as file:
                file.write(text)
    except (OSError, ValueError) as error:
        print(f"refused: {str(error)[:160]}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    if not report["checked"] or report.get("unread"):
        return 2
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
