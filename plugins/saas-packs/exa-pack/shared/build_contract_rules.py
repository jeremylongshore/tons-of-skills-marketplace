#!/usr/bin/env python3
"""Maintainer tool: derive exa-contract-auditor's rule table from Exa's OpenAPI spec.

Needs PyYAML and a local copy of the spec; installed skills never run it. Field rules come from the
spec's ``x-exa-lifecycle`` markers. MANUAL_RULES holds the few facts the spec does not carry, each
with the page it came from.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

SPEC_URL = "https://exa.ai/docs/exa-spec.yaml"
DEPRECATIONS = "https://exa.ai/docs/reference/deprecations.md"
# Request schema -> (endpoint, path prefix inside the request body).
SCHEMAS = {
    "SearchRequest": ("/search", []),
    "ContentsOptions": ("/search", ["contents"]),
    "ContentsRequest": ("/contents", []),
    "FindSimilarRequest": ("/findSimilar", []),
}
IGNORED = re.compile(r"ignored by the API|currently ignored", re.I)


def _manual(endpoint, path, status, replacement, value=None):
    return {
        "endpoint": endpoint,
        "path": path,
        "value": value,
        "status": status,
        "replacement": replacement,
        "source": DEPRECATIONS,
    }


MANUAL_RULES = [
    _manual("/research", None, "removed", "/agent/runs, or /search with type deep"),
    _manual("/context", None, "deprecated", "/search with contents.highlights"),
    _manual("/search", "category", "removed", "remove it; the request returns HTTP 400", "tweet"),
    _manual("/search", "useAutoprompt", "ignored", "remove it"),
    _manual("response", "highlightScores", "removed", "results[].highlights"),
]


def _markers(node, keys, schemas=None, seen=()):
    if isinstance(node, dict):
        ref = str(node.get("$ref", "")).rsplit("/", 1)[-1]
        if schemas and ref in schemas and ref not in seen:
            yield from _markers(schemas[ref], keys, schemas, (*seen, ref))
        if node.get("x-exa-lifecycle") in {"deprecated", "legacy"}:
            yield keys, node
        for key, value in node.items():
            yield from _markers(value, [*keys, str(key)], schemas, seen)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _markers(value, [*keys, str(index)], schemas, seen)


def _field_path(keys):
    """Keep only names that follow a ``properties`` key; the rest is schema structure."""
    return [keys[i + 1] for i, key in enumerate(keys[:-1]) if key == "properties"]


def build(spec: dict) -> list[dict]:
    rules: dict[tuple, dict] = {}

    def add(rule):
        rules.setdefault((rule["endpoint"], rule["path"], rule["value"]), rule)

    for rule in MANUAL_RULES:
        add(dict(rule))
    for route, methods in spec["paths"].items():
        for method in methods.values():
            if isinstance(method, dict) and method.get("x-exa-lifecycle") == "deprecated":
                add(
                    {
                        "endpoint": route,
                        "path": None,
                        "value": None,
                        "status": "deprecated",
                        "replacement": "/search with a query describing the page" if route == "/findSimilar" else None,
                        "source": SPEC_URL,
                    }
                )
    schemas = spec["components"]["schemas"]
    contents = schemas["ContentsRequest"]["properties"]
    for name, (endpoint, prefix) in SCHEMAS.items():
        for keys, node in _markers(schemas[name], [], schemas, tuple(SCHEMAS)):
            fields = _field_path(keys)
            replacement = node.get("x-exa-replacement")
            if isinstance(replacement, list):
                replacement = " or ".join(replacement)
            if replacement == "lite":
                replacement = "lite (it accepts fewer parameters, so check the rest of the request)"
            status = "ignored" if IGNORED.search(node.get("description", "")) else node["x-exa-lifecycle"]
            moved = (
                name == "ContentsOptions"
                and len(fields) == 1
                and fields[0] in contents
                and not any(True for _ in _markers(contents[fields[0]], []))
            )
            if moved:
                status, replacement = "misplaced", "send it to /contents with the result URLs"
            add(
                {
                    "endpoint": endpoint,
                    "path": ".".join(prefix + fields),
                    "value": node.get("const"),
                    "status": status,
                    "replacement": replacement or "remove it",
                    "source": SPEC_URL,
                }
            )
    add(
        {
            "endpoint": "response",
            "path": "resolvedSearchType",
            "value": None,
            "status": "deprecated",
            "replacement": "do not branch on it",
            "source": SPEC_URL,
        }
    )
    return sorted(rules.values(), key=lambda r: (r["endpoint"], r["path"] or "", r["value"] or ""))


def main() -> int:
    import yaml

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--retrieved", required=True, help="date the spec was downloaded, YYYY-MM-DD")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.spec.read_bytes()
    table = {
        "spec_url": SPEC_URL,
        "spec_sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved": args.retrieved,
        "rules": build(yaml.safe_load(raw)),
    }
    args.out.write_text(json.dumps(table, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(table['rules'])} rules to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
