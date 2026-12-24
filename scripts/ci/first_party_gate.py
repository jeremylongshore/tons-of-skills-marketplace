#!/usr/bin/env python3
"""Block on first-party validation errors; report mirror errors without blocking.

Two validators grade the whole plugin corpus, including external mirrors
(directories that carry a ``.source.json``). A mirror is owned upstream and is
never edited in this repository, so an error inside one cannot be fixed by any
pull request here. Running those validators as blocking gates would fail every
pull request on state nobody in the repository can change; running them with
``|| true`` hides first-party regressions as well.

This gate runs the validator unchanged, attributes every reported error to a
file, and classifies each file by ownership:

* first-party error  -> exit 1 (blocking)
* mirror error       -> printed as advisory, exit 0

It fails closed. If the validator's own error total cannot be reconciled with
the errors this gate attributed to files, or a reported path is outside the
repository, or the validator exits with an unexpected status, the gate exits 2
rather than guess.

Ownership rule: the same one the validator's own ratchets use. A file is
mirror-owned when a directory between it and the repository root contains
``.source.json``. ``validate:mirror-file-ownership`` separately fails a change
that drops a ``.source.json`` next to files the sync engine does not own, so
the marker cannot be used to reclassify first-party work.

Usage:
    python3 scripts/ci/first_party_gate.py agents
    python3 scripts/ci/first_party_gate.py cli
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]

EXIT_OK = 0
EXIT_FIRST_PARTY = 1
EXIT_UNRECONCILED = 2

AGENTS_COMMAND = [sys.executable, "scripts/validate-skills-schema.py", "--agents-only"]
CLI_COMMAND = ["node", "packages/cli/dist/index.js", "validate", "--strict", "--json"]

# `❌ plugins/x/agents/a.md (agent):` or `... (plugin.json):`, optionally followed by
# ` FATAL - <reason>` on the same line. Summary lines such as `❌ With errors: 31`
# carry no `(kind):` suffix and do not match.
_HEADER = re.compile(r"^(?:❌|⚠️|✅)\s+(?P<path>\S.*?) \((?P<kind>[A-Za-z.-]+)\):(?P<tail>.*)$")
_ERROR_LINE = re.compile(r"^\s+ERROR:")
_TOTAL = re.compile(r"Validation FAILED with (\d+) errors?\b")


class GateError(Exception):
    """The gate cannot classify the validator's findings; fail closed."""


@dataclass(frozen=True)
class Verdict:
    first_party: Dict[str, int]
    mirror: Dict[str, int]

    @property
    def first_party_total(self) -> int:
        return sum(self.first_party.values())

    @property
    def mirror_total(self) -> int:
        return sum(self.mirror.values())


def repo_relative(path: str, root: Path) -> str:
    """Return ``path`` relative to ``root``; reject anything outside it."""
    candidate = Path(path)
    resolved = (candidate if candidate.is_absolute() else root / candidate).resolve()
    root = root.resolve()
    if resolved != root and root not in resolved.parents:
        raise GateError(f"validator reported a path outside the repository: {path}")
    return resolved.relative_to(root).as_posix()


def is_mirror(rel: str, root: Path) -> bool:
    """True when a directory between ``rel`` and the repository root has ``.source.json``."""
    root = root.resolve()
    probe = (root / rel).parent
    while True:
        if (probe / ".source.json").is_file():
            return True
        if probe == root:
            return False
        if root not in probe.parents:
            raise GateError(f"path escaped the repository while classifying: {rel}")
        probe = probe.parent


def classify(errors_by_file: Dict[str, int], root: Path) -> Verdict:
    first_party: Dict[str, int] = {}
    mirror: Dict[str, int] = {}
    for rel, count in sorted(errors_by_file.items()):
        if count < 1:
            raise GateError(f"non-positive error count for {rel}")
        if not (root / rel).is_file():
            raise GateError(f"validator reported an error for a file that does not exist: {rel}")
        (mirror if is_mirror(rel, root) else first_party)[rel] = count
    return Verdict(first_party=first_party, mirror=mirror)


def parse_agents_output(text: str, returncode: int, root: Path) -> Dict[str, int]:
    """Attribute every error in ``validate-skills-schema.py --agents-only`` output to a file."""
    if returncode not in (0, 1):
        raise GateError(f"agent validator exited {returncode}; expected 0 or 1")
    errors: Counter = Counter()
    current = None
    for line in text.splitlines():
        header = _HEADER.match(line)
        if header:
            current = repo_relative(header.group("path"), root)
            if header.group("tail").strip().startswith("FATAL"):
                errors[current] += 1
            continue
        if _ERROR_LINE.match(line):
            if current is None:
                raise GateError("error line appeared before any file header")
            errors[current] += 1
    totals = _TOTAL.findall(text)
    attributed = sum(errors.values())
    if returncode == 0:
        if totals or attributed:
            raise GateError("agent validator exited 0 but reported errors")
        return {}
    if len(totals) != 1:
        raise GateError("agent validator failed without exactly one error total line")
    reported = int(totals[0])
    if reported != attributed:
        raise GateError(f"agent validator reported {reported} errors but {attributed} could be attributed to files")
    if attributed == 0:
        raise GateError("agent validator exited 1 with no attributable error")
    return dict(errors)


