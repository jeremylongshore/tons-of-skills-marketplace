#!/usr/bin/env python3
"""Find Firecrawl calls that no longer work, or work differently, in v2. Reads files only; no network.

Firecrawl shut down API v1 and every /extract route on 2026-12-17; they answer HTTP 410. Rules live in
references/migration-rules.json, taken from Firecrawl's two migration guides. Matching is by pattern
after comments are removed, so a finding names a line to read, not a proven fault.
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
}  # fmt: skip
LOCKFILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock", "Cargo.lock"}
ORDER = {"dead": 0, "breaks": 1, "review": 2}
STALE_DAYS = 90
MAX_BYTES = 2_000_000

STRING = r"\"\"\".*?\"\"\"|'''.*?'''|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`"
SLASH = re.compile(f"(?P<keep>{STRING})|//[^\n]*|/\\*.*?\\*/", re.S)
HASH = re.compile(f"(?P<keep>{STRING})|(?<![^\\s])#[^\n]*", re.S)
# Oldest major version of each SDK that calls v2, from the v1 to v2 guide.
SDK_FLOOR = {
    "@mendable/firecrawl-js": (2, 0, 0),
    "firecrawl": (2, 0, 0),
    "firecrawl-py": (3, 0, 0),
    "firecrawl-mcp": (2, 0, 0),
}
MCP_EXTRACT_FLOOR = (3, 23, 7)
PIN = re.compile(
    r"""(?<![\w/@-])["']?(?P<name>@mendable/firecrawl-js|firecrawl-py|firecrawl-mcp|firecrawl)["']?
        (?:\[[\w,\s-]*\])?\s*(?:@|:|={1,3}|~=|>=|\^)\s*["']?\s*(?P<op>[\^~]|[=~<>!]=|=|>|<)?\s*
        (?P<version>\d+(?:\.\d+){0,2})""",
    re.X,
)


def strip_comments(text: str, language: str) -> str:
    """Blank out comments but keep line numbers. Strings are kept: they hold the URLs."""
    pattern = SLASH if language in {"js", "go", "rust"} else HASH if language in {"python", "shell"} else None
    if pattern is None:
        return text
    return pattern.sub(lambda m: m.group() if m.group("keep") else re.sub(r"[^\n]", " ", m.group()), text)


def _version(text: str) -> tuple[int, int, int]:
    parts = [int(part) for part in text.split(".")]
    return tuple((parts + [0, 0])[:3])  # type: ignore[return-value]


def pins(text: str, manifest: str):
    """Yield (line, package, version, problem) for SDK versions that cannot reach v2."""
    for match in PIN.finditer(text):
        name, version = match["name"], _version(match["version"])
        floor = SDK_FLOOR[name]
        if name == "firecrawl" and manifest.endswith((".txt", "pyproject.toml")):
            floor = SDK_FLOOR["firecrawl-py"]
        if match["op"] in {"<", "<=", "!="}:
            continue
        line = text.count("\n", 0, match.start()) + 1
        if version < floor:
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


def label(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def audit_text(text: str, language: str, name: str, rules: list[dict]) -> list[dict]:
    code, found = strip_comments(text, language), {}
    for rule in rules:
        if language not in rule["languages"]:
            continue
        for match in re.finditer(rule["pattern"], code):
            line = code.count("\n", 0, match.start()) + 1
            # One line, one topic: the first rule in the table wins, so specific rules come first.
            found.setdefault((line, rule["topic"]), {
                "line": line, "status": rule["status"], "rule": rule["id"], "found": match.group().strip()[:80],
                "replacement": rule["replacement"], "source": rule["source"],
            })  # fmt: skip
    if language in {"config", "shell"}:
        for line, package, version, problem in pins(code, name):
            dead = problem == "sdk"
            found[(line, "pin")] = {
                "line": line, "status": "dead" if dead else "review", "rule": f"{problem}-version",
                "found": f"{package} {version}",
                "replacement": "upgrade to the latest release: this one calls v1"
                if dead else "upgrade to 3.23.7 or later: firecrawl_extract in this release still calls /extract",
                "source": "https://docs.firecrawl.dev/migrate-to-v2.md"
                if dead else "https://docs.firecrawl.dev/migrating-from-extract.md",
            }  # fmt: skip
    return list(found.values())


def run(paths: list[Path], table: dict, today: dt.date) -> dict:
    findings, unread, files = [], [], 0
    for path in collect(paths):
        language = "shell" if path.name.startswith(".env") else LANGUAGES.get(path.suffix)
        if language is None or path.name in LOCKFILES:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("larger than 2 MB")
            text = path.read_text(encoding="utf-8")
        except (OSError, ValueError) as error:
            unread.append({"file": label(path), "reason": type(error).__name__})
            continue
        if "firecrawl" not in text.lower():
            continue
        files += 1
        findings += [{"file": label(path), **item} for item in audit_text(text, language, path.name, table["rules"])]
    findings.sort(key=lambda f: (ORDER[f["status"]], f["file"], f["line"], f["rule"]))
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
        f"**Rules:** {rules['count']}, retrieved {rules['retrieved']} ({rules['age_days']} days ago{stale}).",
    ]
    if report["findings"]:
        lines += ["", "| Status | Where | Found | Do instead |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {f['status']} | {cell(f['file'])}:{f['line']} | {cell(f['found'])} | {cell(f['replacement'])} |"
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
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        report = run(
            args.paths,
            json.loads(args.rules.read_text(encoding="utf-8")),
            args.today or dt.datetime.now(dt.timezone.utc).date(),
        )
    except (OSError, ValueError, KeyError, re.error) as error:
        print(f"cannot run: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else markdown(report), end="\n" if args.json else "")
    return 2 if report["verdict"] in {"incomplete", "nothing-to-audit"} else 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
