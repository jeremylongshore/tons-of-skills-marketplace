#!/usr/bin/env python3
"""Check or regenerate the copies of shared/granola_api.py bundled in each operator skill.

Each installed skill must work without the rest of the pack, so it carries a physical copy at
``skills/<name>/scripts/granola_api.py``. Check mode is the default and never writes; it exits 1
when any copy is missing or differs. ``--write`` regenerates every copy and creates the skill's
``scripts/`` folder if it does not exist yet (nothing else is created).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[1]
CANONICAL = PACK_ROOT / "shared" / "granola_api.py"
SKILLS = (
    "granola-commitment-ledger",
    "granola-crm-sync-auditor",
    "granola-workspace-exposure-auditor",
    "granola-consent-readiness",
    "granola-retention-desk",
)


def targets(pack_root: Path = PACK_ROOT) -> list[Path]:
    return [pack_root / "skills" / name / "scripts" / "granola_api.py" for name in SKILLS]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="report stale copies without writing (default)")
    mode.add_argument("--write", action="store_true", help="regenerate every bundled copy")
    parser.add_argument("--pack-root", type=Path, default=PACK_ROOT, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    source = (args.pack_root / "shared" / "granola_api.py").read_bytes()
    stale = []
    for target in targets(args.pack_root):
        if target.exists() and target.read_bytes() == source:
            continue
        if args.write:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source)
            print(f"wrote {target.relative_to(args.pack_root)}")
        else:
            stale.append(str(target.relative_to(args.pack_root)))
    if stale:
        print("stale bundled copies: " + ", ".join(stale) + " (run with --write)", file=sys.stderr)
        return 1
    if not args.write:
        print(f"granola_api.py in sync across {len(SKILLS)} skills")
    return 0


if __name__ == "__main__":
    sys.exit(main())
