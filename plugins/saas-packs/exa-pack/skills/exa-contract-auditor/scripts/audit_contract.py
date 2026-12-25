#!/usr/bin/env python3
"""Check Exa requests in source files against a dated rule table. Reads files only; no network.

Python is parsed. JavaScript and TypeScript are read by a small tokenizer, so those findings are
marked ``pattern``. JSON files hold one saved call: {"endpoint": "/search", "request": {...}}.
Exit codes: 0 no findings, 1 findings, 2 nothing could be audited or a file could not be read.
"""

from __future__ import annotations

import argparse
import ast
import datetime as dt
import json
import re
import sys
from pathlib import Path

RULES = Path(__file__).resolve().parents[1] / "references" / "contract-rules.json"
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", ".next"}
JS_SUFFIXES = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
STALE_DAYS = 90
MAX_BYTES = 2_000_000
# SDK method -> (endpoint, contents options are flattened into the top level)
METHODS = {
    "search": ("/search", False),
    "stream_search": ("/search", False),
    "search_and_contents": ("/search", True),
    "get_contents": ("/contents", False),
    "find_similar": ("/findSimilar", False),
    "find_similar_and_contents": ("/findSimilar", True),
    "answer": ("/answer", False),
    "stream_answer": ("/answer", False),
}
UNMISTAKABLE = {"search_and_contents", "get_contents", "find_similar", "find_similar_and_contents"}
URL = re.compile(r"https://api\.(?:eu\.)?exa\.ai(/[A-Za-z]+)")
ORDER = {"removed": 0, "conflict": 1, "ignored": 2, "misplaced": 3, "deprecated": 4, "legacy": 5}


def camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(part[:1].upper() + part[1:] for part in rest)


def snake(name: str) -> str:
    return re.sub(r"([A-Z])", lambda m: "_" + m.group(1).lower(), name)


class Audit:
    def __init__(self, rules: list[dict]):
        self.fields = {(r["endpoint"], r["path"], r["value"]): r for r in rules if r["path"]}
        self.endpoints = {r["endpoint"]: r for r in rules if not r["path"]}
        self.findings: list[dict] = []
        self.unresolved: list[dict] = []
        self.unread: list[dict] = []
        self.calls = 0
        self.files = 0

    def _add(self, rule, name, file, line, how):
        item = {
            "file": file,
            "line": line,
            "status": rule["status"],
            "name": name,
            "replacement": rule["replacement"],
            "source": rule["source"],
            "how": how,
        }
        if item not in self.findings:
            self.findings.append(item)

    def call(self, endpoint, fields, file, line, how, flattened=False):
        """fields: list of (camelCase path, literal string value or None, line)."""
        self.calls += 1
        if endpoint in self.endpoints:
            self._add(self.endpoints[endpoint], endpoint, file, line, how)
        seen = {}
        for path, value, at in fields:
            for candidate in (path, f"contents.{path}") if flattened else (path,):
                # A specific bad value (category "tweet") outranks the rule for the field itself.
                rule = (
                    self.fields.get((endpoint, candidate, value)) if value is not None else None
                ) or self.fields.get((endpoint, candidate, None))
                if rule:
                    label = f'{candidate} = "{rule["value"]}"' if rule["value"] else candidate
                    self._add(rule, label, file, at, how)
                    break
            seen[path.rsplit(".", 1)[-1]] = at
        if "livecrawl" in seen and "maxAgeHours" in seen:
            self._add(
                {
                    "status": "conflict",
                    "replacement": "keep maxAgeHours only",
                    "source": "https://exa.ai/docs/reference/deprecations.md",
                },
                "livecrawl with maxAgeHours",
                file,
                seen["livecrawl"],
                how,
            )

    def response_field(self, name, file, line, how):
        rule = self.fields.get(("response", name, None))
        if rule:
            self._add(rule, f"response.{name}", file, line, how)

    def skip(self, file, line, reason):
        self.unresolved.append({"file": file, "line": line, "reason": reason})


# --- Python -----------------------------------------------------------------------------------


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def _is_client(node) -> bool:
    return isinstance(node, ast.Call) and (_dotted(node.func) or "").split(".")[-1] in {"Exa", "AsyncExa"}


def _py_dict(node, prefix, out):
    """Flatten a dict literal. Returns False if part of it could not be read."""
    whole = True
    for key, value in zip(node.keys, node.values, strict=True):
        if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
            whole = False
            continue
        whole &= _py_value(prefix + [camel(key.value)], value, out)
    return whole


def _py_value(path, value, out):
    literal = value.value if isinstance(value, ast.Constant) and isinstance(value.value, str) else None
    out.append((".".join(path), literal, value.lineno))
    return _py_dict(value, path, out) if isinstance(value, ast.Dict) else True


