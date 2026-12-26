#!/usr/bin/env python3
"""Check a Firecrawl webhook receiver.

  scan PATH [PATH ...]   read the code for events that do not exist and missing signature checks
  probe URL              send nine synthetic deliveries to a receiver on this computer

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
from pathlib import Path
from urllib.parse import urlsplit

SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", ".next", "vendor"}
SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".rb", ".php"}
MAX_BYTES = 2_000_000
DEADLINE_SECONDS = 10
LOCAL = {"127.0.0.1", "localhost", "::1"}
EVENT = re.compile(r"[\"'`](?P<name>(?:crawl|batch_scrape|extract|agent|monitor)\.[a-z_.]+)[\"'`]")
KNOWN = {
    "crawl.started", "crawl.page", "crawl.completed",
    "batch_scrape.started", "batch_scrape.page", "batch_scrape.completed",
    "agent.started", "agent.action", "agent.completed", "agent.failed", "agent.cancelled",
    "monitor.page", "monitor.check.completed",
}  # fmt: skip
SAFE_COMPARE = re.compile(
    r"compare_digest|timingSafeEqual|hmac\.Equal|hash_equals|secure_compare|constant_time|ct_eq|verify_slice"
)
JOB_LOOKUP = re.compile(
    r"get_?crawl_?status|get_?crawl_?errors|get_?batch_?scrape_?(?:status|errors)|/v2/(?:crawl|batch/scrape)/", re.I
)


def scan_text(text: str) -> list[tuple[int, str, str]]:
    found = []
    events = [(text.count("\n", 0, m.start()) + 1, m["name"]) for m in EVENT.finditer(text)]
    for line, name in events:
        if name.startswith("extract."):
            found.append((line, "retired", f"{name}: /extract was shut down on 2026-12-17"))
        elif name in {"crawl.failed", "batch_scrape.failed"}:
            found.append((line, "never-sent", f"{name} does not exist: a failed job sends the completed event"))
        elif name not in KNOWN:
            found.append((line, "unknown-event", f"{name} is not a documented event"))
    if not events:
        return found
    line = events[0][0]
    if "x-firecrawl-signature" not in text.lower():
        found.append((line, "no-signature", "this file handles events and never reads X-Firecrawl-Signature"))
    elif not SAFE_COMPARE.search(text):
        found.append((line, "unsafe-compare", "no timing-safe comparison found: use compare_digest or timingSafeEqual"))
    done = [at for at, name in events if name in {"crawl.completed", "batch_scrape.completed"}]
    if done and not JOB_LOOKUP.search(text):
        found.append((done[0], "trusts-completed", "completed always says success: read the job status and its errors"))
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
            if "firecrawl" not in text.lower() or not (EVENT.search(text) or "x-firecrawl-signature" in text.lower()):
                continue
            files += 1
            findings += [
                {"where": f"{file}:{line}", "kind": kind, "detail": detail} for line, kind, detail in scan_text(text)
            ]
    return {"mode": "scan", "checked": files, "findings": findings, "unread": unread}


def sign(secret: bytes, body: bytes) -> str:
    return "sha256=" + hmac.new(secret, body, hashlib.sha256).hexdigest()


def deliveries(secret: bytes) -> list[tuple[str, bytes, str | None, bool, str]]:
    """(name, body, signature, should be accepted, what a wrong answer means)."""
    job = "00000000-0000-4000-8000-000000000000"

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


def probe(url: str, secret: str, send=post) -> dict:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"} or parts.hostname not in LOCAL:
        raise ValueError("only a receiver on this computer can be probed")
    if not secret:
        raise ValueError("FIRECRAWL_WEBHOOK_SECRET is not set")
    rows = []
    for name, body, signature, wanted, meaning in deliveries(secret.encode()):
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
    return {"mode": "probe", "checked": len(rows), "rows": rows, "findings": [r for r in rows if not r["passed"]]}


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    count = len(report["findings"])
    if report["mode"] == "probe":
        lines = ["# Firecrawl webhook probe", "", f"**Result:** {report['checked'] - count} of {report['checked']} deliveries handled correctly.", "",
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
            f"**Result:** {count} findings. Receiver files read: {report['checked']}.",
        ]
        if count:
            lines += ["", "| Where | Finding | Detail |", "| --- | --- | --- |"]
            lines += [f"| {cell(f['where'])} | {f['kind']} | {cell(f['detail'])} |" for f in report["findings"]]
        if report["unread"]:
            lines += ["", "## Could not be read", ""] + [
                f"- {cell(u['file'])}: {u['reason']}" for u in report["unread"]
            ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("scan").add_argument("paths", nargs="+", type=Path)
    modes.add_parser("probe").add_argument("url")
    args = parser.parse_args(argv)
    try:
        report = (
            scan(args.paths) if args.mode == "scan" else probe(args.url, os.environ.get("FIRECRAWL_WEBHOOK_SECRET", ""))
        )
    except (OSError, ValueError) as error:
        print(f"refused: {str(error)[:160]}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2) + "\n" if args.json else markdown(report))
    if not report["checked"] or report.get("unread"):
        return 2
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
