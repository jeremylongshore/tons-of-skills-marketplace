#!/usr/bin/env python3
"""Find every Mistral model ID, SDK pin and drift-prone SDK call in an application repository.

Read-only: walks the tree, reads text files, writes one JSON usage file (mode 0600). It never
edits the repository, never runs the code, never installs anything and never reads ``.env``
files. File contents are untrusted data: only the matched token is recorded, never the line,
so instructions or secrets in a file cannot reach the output.

Usage:
  python3 scan_repo.py --repo ./app --out usages.json
  python3 scan_repo.py --repo ./app --out usages.json --force

Exit codes: 0 written; 2 bad input (missing repo, output exists without --force).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_FILES = 20000
SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    "site-packages",
}
CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
CONFIG_SUFFIXES = {".yaml", ".yml", ".toml", ".json", ".ini", ".cfg"}
PYTHON_MANIFESTS = ("requirements", "pyproject.toml", "setup.cfg", "Pipfile")
LOCKFILES = {"uv.lock", "poetry.lock", "Pipfile.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock"}
PACKAGES = ("mistralai", "@mistralai/mistralai", "@mistralai/mistralai-azure", "@mistralai/mistralai-gcp")

MODEL_TOKEN = (
    r"(?:open-)?(?:mistral|codestral|pixtral|ministral|magistral|devstral|mixtral|voxtral)-[a-z0-9][a-z0-9.\-]*[a-z0-9]"
)
MODEL_IN_QUOTES = re.compile(r"[\"'`](" + MODEL_TOKEN + r")[\"'`]")
MODEL_BARE = re.compile(r"(?<![A-Za-z0-9_./@-])(" + MODEL_TOKEN + r")(?![A-Za-z0-9_./-])")

CODE_PATTERNS: tuple[tuple[str, re.Pattern[str], set[str]], ...] = (
    ("legacy_client", re.compile(r"\bMistralClient\b"), {".py"}),
    ("import_style_old", re.compile(r"^\s*from\s+mistralai\s+import\s+"), {".py"}),
    ("import_style_new", re.compile(r"^\s*from\s+mistralai\.client\s+import\s+(?!.*\bMistralClient\b)"), {".py"}),
    (
        "removed_chat_tool",
        re.compile(r"[\"']?\btype\b[\"']?\s*[:=]\s*[\"'](web_search_premium|web_search|code_interpreter)[\"']"),
        CODE_SUFFIXES,
    ),
    ("beta_agents", re.compile(r"\.beta\.agents\b"), CODE_SUFFIXES),
    ("beta_conversations", re.compile(r"\.beta\.conversations\b"), CODE_SUFFIXES),
    ("safe_prompt", re.compile(r"\b(?:safe_prompt|safePrompt)\b\s*[:=]"), CODE_SUFFIXES),
    ("fine_tuning_call", re.compile(r"\.(?:fine_tuning|fineTuning)\.(?:jobs|create|list)\b"), CODE_SUFFIXES),
)
MISTRAL_BASE_URL = re.compile(
    r"(?:base_url|baseURL|baseUrl|api_base|OPENAI_BASE_URL)\b.{0,40}?https://api(?:\.eu|\.us)?\.mistral\.ai"
)
OPENAI_CLIENT = re.compile(
    r"\bfrom\s+openai\s+import\b|\bimport\s+openai\b|\bnew\s+OpenAI\s*\(|from\s+[\"']openai[\"']"
)

REQ_PIN = re.compile(
    r"^\s*(mistralai)(?![A-Za-z0-9_.\-])(?:\[[^\]]*\])?\s*(==|>=|<=|~=|>|<|!=)?\s*([0-9][0-9A-Za-z.\-+]*)?"
)
TOML_DEP = re.compile(
    r"[\"'](mistralai)(?![A-Za-z0-9_.\-])(?:\[[^\]]*\])?\s*(==|>=|<=|~=|>|<)?\s*([0-9][0-9A-Za-z.\-+]*)?"
)
LOCK_TOML_BLOCK = re.compile(r"\[\[package\]\]\s*\nname\s*=\s*\"([^\"]+)\"\s*\nversion\s*=\s*\"([^\"]+)\"")
# Classic yarn.lock writes `version "x"`; Yarn Berry (v2+) writes `version: x`.
YARN_ENTRY = re.compile(
    r"^\"?(@mistralai/mistralai(?:-azure|-gcp)?)@[^\n]*:[ \t]*\n[ \t]+version:?[ \t]+\"?([0-9][^\"\s]*)\"?", re.M
)
# Pipfile: `mistralai = "==2.4.6"`, `mistralai = "*"` or `mistralai = {version = "==2.4.6", ...}`.
PIPFILE_DEP = re.compile(
    r"^\s*[\"']?(mistralai)[\"']?\s*=\s*(?:\{[^}]*?\bversion\s*=\s*)?[\"']\s*"
    r"(==|>=|<=|~=|>|<|!=)?\s*([0-9][0-9A-Za-z.\-+]*)?"
)
PNPM_ENTRY = re.compile(r"^\s+/?'?(@mistralai/mistralai(?:-azure|-gcp)?)[@/]([0-9][0-9A-Za-z.\-+]*)", re.M)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def manifest_kind(name: str) -> str | None:
    if name in LOCKFILES:
        return "lockfile"
    if name == "package.json":
        return "manifest"
    if name.startswith("requirements") and name.endswith((".txt", ".in")):
        return "manifest"
    if name in ("pyproject.toml", "setup.cfg", "Pipfile"):
        return "manifest"
    return None


def iter_files(root: Path) -> tuple[list[Path], bool]:
    files: list[Path] = []
    complete = True
    for current, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for name in sorted(names):
            path = Path(current) / name
            if path.is_symlink() or name.startswith(".env"):
                continue
            suffix = path.suffix.lower()
            if suffix in CODE_SUFFIXES or suffix in CONFIG_SUFFIXES or manifest_kind(name):
                files.append(path)
                if len(files) >= MAX_FILES:
                    return files, False
    return files, complete


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def pins_from(name: str, text: str) -> list[dict[str, Any]]:
    """SDK pins in one manifest or lockfile: package, operator, version, line, hash-locked."""
    pins: list[dict[str, Any]] = []
    kind = manifest_kind(name)
    lines = text.splitlines()
    if name.startswith("requirements") or name == "setup.cfg":
        for number, line in logical_lines(lines):
            match = REQ_PIN.match(line.split("#", 1)[0])
            if match and match.group(1):
                pins.append(_pin(match.group(1), match.group(2), match.group(3), number, kind, "--hash=" in line))
    elif name == "Pipfile":
        for number, line in enumerate(lines, 1):
            match = PIPFILE_DEP.match(line.split("#", 1)[0])
            if match:
                pins.append(_pin(match.group(1), match.group(2), match.group(3), number, kind, False))
    elif name == "pyproject.toml":
        for number, line in enumerate(lines, 1):
            for match in TOML_DEP.finditer(line):
                pins.append(_pin(match.group(1), match.group(2), match.group(3), number, kind, False))
    elif name in ("uv.lock", "poetry.lock"):
        for match in LOCK_TOML_BLOCK.finditer(text):
            if match.group(1) in PACKAGES:
                number = text.count("\n", 0, match.start()) + 1
                end = text.find("[[package]]", match.end())
                block = text[match.end() : end if end != -1 else len(text)]
                pins.append(_pin(match.group(1), "==", match.group(2), number, kind, "hash" in block))
    elif name == "Pipfile.lock":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        for section in ("default", "develop"):
            entry = (data.get(section) or {}).get("mistralai") if isinstance(data, dict) else None
            if isinstance(entry, dict) and isinstance(entry.get("version"), str):
                version = entry["version"].lstrip("=")
                pins.append(_pin("mistralai", "==", version, None, kind, bool(entry.get("hashes"))))
    elif name == "package-lock.json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        packages = data.get("packages") if isinstance(data, dict) else None
        if isinstance(packages, dict):
            for key, entry in packages.items():
                for package in PACKAGES[1:]:
                    if key.endswith("node_modules/" + package) and isinstance(entry, dict):
                        line = _line_of(lines, '"' + key + '"')
                        pins.append(_pin(package, "==", entry.get("version"), line, kind, bool(entry.get("integrity"))))
        dependencies = data.get("dependencies") if isinstance(data, dict) else None
        if not isinstance(packages, dict) and isinstance(dependencies, dict):
            for package in PACKAGES[1:]:
                entry = dependencies.get(package)
                if isinstance(entry, dict):
                    pins.append(
                        _pin(package, "==", entry.get("version"), _line_of(lines, '"' + package + '"'), kind, True)
                    )
    elif name == "package.json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        for section in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            deps = data.get(section) if isinstance(data, dict) else None
            if isinstance(deps, dict):
                for package in PACKAGES[1:]:
                    spec = deps.get(package)
                    if isinstance(spec, str):
                        exact = re.fullmatch(r"=?\s*([0-9][0-9A-Za-z.\-+]*)", spec.strip())
                        operator, version = ("==", exact.group(1)) if exact else ("range", spec.strip())
                        pins.append(_pin(package, operator, version, _line_of(lines, '"' + package + '"'), kind, False))
    elif name == "yarn.lock":
        for match in YARN_ENTRY.finditer(text):
            end = text.find("\n\n", match.end())
            following = text[match.end() : end if end != -1 else len(text)]
            pins.append(
                _pin(
                    match.group(1),
                    "==",
                    match.group(2),
                    text.count("\n", 0, match.start()) + 1,
                    kind,
                    "integrity" in following or "checksum:" in following,
                )
            )
    elif name == "pnpm-lock.yaml":
        seen: set[tuple[str, str]] = set()
        for match in PNPM_ENTRY.finditer(text):
            key = (match.group(1), match.group(2))
            if key not in seen:
                seen.add(key)
                following = text[match.end() : match.end() + 400]
                pins.append(
                    _pin(key[0], "==", key[1], text.count("\n", 0, match.start()) + 1, kind, "integrity" in following)
                )
    return pins


def logical_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Join backslash-continued lines (pip-compile and uv export put --hash on them).

    Each logical line keeps the number of its first physical line.
    """
    joined: list[tuple[int, str]] = []
    start, parts = 0, []
    for number, line in enumerate(lines, 1):
        if not parts:
            start = number
        stripped = line.rstrip()
        if stripped.endswith("\\"):
            parts.append(stripped[:-1])
            continue
        parts.append(line)
        joined.append((start, " ".join(parts)))
        parts = []
    if parts:
        joined.append((start, " ".join(parts)))
    return joined


