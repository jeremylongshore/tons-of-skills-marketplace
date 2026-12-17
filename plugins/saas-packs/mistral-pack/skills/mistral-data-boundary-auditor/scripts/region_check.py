#!/usr/bin/env python3
"""Check which region each Mistral call path uses against the reviewer's required region.

``api.mistral.ai`` is the global host: it gives no guarantee where inference runs.
``api.eu.mistral.ai`` and ``api.us.mistral.ai`` are the regional hosts. A required region of
``eu`` or ``us`` is met only by that regional host. The check also flags model IDs documented as
not working on the host in use (for example ``mistral-ocr-4`` on the US host).

Input: the JSON from ``scan_endpoints.py`` and the requirements file. Read-only and offline.
Exit codes: 0 written; 2 error (fixed code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import boundary_tables as tables  # noqa: E402
from classify_zdr import InputError, check_requirements, check_scan, load_json  # noqa: E402


def region_of(host: str | None) -> str:
    if host is None:
        return "unknown"
    return tables.HOST_REGION.get(host, "unknown")


def check(scan: dict[str, Any], requirements: dict[str, Any]) -> dict[str, Any]:
    required = requirements.get("required_region")
    rows = []
    for call in scan["call_paths"]:
        region = region_of(call.get("host"))
        if required is None:
            met = None
        elif required == "global":
            met = region != "unknown"
        else:
            met = region == required
        unavailable = tables.REGION_UNAVAILABLE.get(region, {}).get(call.get("model") or "")
        rows.append(
            {
                "file": call.get("file"),
                "line": call.get("line"),
                "surface": call.get("surface"),
                "host": call.get("host"),
                "host_source": call.get("host_source"),
                "region": region,
                "required_region": required,
                "requirement_met": met,
                "model_unavailable_in_region": unavailable,
            }
        )
    observed = sorted({row["host"] or "unknown" for row in rows})
    return {
        "required_region": required,
        "observed_hosts": observed,
        "rows": rows,
        "requirement_not_met": sum(1 for row in rows if row["requirement_met"] is False),
        "region_unknown": sum(1 for row in rows if row["region"] == "unknown"),
        "model_unavailable_in_region": sum(1 for row in rows if row["model_unavailable_in_region"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scan", help="JSON written by scan_endpoints.py")
    parser.add_argument("--requirements", help="reviewer requirements JSON with required_region")
    args = parser.parse_args(argv)
    try:
        scan = check_scan(load_json(args.scan, "invalid_scan"))
        requirements = check_requirements(load_json(args.requirements, "invalid_requirements"))
    except InputError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    print(json.dumps(check(scan, requirements), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