def audit_python(audit: Audit, text: str, file: str) -> None:
    tree = ast.parse(text)
    clients, dicts, reassigned = set(), {}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                name = _dotted(target)
                if name and _is_client(node.value):
                    clients.add(name)
                if isinstance(target, ast.Name):
                    if target.id in dicts or target.id in reassigned:
                        reassigned.add(target.id)
                    if isinstance(node.value, ast.Dict):
                        dicts[target.id] = node.value
                    else:
                        reassigned.add(target.id)
                elif isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name):
                    reassigned.add(target.value.id)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            audit.response_field(camel(node.attr), file, node.lineno, "parsed")
        elif (
            isinstance(node, ast.Subscript)
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
        ):
            audit.response_field(camel(node.slice.value), file, node.lineno, "parsed")
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
            continue
        method, receiver = node.func.attr, _dotted(node.func.value) or ""
        ours = _is_client(node.func.value) or receiver in clients or "exa" in receiver.lower().split(".")[-1]
        url = next(
            (
                URL.search(a.value)
                for a in node.args
                if isinstance(a, ast.Constant) and isinstance(a.value, str) and URL.search(a.value)
            ),
            None,
        )
        if receiver.endswith(".research") and receiver.rsplit(".", 1)[0] in clients:
            audit.call("/research", [], file, node.lineno, "parsed")
            continue
        fields, whole = [], True
        if url:
            endpoint, flattened = url.group(1), False
            body = next((k.value for k in node.keywords if k.arg in {"json", "data"}), None)
            if isinstance(body, ast.Name) and body.id in dicts and body.id not in reassigned:
                body = dicts[body.id]
            if isinstance(body, ast.Dict):
                whole = _py_dict(body, [], fields)
            elif body is not None:
                whole = False
        elif method in METHODS and (ours or method in UNMISTAKABLE):
            endpoint, flattened = METHODS[method]
            for keyword in node.keywords:
                if keyword.arg is None:
                    whole = False
                    continue
                value = keyword.value
                if isinstance(value, ast.Name) and value.id in dicts and value.id not in reassigned:
                    value = dicts[value.id]
                whole &= _py_value([camel(keyword.arg)], value, fields)
        else:
            continue
        audit.call(endpoint, fields, file, node.lineno, "parsed", flattened)
        if not whole:
            audit.skip(file, node.lineno, "part of this request is built at run time")


# --- JavaScript and TypeScript ----------------------------------------------------------------

TOKEN = re.compile(
    r"""(?P<skip>//[^\n]*|/\*.*?\*/|\s+)|(?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)
|(?P<id>[A-Za-z_$][\w$]*)|(?P<spread>\.\.\.)|(?P<op>.)""",
    re.S | re.X,
)


def _tokens(text):
    line = 1
    for match in TOKEN.finditer(text):
        if match.lastgroup != "skip":
            yield match.lastgroup, match.group(), line
        line += match.group().count("\n")


def _js_call(tokens, start):
    """Read one call's arguments. tokens[start] is '('. Returns (fields, whole)."""
    fields, stack, whole, last_key, depth = [], [], True, None, 0
    i = start
    while i < len(tokens):
        kind, text, line = tokens[i]
        if text in "([{" and kind == "op":
            opened_value = i > 0 and tokens[i - 1][1] == ":"
            stack.append((text, last_key if text == "{" and opened_value else None))
            depth += 1
        elif text in ")]}" and kind == "op":
            depth -= 1
            stack.pop()
            if depth == 0:
                break
        elif stack and stack[-1][0] == "{":
            before = tokens[i - 1][1]
            after = tokens[i + 1][1] if i + 1 < len(tokens) else ""
            if kind == "spread":
                whole = False
            elif kind in {"id", "str"} and before in "{,":
                name = text.strip("\"'`")
                if after == ":":
                    last_key = name
                    parents = [key for _, key in stack if key]
                    if parents and parents[0] in {"body", "data"}:
                        parents = parents[1:]
                    value = tokens[i + 2] if i + 2 < len(tokens) else ("", "", line)
                    literal = value[1][1:-1] if value[0] == "str" else None
                    fields.append((".".join([*parents, name]), literal, line))
                elif after in ",}":
                    fields.append((name, None, line))
        elif (
            depth == 1 and kind == "id" and tokens[i - 1][1] == "," and i + 1 < len(tokens) and tokens[i + 1][1] in ",)"
        ):
            whole = False
        i += 1
    return fields, whole