def _pin(
    package: str, operator: str | None, version: Any, line: int | None, kind: str | None, hashed: bool
) -> dict[str, Any]:
    version = str(version) if isinstance(version, str) and version else None
    return {
        "package": package,
        "operator": operator or ("unpinned" if version is None else "=="),
        "version": version,
        "line": line,
        "source_kind": kind,
        "hash_locked": hashed,
    }


def _line_of(lines: list[str], needle: str) -> int | None:
    for number, line in enumerate(lines, 1):
        if needle in line:
            return number
    return None


def scan_text(rel: str, suffix: str, text: str) -> tuple[list[dict[str, Any]], bool]:
    """Usages in one code or config file, plus whether it is an OpenAI client pointed at Mistral."""
    usages: list[dict[str, Any]] = []
    openai_compat = bool(MISTRAL_BASE_URL.search(text)) and bool(OPENAI_CLIENT.search(text))
    model_pattern = MODEL_IN_QUOTES if suffix in CODE_SUFFIXES else MODEL_BARE
    for number, line in enumerate(text.splitlines(), 1):
        for match in model_pattern.finditer(line):
            usages.append({"file": rel, "line": number, "kind": "model_id", "value": match.group(1)})
        if suffix not in CODE_SUFFIXES:
            continue
        for kind, pattern, suffixes in CODE_PATTERNS:
            if suffix not in suffixes:
                continue
            match = pattern.search(line)
            if match:
                value = match.group(1) if match.groups() else match.group(0).strip()
                usages.append({"file": rel, "line": number, "kind": kind, "value": _short(value)})
    if openai_compat:
        for usage in usages:
            usage["via"] = "openai-compatible client with a Mistral base URL"
    return usages, openai_compat


