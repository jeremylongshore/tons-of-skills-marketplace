#!/usr/bin/env python3
"""Build an allowlist-only support bundle from a triage receipt, for Mistral support or a ticket.

The bundle is built field by field from an allowlist; nothing is copied through wholesale:

- window, API host, the key's probe state (never the key);
- the status snapshot time and the IDs, times and components of overlapping incidents;
- per error class: HTTP status/code pairs, count, first occurrence;
- up to ``--samples`` records per class with only time, HTTP status, ``code``, ``type``, model ID,
  request ID and rate-limit headers.

No prompt, completion, message, header other than rate-limit headers, or key is ever included.
As a final guard every string is passed through the client's redactor; anything it would change
is replaced with ``[REDACTED]`` and counted in ``redactions_applied``. No network calls.
Writes JSON to ``--out`` (mode 0600, never overwritten without ``--force``) or stdout.
Exit 0 ok, 2 on a bad receipt or an existing output.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mistral_api as api  # noqa: E402
from capture_triage import write_private  # noqa: E402
from classify_errors import ReceiptError, classify, classify_record, load_receipt, utc  # noqa: E402

SAMPLE_FIELDS = ("ts", "status", "code", "type", "model", "request_id")


def guard(value: Any, counter: list[int]) -> Any:
    """Return ``value`` with any string the redactor would alter replaced by [REDACTED]."""
    if isinstance(value, str):
        if api.redact(value) != value:
            counter[0] += 1
            return "[REDACTED]"
        return value
    if isinstance(value, list):
        return [guard(v, counter) for v in value]
    if isinstance(value, dict):
        return {guard(k, counter) if isinstance(k, str) else k: guard(v, counter) for k, v in value.items()}
    return value


def build_bundle(receipt: dict[str, Any], samples: int = 5) -> dict[str, Any]:
    probe = receipt.get("probe") or {}
    standard = probe.get("standard") or {}
    status = receipt.get("status") or {}
    summary = classify(receipt)
    picked: dict[str, list[dict[str, Any]]] = {}
    for record in sorted(receipt["records"], key=lambda r: utc(r["ts"])):
        name = classify_record(record)["class"]
        if name == "ok" or len(picked.setdefault(name, [])) >= samples:
            continue
        sample = {field: record.get(field) for field in SAMPLE_FIELDS}
        sample["rate_limit_headers"] = dict(record.get("rate_limit_headers") or {})
        picked[name].append(sample)
    bundle = {
        "bundle_kind": "mistral-support-bundle",
        "schema_version": 1,
        "synthetic": bool(receipt.get("synthetic")),
        "contains": "allowlisted fields only: no prompts, completions, error messages or keys",
        "window": dict(receipt["window"]),
        "api_host": (receipt.get("capture") or {}).get("base_host"),
        "key_state": standard.get("state"),
        "probe_rate_limit_headers": (standard.get("rate_limit") or {}).get("state"),
        "status": {
            "read": bool(status.get("read")),
            "page_updated_at": status.get("page_updated_at"),
            "incidents": [
                {k: inc.get(k) for k in ("id", "started_at", "resolved_at", "components", "affected_statuses")}
                for inc in status.get("incidents") or []
            ],
        },
        "totals": {"records": summary["records"], "ok": summary["ok"], "errors": summary["errors"]},
        "classes": [
            {k: c[k] for k in ("class", "http_codes", "count", "first_at", "confirmed")} for c in summary["classes"]
        ],
        "samples": {k: v for k, v in sorted(picked.items()) if v},
    }
    counter = [0]
    clean = guard(bundle, counter)
    clean["redactions_applied"] = counter[0]
    return clean


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt", help="receipt JSON written by capture_triage.py")
    parser.add_argument("--samples", type=int, default=5, help="records kept per error class (0 to 50, default 5)")
    parser.add_argument("--out", help="bundle path (mode 0600); stdout when omitted")
    parser.add_argument("--force", action="store_true", help="replace an existing bundle")
    args = parser.parse_args(argv)
    if not 0 <= args.samples <= 50:
        print(json.dumps({"error": "samples-out-of-range"}), file=sys.stderr)
        return 2
    try:
        receipt = load_receipt(args.receipt)
    except ReceiptError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    text = json.dumps(build_bundle(receipt, args.samples), indent=2, sort_keys=True) + "\n"
    if not args.out:
        sys.stdout.write(text)
        return 0
    try:
        write_private(Path(args.out), text, args.force)
    except api.MistralApiError as exc:
        return api.emit_error(exc)
    print(json.dumps({"status": "bundle-written", "out": args.out}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