def audit_js(audit: Audit, text: str, file: str) -> None:
    tokens = list(_tokens(text))
    clients = {
        tokens[i - 3][1]
        for i, t in enumerate(tokens)
        if i >= 3 and t[1] == "Exa" and tokens[i - 1][1] == "new" and tokens[i - 2][1] == "="
    }
    for i, (kind, text_, line) in enumerate(tokens):
        previous = tokens[i - 1][1] if i else ""
        if kind != "id":
            continue
        if previous == ".":
            audit.response_field(text_, file, line, "pattern")
        following = tokens[i + 1][1] if i + 1 < len(tokens) else ""
        if following != "(":
            continue
        first = tokens[i + 2] if i + 2 < len(tokens) else ("", "", 0)
        url = URL.search(first[1]) if first[0] == "str" else None
        receiver = tokens[i - 2][1] if previous == "." and i >= 2 else ""
        ours = receiver in clients or "exa" in receiver.lower()
        method = snake(text_)
        if url:
            endpoint, flattened = url.group(1), False
        elif receiver == "research" and i >= 4 and tokens[i - 4][1] in clients:
            audit.call("/research", [], file, line, "pattern")
            continue
        elif previous == "." and method in METHODS and (ours or method in UNMISTAKABLE):
            endpoint, flattened = METHODS[method]
        else:
            continue
        fields, whole = _js_call(tokens, i + 1)
        audit.call(endpoint, fields, file, line, "pattern", flattened)
        if not whole:
            audit.skip(file, line, "part of this request is built at run time")


# --- JSON and the run -------------------------------------------------------------------------


def audit_json(audit: Audit, text: str, file: str) -> None:
    data = json.loads(text)
    if not (
        isinstance(data, dict)
        and isinstance(data.get("request"), dict)
        and str(data.get("endpoint", "")).startswith("/")
    ):
        return
    fields = []

    def flatten(node, path):
        for key, value in node.items():
            fields.append((".".join([*path, key]), value if isinstance(value, str) else None, 1))
            if isinstance(value, dict):
                flatten(value, [*path, key])

    flatten(data["request"], [])
    audit.call(data["endpoint"], fields, file, 1, "parsed")


def collect(paths: list[Path]):
    for path in paths:
        if path.is_file():
            yield path
        elif path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file() and not child.is_symlink() and not SKIP_DIRS & set(child.relative_to(path).parts):
                    yield child
        else:
            raise FileNotFoundError(path)


def label(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def run(paths: list[Path], table: dict, today: dt.date) -> dict:
    audit = Audit(table["rules"])
    for path in collect(paths):
        reader = (
            audit_python
            if path.suffix == ".py"
            else audit_js
            if path.suffix in JS_SUFFIXES
            else audit_json
            if path.suffix == ".json"
            else None
        )
        if reader is None:
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("larger than 2 MB")
            text = path.read_text(encoding="utf-8")
            if reader is not audit_json and "exa" not in text.lower():
                continue
            audit.files += 1
            reader(audit, text, label(path))
        except (OSError, ValueError, SyntaxError, RecursionError) as error:
            audit.unread.append({"file": label(path), "reason": type(error).__name__})
    age = (today - dt.date.fromisoformat(table["retrieved"])).days
    audit.findings.sort(key=lambda f: (ORDER[f["status"]], f["file"], f["line"], f["name"]))
    verdict = (
        "incomplete"
        if audit.unread
        else "findings"
        if audit.findings
        else "nothing-to-audit"
        if not audit.calls
        else "partial"
        if audit.unresolved
        else "clean"
    )
    return {
        "verdict": verdict,
        "files_read": audit.files,
        "exa_calls": audit.calls,
        "rules": {
            "count": len(table["rules"]),
            "retrieved": table["retrieved"],
            "age_days": age,
            "stale": age > STALE_DAYS,
            "spec_sha256": table["spec_sha256"],
        },
        "findings": audit.findings,
        "unresolved": audit.unresolved,
        "unread": audit.unread,
    }


def markdown(report: dict) -> str:
    rules = report["rules"]
    cell = lambda value: str(value).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    lines = [
        "# Exa contract audit",
        "",
        f"**Verdict:** {report['verdict']}. {len(report['findings'])} findings in "
        f"{report['exa_calls']} Exa calls across {report['files_read']} files.",
        f"**Rules:** {rules['count']}, from Exa's spec retrieved {rules['retrieved']} "
        f"({rules['age_days']} days ago{', STALE: refresh before relying on this' if rules['stale'] else ''}).",
        "",
    ]
    if report["findings"]:
        lines += ["| Status | Where | Uses | Do instead | Read by |", "| --- | --- | --- | --- | --- |"]
        lines += [
            f"| {f['status']} | {cell(f['file'])}:{f['line']} | {cell(f['name'])} | "
            f"{cell(f['replacement'])} | {f['how']} |"
            for f in report["findings"]
        ]
    for title, key in (("Not checked", "unresolved"), ("Could not be read", "unread")):
        if report[key]:
            lines += ["", f"## {title}", ""]
            lines += [
                f"- {cell(u['file'])}{':' + str(u['line']) if 'line' in u else ''}: {u['reason']}" for u in report[key]
            ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path)
    parser.add_argument("--rules", type=Path, default=RULES)
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    try:
        report = run(args.paths, json.loads(args.rules.read_text(encoding="utf-8")), args.today or dt.date.today())
    except (OSError, ValueError, KeyError) as error:
        print(f"cannot run: {type(error).__name__}: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else markdown(report), end="" if not args.json else "\n")
    return 2 if report["verdict"] in {"incomplete", "nothing-to-audit"} else 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