def _short(value: str) -> str:
    value = re.sub(r"\s+", " ", value)
    return value[:60]


def scan(root: Path) -> dict[str, Any]:
    files, complete = iter_files(root)
    usages: list[dict[str, Any]] = []
    pins: list[dict[str, Any]] = []
    openai_files: list[str] = []
    unreadable: list[str] = []
    for path in files:
        rel = path.relative_to(root).as_posix()
        text = read_text(path)
        if text is None:
            unreadable.append(rel)
            continue
        if manifest_kind(path.name):
            for pin in pins_from(path.name, text):
                pins.append({"file": rel, **pin})
            if path.name in LOCKFILES:
                continue
        suffix = path.suffix.lower()
        if suffix in CODE_SUFFIXES or suffix in CONFIG_SUFFIXES:
            found, compat = scan_text(rel, suffix, text)
            usages.extend(found)
            if compat:
                openai_files.append(rel)
    return {
        "schema_version": SCHEMA_VERSION,
        "receipt_kind": "mistral-drift-usages",
        "context": {
            "scanned_at": utc_now(),
            "repo_name": root.resolve().name,
            "files_scanned": len(files) - len(unreadable),
            "files_unreadable_or_oversized": len(unreadable),
            "collection_complete": complete and not unreadable,
            "max_files": MAX_FILES,
            "skipped_directories": sorted(SKIP_DIRS),
            "env_files_read": False,
        },
        "usages": usages,
        "sdk_pins": pins,
        "openai_compatible_files": openai_files,
        "unreadable_files": unreadable,
    }


def write_private(path: Path, data: str, force: bool) -> None:
    if path.exists() or path.is_symlink():
        if not force:
            raise FileExistsError(str(path))
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only Mistral drift usage scan.")
    parser.add_argument("--repo", required=True, help="application repository root (read only)")
    parser.add_argument("--out", required=True, help="usage JSON to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    args = parser.parse_args(argv)
    root = Path(args.repo)
    if not root.is_dir():
        print(json.dumps({"error": "repo_not_found", "hint": "give an existing directory"}))
        return 2
    result = scan(root)
    try:
        write_private(Path(args.out), json.dumps(result, indent=2, sort_keys=True) + "\n", args.force)
    except FileExistsError:
        print(json.dumps({"error": "output_exists", "hint": "choose a new --out path or pass --force"}))
        return 2
    kinds: dict[str, int] = {}
    for usage in result["usages"]:
        kinds[usage["kind"]] = kinds.get(usage["kind"], 0) + 1
    summary = {
        "status": "scanned",
        "out": args.out,
        "files_scanned": result["context"]["files_scanned"],
        "collection_complete": result["context"]["collection_complete"],
        "usages_by_kind": dict(sorted(kinds.items())),
        "sdk_pins": len(result["sdk_pins"]),
        "openai_compatible_files": len(result["openai_compatible_files"]),
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
