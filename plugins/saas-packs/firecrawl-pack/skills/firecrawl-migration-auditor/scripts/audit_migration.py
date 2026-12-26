#!/usr/bin/env python3
"""Find Firecrawl calls that no longer work, or work differently, in v2. Reads files only; no network.

Firecrawl shut down API v1 and every /extract route on 2026-12-17 (2026-12-10 on free plans): HTTP 410. Rules live in
references/migration-rules.json, taken from Firecrawl's two migration guides. Matching is by pattern
after comments are removed, so a finding names a line to read, not a proven fault. --out saves the report;
--before FILE compares it with an earlier --json report, to show what a migration fixed.
Exit codes: 0 no findings, 1 findings, 2 nothing could be audited or a file could not be read.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

RULES = Path(__file__).resolve().parents[1] / "references" / "migration-rules.json"
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", ".next", "vendor", "target"}
LANGUAGES = {
    ".py": "python", ".ipynb": "python",
    ".js": "js", ".jsx": "js", ".ts": "js", ".tsx": "js", ".mjs": "js", ".cjs": "js",
    ".go": "go", ".rs": "rust",
    ".json": "config", ".yaml": "config", ".yml": "config", ".toml": "config", ".mod": "config", ".txt": "config",
    ".sh": "shell", ".env": "shell",
    ".php": "web", ".rb": "web",
}  # fmt: skip
# Files known by name, not by suffix.
NAMED = {"Pipfile": "config", "setup.cfg": "config", "Dockerfile": "shell", "Containerfile": "shell"}
PYTHON_MANIFESTS = (".txt", "pyproject.toml", "Pipfile", "setup.py", "setup.cfg", ".ipynb")
LOCKFILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Cargo.lock"}
ORDER = {"dead": 0, "breaks": 1, "review": 2}
STALE_DAYS = 90
MAX_BYTES = 2_000_000

STRING = r"\"\"\".*?\"\"\"|'''.*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"
# A slash after a backslash belongs to a JavaScript regular expression, not to a comment.
SLASH = re.compile(f"(?P<keep>{STRING})|(?<!\\\\)//[^\n]*|(?<!\\\\)/\\*.*?\\*/", re.S)
HASH = re.compile(f"(?P<keep>{STRING})|(?<![^\\s])#[^\n]*", re.S)
# Oldest major version of each SDK that calls v2, from the v1 to v2 guide.
SDK_FLOOR = {
    "@mendable/firecrawl-js": (2, 0, 0),
    "firecrawl": (2, 0, 0),
    "firecrawl-py": (3, 0, 0),
    "firecrawl-mcp": (2, 0, 0),
}
MCP_EXTRACT_FLOOR = (3, 23, 7)
PIN_ADVICE = {
    "sdk": ("dead", "upgrade to the latest release: this one calls v1", "migrate-to-v2"),
    "sdk-range": ("review", "this range allows old and current releases: check the installed version in the lockfile. Too old, and it calls v1", "migrate-to-v2"),
    "mcp-extract": ("review", "upgrade to 3.23.7 or later: firecrawl_extract in this release still calls /extract", "migrating-from-extract"),
}  # fmt: skip
PIN = re.compile(
    r"""(?<![\w/@-])["']?(?P<name>@mendable/firecrawl-js|firecrawl-py|firecrawl-mcp|firecrawl)["']?
        (?:\[[\w,\s-]*\])?\s*(?:@|:|={2,3}|~=|=(?!=)|(?P<open>>=?)|\^)\s*["']?\s*(?P<op>[\^~]|[=~<>!]=|=|>|<)?\s*
        (?P<version>\d+(?:\.\d+){0,2})""",
    re.X,
)


def strip_comments(text: str, language: str) -> str:
    """Blank out comments but keep line numbers. Strings are kept: they hold the URLs."""
    pattern = (
        SLASH if language in {"js", "go", "rust", "php"} else HASH if language in {"python", "shell", "rb"} else None
    )
    if pattern is None:
        return text
    return pattern.sub(lambda m: m.group() if m.group("keep") else re.sub(r"[^\n]", " ", m.group()), text)


def language_of(path: Path) -> str | None:
    """By suffix, also for copies such as .mcp.json.example."""
    if path.name.startswith(".env"):
        return "shell"
    if path.name in NAMED or path.name.startswith("Dockerfile."):
        return NAMED.get(path.name, "shell")
    return next((LANGUAGES[s] for s in reversed(path.suffixes) if s in LANGUAGES), None)


def _version(text: str) -> tuple[int, int, int]:
    parts = [int(part) for part in text.split(".")]
    return tuple((parts + [0, 0])[:3])  # type: ignore[return-value]


def pins(text: str, manifest: str):
    """Yield (line, package, version, problem) for SDK versions that cannot reach v2."""
    for match in PIN.finditer(text):
        name, version = match["name"], _version(match["version"])
        floor = SDK_FLOOR[name]
        if name == "firecrawl" and (manifest.endswith(PYTHON_MANIFESTS) or "==" in match.group()):
            floor = SDK_FLOOR["firecrawl-py"]
        if match["op"] in {"<", "<=", "!="}:
            continue
        line = text.count("\n", 0, match.start()) + 1
        rest = text[match.end() :].split("\n", 1)[0]
        # ">=1.0" can install a current release today, unless an upper bound stops below v2. A lockfile shows which.
        upper = re.match(r"[^,\s\"'<]*[\s,]*<(=?)\s*(\d+(?:\.\d+){0,2})", rest)
        reaches = not upper or _version(upper[2]) > floor or bool(upper[1]) and _version(upper[2]) == floor
        if version < floor and (match["open"] or match["op"] in {">=", ">"}) and reaches:
            yield line, name, match["version"], "sdk-range"
        elif version < floor:
            yield line, name, match["version"], "sdk"
        elif name == "firecrawl-mcp" and version < MCP_EXTRACT_FLOOR:
            yield line, name, match["version"], "mcp-extract"


def collect(paths: list[Path]):
    for path in paths:
        if path.is_file():
            yield path
        elif path.is_dir():
            for root, folders, names in os.walk(path):
                folders[:] = sorted(f for f in folders if f not in SKIP_DIRS)
                for name in sorted(names):
                    child = Path(root) / name
                    if not child.is_symlink():
                        yield child
        else:
            raise FileNotFoundError(path)


def cells(text: str) -> list[tuple[int | None, str]]:
    """(cell number, source) for the code cells of a notebook. Saved output is not code."""
    book = json.loads(text)
    found = []
    for number, cell in enumerate(book.get("cells") or [], 1):
        if cell.get("cell_type") == "code":
            source = cell.get("source") or ""
            found.append((number, source if isinstance(source, str) else "".join(source)))
    return found


def own_report(text: str) -> bool:
    """A saved --json report, or the rule table, quotes dead calls. It is not code that makes them."""
    return text.lstrip().startswith("{") and '"silent_changes"' in text and '"docs_commit"' in text


def label(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def audit_text(text: str, language: str, name: str, rules: list[dict], whole: str | None = None) -> list[dict]:
    comments = Path(name).suffix[1:] if language == "web" else language
    code, found = strip_comments(text, comments), {}
    # The host in one place and the path in another is common, and then the path alone looks self-hosted.
    # In a notebook they can be in different cells, so the whole notebook is searched.
    hosted = "api.firecrawl.dev" in (code if whole is None else whole)
    for rule in rules:
        if language not in rule["languages"]:
            continue
        for match in re.finditer(rule["pattern"], code):
            line = code.count("\n", 0, match.start()) + 1
            status, advice = rule["status"], rule["replacement"]
            joined = match.group().startswith("$") or re.search(r"(?:[})]|[+.]\s*[\"'`])$", code[: match.start()])
            if rule["id"] in {"self-host-v1", "extract-path"} and hosted and joined:
                status = "dead"
                if rule["id"] == "self-host-v1":
                    advice = "use /v2: this file sends to api.firecrawl.dev, where v1 is shut down"
            # One line, one topic: the first rule in the table wins, so specific rules come first.
            found.setdefault((line, rule["topic"]), {
                "line": line, "status": status, "rule": rule["id"], "found": match.group().strip()[:80],
                "replacement": advice, "source": rule["source"],
            })  # fmt: skip
    if language in {"config", "shell"} or name.endswith(("setup.py", ".ipynb")):
        for line, package, version, problem in pins(code, name):
            status, advice, page = PIN_ADVICE[problem]
            found[(line, "pin")] = {
                "line": line, "status": status, "rule": f"{problem}-version", "found": f"{package} {version}",
                "replacement": advice, "source": f"https://docs.firecrawl.dev/{page}.md",
            }  # fmt: skip
    return list(found.values())


def run(paths: list[Path], table: dict, today: dt.date) -> dict:
    findings, unread, files, seen = [], [], 0, []
    for path in collect(paths):
        language = language_of(path)
        if language is None or path.name in LOCKFILES:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("larger than 2 MB")
            text = path.read_text(encoding="utf-8-sig")
            if own_report(text):
                continue
            parts = cells(text) if path.suffix == ".ipynb" else [(None, text)]
        except (OSError, ValueError, AttributeError, TypeError) as error:
            unread.append({"file": label(path), "reason": type(error).__name__})
            continue
        seen.append(label(path))
        if "firecrawl" not in text.lower():
            continue
        files += 1
        whole = "\n".join(part for _, part in parts)
        for cell, part in parts:
            where = {"file": label(path)} | ({"cell": cell} if cell else {})
            findings += [where | item for item in audit_text(part, language, path.name, table["rules"], whole)]
    findings.sort(key=lambda f: (ORDER[f["status"]], f["file"], f.get("cell", 0), f["line"], f["rule"]))
    topics = {f["rule"] for f in findings}
    checks = [c for c in table["silent_changes"] if topics & set(c["when"])]
    age = (today - dt.date.fromisoformat(table["retrieved"])).days
    verdict = (
        "incomplete" if unread else "findings" if findings else "clean" if files else "nothing-to-audit"
    )  # fmt: skip
    return {
        "verdict": verdict,
        "files_read": files,
        "counts": {status: Counter(f["status"] for f in findings)[status] for status in ORDER},
        "rules": {"count": len(table["rules"]), "retrieved": table["retrieved"], "age_days": age,
                  "stale": age > STALE_DAYS, "docs_commit": table["docs_commit"]},
        "findings": findings,
        "silent_changes": [{"check": c["check"], "source": c["source"]} for c in checks],
        "unread": unread,
        "seen": seen,
    }  # fmt: skip


def compare(report: dict, before: dict) -> dict:
    """What a migration fixed. Keyed by file, rule and text, because line numbers move.

    A finding counts as gone only when its file was read again. A narrower path proves nothing about the rest.
    """

    def keys(item):
        return Counter((f["file"], f["rule"], f["found"]) for f in item["findings"])

    old, new = keys(before), keys(report)
    return {
        "before": before["counts"], "after": report["counts"], "before_at": str(before.get("checked_at"))[:20],
        "fixed": sum(n for key, n in (old - new).items() if key[0] in report["seen"]),
        "new": sum((new - old).values()),
        "not_read_again": sum(n for key, n in old.items() if key[0] not in report["seen"]),
    }  # fmt: skip


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")

    rules, counts = report["rules"], report["counts"]
    stale = ", STALE: read the guides again before relying on this" if rules["stale"] else ""
    lines = [
        "# Firecrawl migration audit",
        "",
        f"**Verdict:** {report['verdict']}. {counts['dead']} dead, {counts['breaks']} breaking, "
        f"{counts['review']} to review, in {report['files_read']} files that mention Firecrawl.",
        *([f"**Checked:** {report['checked_at']}."] if report.get("checked_at") else []),
        f"**Rules:** {rules['count']}, retrieved {rules['retrieved']} ({rules['age_days']} days ago{stale}).",
    ]
    if report.get("change"):
        change = report["change"]
        lines += [
            "", "| | Dead | Breaking | To review |", "| --- | --- | --- | --- |",
            *(f"| {name} | {c['dead']} | {c['breaks']} | {c['review']} |"
              for name, c in ((f"Before ({cell(change['before_at'])})", change["before"]), ("Now", change["after"]))),
            "", f"{change['fixed']} findings are gone and {change['new']} are new.",
        ]  # fmt: skip
        if change["not_read_again"]:
            lines.append(
                f"{change['not_read_again']} earlier findings are in files that were not read this time, so they are not "
                "counted as gone. Run it on the same path, from the same folder."
            )
    if not report["files_read"]:
        lines += ["", "No file in a language this tool reads mentions Firecrawl. That is not a pass: check the path."]
    if report["findings"]:
        lines += ["", "| Status | Where | Found | Do instead |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {f['status']} | {cell(f['file'])}{' cell ' + str(f['cell']) if f.get('cell') else ''}:{f['line']} | {cell(f['found'])} | {cell(f['replacement'])} |"
            for f in report["findings"]
        ]
    if report["silent_changes"]:
        lines += ["", "## Changes that raise no error", ""]
        lines += [f"- {c['check']}" for c in report["silent_changes"]]
    if report["unread"]:
        lines += ["", "## Could not be read", ""] + [f"- {cell(u['file'])}: {u['reason']}" for u in report["unread"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--rules", type=Path, default=RULES)
    parser.add_argument("--before", type=Path, help="an earlier --json report, to show what was fixed")
    parser.add_argument("--out", type=Path, help="also save the report in this new file")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        report = run(
            args.paths,
            json.loads(args.rules.read_text(encoding="utf-8")),
            args.today or dt.datetime.now(dt.timezone.utc).date(),
        )
        report["checked_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if args.before:
            report["change"] = compare(report, json.loads(args.before.read_text(encoding="utf-8")))
        text = json.dumps(report, indent=2) + "\n" if args.json else markdown(report)
        if args.out:
            with args.out.open("x", encoding="utf-8") as file:
                file.write(text)
    except (OSError, ValueError, KeyError, TypeError, re.error) as error:
        print(f"cannot run: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    sys.stdout.write(text)
    return 2 if report["verdict"] in {"incomplete", "nothing-to-audit"} else 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
