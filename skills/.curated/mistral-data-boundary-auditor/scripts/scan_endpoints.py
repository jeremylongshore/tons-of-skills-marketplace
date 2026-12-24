#!/usr/bin/env python3
"""Find every code path in a repository that sends data to Mistral, without running it.

Read-only: walks the tree, reads text files, and prints JSON. For each call site it records the
repository-relative file, the line number, the Mistral surface (chat, responses, FIM, embeddings,
OCR, audio, moderation, classification, agents, conversations, libraries, batch, file upload,
Observability tracing), the model ID literal nearest the call, and the base host the call uses.

Source text is untrusted data: no line text, comment or string other than a model-ID-shaped
literal or an allowlisted host ever reaches the output, so instructions or key-shaped strings in
the code cannot leak or be followed.

Exit codes: 0 scan written; 2 error (fixed code on stdout).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
CONFIG_SUFFIXES = {".json", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".env", ".example"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".tox", ".mypy_cache"}
MAX_FILE_BYTES = 1024 * 1024
MAX_FILES = 20000
MODEL_WINDOW_LINES = 6

# Surface -> patterns. Python SDK, TypeScript SDK and raw REST paths. The OpenAI-compatible
# patterns count only in a file that also names a Mistral host.
SURFACE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (surface, re.compile(pattern))
    for surface, pattern in (
        ("chat", r"\.chat\.(?:complete|stream)(?:_async)?\s*\(|/v1/chat/completions\b"),
        ("responses", r"/v1/responses\b"),
        ("fim", r"\.fim\.(?:complete|stream)(?:_async)?\s*\(|/v1/fim/completions\b"),
        ("embeddings", r"\.embeddings\.create(?:_async)?\s*\(|/v1/embeddings\b"),
        ("ocr", r"\.ocr\.process(?:_async)?\s*\(|/v1/ocr\b"),
        ("audio_transcription", r"\.audio\.transcriptions\.\w+\s*\(|/v1/audio/transcriptions\b"),
        ("audio_speech", r"\.audio\.speech\.\w+\s*\(|/v1/audio/speech\b"),
        ("moderation", r"\.classifiers\.moderate(?:_chat)?(?:_async)?\s*\(|/v1/(?:chat/)?moderations\b"),
        ("classification", r"\.classifiers\.classify(?:_chat)?(?:_async)?\s*\(|/v1/(?:chat/)?classifications\b"),
        ("agents", r"\.beta\.agents\.\w+\s*\(|\.agents\.(?:complete|stream)(?:_async)?\s*\(|/v1/agents\b"),
        ("conversations", r"\.beta\.conversations\.\w+\s*\(|/v1/conversations\b"),
        ("libraries", r"\.beta\.libraries\.\w+(?:\.\w+)*\s*\(|/v1/libraries\b"),
        ("batch", r"\.batch\.jobs\.create(?:_async)?\s*\(|/v1/batch/jobs\b"),
        ("files_upload", r"\.files\.upload(?:_async)?\s*\("),
        # Heuristic: the Studio Observability client surface is not in the research read.
        ("observability", r"(?i)\bmistral[_-]?observability\b|\.observability(?:\.\w+)+\s*\("),
    )
)
OPENAI_COMPAT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("chat", re.compile(r"\.chat\.completions\.create\s*\(")),
    ("responses", re.compile(r"\.responses\.(?:create|input_tokens\.\w+)\s*\(")),
    ("embeddings", re.compile(r"\.embeddings\.create\s*\(")),
)
# A REST path given as a batch job's ``endpoint`` argument (Python keyword ``endpoint=`` or a
# TypeScript/JSON ``endpoint:`` key) inside a batch job create call is not itself a call. Only that
# shape is dropped: ``endpoint = "/v1/ocr"`` assigned before an httpx/requests call is a real call.
ENDPOINT_ARGUMENT_RE = re.compile(r"(?:\bendpoint=|\bendpoint[\"']?\s*:)\s*[\"'`]")
BATCH_CREATE_RE = re.compile(r"\.batch\.jobs\.create(?:_async)?\s*\(|/v1/batch/jobs\b")
BATCH_WINDOW_LINES = 8
REST_PATH_RE = re.compile(r"^/v1/")
MODEL_RE = re.compile(
    r"[\"']((?:mistral|codestral|ministral|pixtral|magistral|devstral|voxtral|open-mi[sx]tral)-[a-z0-9][a-z0-9.\-]{0,60})[\"']"
)
HOST_RE = re.compile(r"\b(api(?:\.eu|\.us)?\.mistral\.ai)\b")
SERVER_RE = re.compile(r"\bserver\s*[=:]\s*[\"'](eu|us)[\"']")


class ScanError(Exception):
    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint


def iter_files(root: Path) -> tuple[list[Path], bool]:
    """Sorted text files to read, and whether the file cap left the walk complete."""
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            path = Path(dirpath) / name
            if path.is_symlink():
                continue
            if path.suffix.lower() in CODE_SUFFIXES | CONFIG_SUFFIXES or name.startswith(".env"):
                found.append(path)
                if len(found) > MAX_FILES:
                    return sorted(found[:MAX_FILES]), False
    return sorted(found), True


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def hosts_in(text: str) -> set[str]:
    hosts = set(HOST_RE.findall(text))
    for region in SERVER_RE.findall(text):
        hosts.add(f"api.{region}.mistral.ai")
    return hosts


def model_near(lines: list[str], index: int, stop: int) -> str | None:
    """First model-ID literal from the call line up to MODEL_WINDOW_LINES on, before the next call."""
    end = min(len(lines), index + MODEL_WINDOW_LINES + 1, stop)
    for line in lines[index:end]:
        match = MODEL_RE.search(line)
        if match:
            return match.group(1)
    return None


def scan_file(rel: str, text: str) -> tuple[list[dict[str, Any]], set[str]]:
    lines = text.splitlines()
    file_hosts = hosts_in(text)
    patterns = list(SURFACE_PATTERNS)
    if file_hosts:
        patterns += list(OPENAI_COMPAT_PATTERNS)
    hits: list[tuple[int, str]] = []
    for number, line in enumerate(lines):
        surfaces = []
        endpoint_argument = bool(ENDPOINT_ARGUMENT_RE.search(line)) and any(
            BATCH_CREATE_RE.search(prior) for prior in lines[max(0, number - BATCH_WINDOW_LINES) : number + 1]
        )
        for surface, pattern in patterns:
            match = pattern.search(line)
            if not match or surface in surfaces:
                continue
            if endpoint_argument and REST_PATH_RE.match(match.group(0)):
                continue
            surfaces.append(surface)
        for surface in surfaces:
            hits.append((number, surface))
    calls = []
    call_lines = sorted({n for n, _ in hits})
    for number, surface in hits:
        later = [n for n in call_lines if n > number]
        stop = later[0] if later else len(lines)
        calls.append({"file": rel, "line": number + 1, "surface": surface, "model": model_near(lines, number, stop)})
    return calls, file_hosts


def resolve_hosts(calls: list[dict[str, Any]], hosts_by_file: dict[str, set[str]]) -> None:
    """Attach the base host each call uses, and where that answer came from."""
    repo_hosts = sorted(set().union(*hosts_by_file.values())) if hosts_by_file else []
    for call in calls:
        own = sorted(hosts_by_file.get(call["file"], set()))
        if len(own) == 1:
            call["host"], call["host_source"] = own[0], "same_file"
        elif len(own) > 1:
            call["host"], call["host_source"] = None, "ambiguous_in_file"
        elif len(repo_hosts) == 1:
            call["host"], call["host_source"] = repo_hosts[0], "repository"
        elif not repo_hosts:
            call["host"], call["host_source"] = "api.mistral.ai", "sdk_default_no_host_configured"
        else:
            call["host"], call["host_source"] = None, "ambiguous_in_repository"


def scan(root: Path) -> dict[str, Any]:
    if not root.is_dir():
        raise ScanError("repo_not_found", str(root))
    files, complete = iter_files(root)
    calls: list[dict[str, Any]] = []
    hosts_by_file: dict[str, set[str]] = {}
    skipped = 0
    digest = hashlib.sha256()
    for path in files:
        text = read_text(path)
        if text is None:
            skipped += 1
            continue
        rel = path.relative_to(root).as_posix()
        digest.update(rel.encode("utf-8") + b"\0" + hashlib.sha256(text.encode("utf-8")).digest())
        found_hosts = hosts_in(text)
        if found_hosts:
            hosts_by_file[rel] = found_hosts
        if path.suffix.lower() in CODE_SUFFIXES:
            file_calls, _ = scan_file(rel, text)
            calls.extend(file_calls)
    resolve_hosts(calls, hosts_by_file)
    calls.sort(key=lambda c: (c["file"], c["line"], c["surface"]))
    return {
        "schema_version": 1,
        "scan_kind": "mistral-endpoint-scan",
        "files_read": len(files) - skipped,
        "files_skipped_unreadable_or_large": skipped,
        "scan_complete": complete and skipped == 0,
        "tree_sha256": digest.hexdigest(),
        "hosts_configured": {k: sorted(v) for k, v in sorted(hosts_by_file.items())},
        "call_paths": calls,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("repo", help="path to the application repository (read only)")
    parser.add_argument("--out", help="write the scan JSON here instead of stdout")
    args = parser.parse_args(argv)
    try:
        result = scan(Path(args.repo))
    except ScanError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(json.dumps({"call_paths": len(result["call_paths"]), "files_read": result["files_read"]}))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