def parse_cli_output(text: str, returncode: int, root: Path) -> Dict[str, int]:
    """Attribute every error in ``ccpi validate --strict --json`` output to a file."""
    if returncode not in (0, 1):
        raise GateError(f"ccpi validate exited {returncode}; expected 0 or 1")
    try:
        report = json.loads(text)
    except json.JSONDecodeError as error:
        raise GateError(f"ccpi validate did not print JSON: {error}") from error
    try:
        skills = report["skills"]
        frontmatter = report["frontmatter"]
        skill_results = skills["results"]
        frontmatter_results = frontmatter["results"]
        skills_with_errors = skills["withErrors"]
        frontmatter_errors = frontmatter["errors"]
        has_errors = report["hasErrors"]
    except (KeyError, TypeError) as error:
        raise GateError(f"ccpi validate JSON is missing an expected field: {error}") from error

    errors: Counter = Counter()

    def record(results: Iterable[dict], failing: Callable[[dict], int], expected: int, label: str) -> None:
        files = 0
        for result in results:
            count = failing(result)
            if count:
                files += 1
                errors[repo_relative(result["file"], root)] += count
        if files != expected:
            raise GateError(f"ccpi validate counted {expected} failing {label} files but {files} were listed")

    # Same predicates as packages/cli/src/lib/validator: a skill fails on `fatal`
    # or any error; under --strict a frontmatter file fails on `error` or any error.
    record(
        skill_results,
        lambda r: len(r.get("errors") or []) + (1 if r.get("fatal") else 0),
        skills_with_errors,
        "skill",
    )
    record(
        frontmatter_results,
        lambda r: len(r.get("errors") or []) + (1 if r.get("error") else 0),
        frontmatter_errors,
        "frontmatter",
    )
    if bool(errors) != bool(has_errors) or bool(has_errors) != (returncode == 1):
        raise GateError("ccpi validate exit status, hasErrors and listed errors disagree")
    return dict(errors)


def mirror_root(rel: str, root: Path) -> str:
    probe = (root / rel).parent
    while probe != root:
        if (probe / ".source.json").is_file():
            return probe.relative_to(root).as_posix()
        probe = probe.parent
    return rel


def render(label: str, verdict: Verdict, root: Path) -> str:
    lines = [
        "",
        f"first-party gate ({label})",
        f"  first-party: {verdict.first_party_total} error(s) in {len(verdict.first_party)} file(s)  [blocking]",
        f"  mirrors:     {verdict.mirror_total} error(s) in {len(verdict.mirror)} file(s)  [advisory, fixed upstream]",
    ]
    if verdict.mirror:
        by_mirror: Counter = Counter()
        for rel, count in verdict.mirror.items():
            by_mirror[mirror_root(rel, root.resolve())] += count
        lines.append("  mirror findings by source:")
        lines.extend(f"    {count:>4}  {name}" for name, count in sorted(by_mirror.items()))
    if verdict.first_party:
        lines.append("  first-party files with errors:")
        lines.extend(f"    {count:>4}  {rel}" for rel, count in verdict.first_party.items())
        lines.append("  RESULT: FAILED. Fix the first-party errors above.")
    else:
        lines.append("  RESULT: PASSED. No first-party errors.")
    return "\n".join(lines)


Runner = Callable[[List[str], Path], Tuple[int, str, str]]


def _run(command: List[str], root: Path) -> Tuple[int, str, str]:
    completed = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    return completed.returncode, completed.stdout, completed.stderr


def gate(kind: str, root: Path = REPO_ROOT, runner: Runner = _run) -> int:
    command, parser, passthrough = {
        "agents": (AGENTS_COMMAND, parse_agents_output, True),
        "cli": (CLI_COMMAND, parse_cli_output, False),
    }[kind]
    try:
        returncode, stdout, stderr = runner(command, root)
    except OSError as error:
        print(f"first-party gate ({kind}): could not run {' '.join(command)}: {error}", file=sys.stderr)
        return EXIT_UNRECONCILED
    if passthrough:
        # The agent validator's report is the human-readable record; keep it in the log.
        sys.stdout.write(stdout)
    if stderr:
        sys.stderr.write(stderr)
    try:
        errors = parser(stdout, returncode, root)
        verdict = classify(errors, root)
    except GateError as error:
        print(f"\nfirst-party gate ({kind}): UNRECONCILED, failing closed: {error}", file=sys.stderr)
        return EXIT_UNRECONCILED
    print(render(kind, verdict, root))
    if not passthrough:
        for rel, count in {**verdict.mirror, **verdict.first_party}.items():
            owner = "mirror" if rel in verdict.mirror else "first-party"
            print(f"    [{owner}] {rel}: {count} error(s)")
    return EXIT_FIRST_PARTY if verdict.first_party else EXIT_OK


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("kind", choices=("agents", "cli"))
    args = parser.parse_args(argv)
    return gate(args.kind)


if __name__ == "__main__":
    sys.exit(main())
