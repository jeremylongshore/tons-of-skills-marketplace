#!/usr/bin/env python3
"""Check or regenerate the copies of shared/langfuse_api.py bundled in each skill.

Each installed skill must work without the rest of the pack, so it carries a physical copy at
``skills/<name>/scripts/langfuse_api.py``. Check mode is the default and never writes; it exits 1
when any copy is missing or differs. ``--write`` regenerates every copy.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
CANONICAL = PACK_ROOT / "shared" / "langfuse_api.py"
SKILLS = (
    "langfuse-cost-forensics",
    "langfuse-data-boundary-auditor",
    "langfuse-experiment-guardian",
    "langfuse-prompt-release-guardian",
    "langfuse-trace-ingestion-medic",
)


def targets() -> list[Path]:
    return [PACK_ROOT / "skills" / name / "scripts" / "langfuse_api.py" for name in SKILLS]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate every bundled copy")
    args = parser.parse_args(argv)
    source = CANONICAL.read_bytes()
    stale = []
    for target in targets():
        if target.exists() and target.read_bytes() == source:
            continue
        if args.write:
            target.write_bytes(source)
            print(f"wrote {target.relative_to(PACK_ROOT)}")
        else:
            stale.append(str(target.relative_to(PACK_ROOT)))
    if stale:
        print("stale bundled copies: " + ", ".join(stale) + " (run with --write)", file=sys.stderr)
        return 1
    if not args.write:
        print(f"langfuse_api.py in sync across {len(SKILLS)} skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
