#!/usr/bin/env python3
"""Check or regenerate the copies of shared/mistral_api.py bundled in each operator skill.

Each installed skill must work without the rest of the pack, so it carries a physical copy at
``skills/<name>/scripts/mistral_api.py``. Check mode is the default and never writes; it exits 1
when any copy is missing or differs. ``--write`` regenerates every copy.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
CANONICAL = PACK_ROOT / "shared" / "mistral_api.py"
SKILLS = (
    "mistral-batch-file-reconciler",
    "mistral-data-boundary-auditor",
    "mistral-failure-triage",
    "mistral-model-sdk-drift-auditor",
    "mistral-spend-forensics",
)


def targets() -> list[Path]:
    return [PACK_ROOT / "skills" / name / "scripts" / "mistral_api.py" for name in SKILLS]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="report stale copies without writing (default)")
    mode.add_argument("--write", action="store_true", help="regenerate every bundled copy")
    args = parser.parse_args(argv)
    source = CANONICAL.read_bytes()
    stale = []
    for target in targets():
        if target.exists() and target.read_bytes() == source:
            continue
        if args.write:
            if not target.parent.parent.is_dir():
                print(f"skill folder missing: {target.parent.parent.relative_to(PACK_ROOT)}", file=sys.stderr)
                return 1
            target.parent.mkdir(exist_ok=True)
            target.write_bytes(source)
            print(f"wrote {target.relative_to(PACK_ROOT)}")
        else:
            stale.append(str(target.relative_to(PACK_ROOT)))
    if stale:
        print("stale bundled copies: " + ", ".join(stale) + " (run with --write)", file=sys.stderr)
        return 1
    if not args.write:
        print(f"mistral_api.py in sync across {len(SKILLS)} skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
