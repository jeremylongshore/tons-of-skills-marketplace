#!/usr/bin/env python3
"""Say which parts of a Firecrawl agent run can be used. Never starts, continues or cancels a run.

Give a saved GET /v2/agent/{jobId} response, or --job ID to fetch one (free, within 24 hours).
Exit codes: 0 accept, 1 review, partial or reject, 2 nothing could be verified.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

TYPES = {
    "object": dict, "array": list, "string": str, "boolean": bool, "null": type(None),
}  # fmt: skip
SOURCE_WORDS = ("source", "citation", "url", "link", "reference")
CHECKED = {
    "type",
    "properties",
    "required",
    "items",
    "enum",
    "title",
    "description",
    "additionalProperties",
    "$schema",
    "default",
    "examples",
}
MAX_ROWS = 200


def fits(value: object, kind: str) -> bool:
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool) or isinstance(value, float) and value.is_integer()
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, TYPES[kind]) if kind in TYPES else True


def blank(value: object) -> bool:
    return (
        value is None
        or isinstance(value, str)
        and value.strip().lower() in {"", "n/a", "unknown", "not found", "none"}
        or value in ([], {})
    )


def check(value: object, schema: object, path: str, out: list[dict], unchecked: set[str]) -> None:
    if not isinstance(schema, dict):
        return
    unchecked |= set(schema) - CHECKED
    kinds = schema.get("type")
    kinds = [kinds] if isinstance(kinds, str) else kinds or []
    if kinds and not any(fits(value, kind) for kind in kinds):
        out.append({"field": path, "state": "reject", "why": f"expected {' or '.join(kinds)}"})
        return
    if "enum" in schema and value not in schema["enum"]:
        out.append({"field": path, "state": "reject", "why": "not one of the allowed values"})
    if isinstance(value, dict):
        for name in schema.get("required") or []:
            if name not in value:
                out.append({"field": f"{path}.{name}", "state": "reject", "why": "required, and missing"})
        for name, child in (schema.get("properties") or {}).items():
            if name in value:
                check(value[name], child, f"{path}.{name}", out, unchecked)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            check(item, schema.get("items"), f"{path}[{index}]", out, unchecked)


def inspect(value: object, path: str, out: list[dict]) -> None:
    """Flag blanks and rows with no source address. A source being present does not make a value true."""
    if isinstance(value, dict):
        for name, item in value.items():
            if blank(item):
                out.append({"field": f"{path}.{name}", "state": "review", "why": "blank or a placeholder"})
            else:
                inspect(item, f"{path}.{name}", out)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            where = f"{path}[{index}]"
            if isinstance(item, dict) and item and not any(
                any(word in name.lower() for word in SOURCE_WORDS) and "http" in json.dumps(field) for name, field in item.items()
            ):  # fmt: skip
                out.append({"field": where, "state": "review", "why": "no source address in this row"})
            inspect(item, where, out)


def longest(value: object) -> int:
    if isinstance(value, list):
        return max([len(value), *map(longest, value)])
    return max(map(longest, value.values()), default=0) if isinstance(value, dict) else 0


def verify(run: dict, schema: dict | None, rows_wanted: int | None) -> dict:
    status = run.get("status")
    if status not in {"processing", "completed", "failed"}:
        raise ValueError("not an agent run")
    notes, fields, unchecked = [], [], set()
    stopped = run.get("stopReason") == "credit_limit_reached"
    if status == "processing":
        verdict, body = "not-finished", None
        notes.append("The run is still going. Fetch it again later.")
    elif status == "failed":
        body = run.get("partial")
        verdict = "partial" if body is not None else "reject"
        notes.append(
            "The run reached its credit cap before it finished." if stopped else "The run failed or was cancelled."
        )
        if body is not None:
            valid = run.get("partialSchemaValid")
            notes.append("What it saved is incomplete: rows or fields may be missing."
                         + (" Firecrawl says it does not fit the schema." if valid is False else ""))  # fmt: skip
    else:
        body = run.get("data")
        verdict = "accept"
        if blank(body):
            verdict = "reject"
            notes.append(
                "The run completed with no data." + (" It left a message instead." if run.get("message") else "")
            )
    if body is not None and not blank(body):
        if schema is not None:
            check(body, schema, "data", fields, unchecked)
        else:
            notes.append("No schema was supplied, so structure was not checked.")
        inspect(body, "data", fields)
        seen = longest(body)
        if rows_wanted is not None and seen < rows_wanted:
            notes.append(f"{seen} rows returned, {rows_wanted} wanted.")
            verdict = "review" if verdict == "accept" else verdict
    if run.get("pendingApproval"):
        notes.append("The run is waiting for a person to approve a paid provider or its terms.")
        verdict = "review" if verdict == "accept" else verdict
    exchange = run.get("exchange")
    if isinstance(exchange, dict) and exchange.get("skippedProviders"):
        notes.append(f"{len(exchange['skippedProviders'])} data providers were skipped.")
    if verdict == "accept" and fields:
        verdict = "reject" if any(f["state"] == "reject" for f in fields) else "review"
    if unchecked:
        notes.append("Schema rules not checked: " + ", ".join(sorted(str(u)[:30] for u in unchecked)) + ".")
    credits = run.get("creditsUsed")
    if status != "processing" and not isinstance(credits, (int, float)):
        notes.append(
            "No credit figure yet. Firecrawl can leave it out of the first finished response: fetch the run again."
        )
        credits = None
    return {"verdict": verdict, "status": status, "credits": credits, "fields": fields, "notes": notes,
            "rejected": sum(f["state"] == "reject" for f in fields), "to_review": sum(f["state"] == "review" for f in fields)}  # fmt: skip


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")[:160]

    credits = "not reported" if report["credits"] is None else report["credits"]
    lines = ["# Firecrawl agent run check", "", f"**Verdict:** {report['verdict']}.",
             f"**Run:** {report['status']}, {credits} credits.",
             f"**Fields:** {report['rejected']} to reject, {report['to_review']} to review."]  # fmt: skip
    lines += ["", "## Notes", ""] + [f"- {cell(n)}" for n in report["notes"]] if report["notes"] else []
    if report["fields"]:
        lines += ["", "## Fields", "", "| Field | State | Why |", "| --- | --- | --- |"]
        lines += [f"| {cell(f['field'])} | {f['state']} | {cell(f['why'])} |" for f in report["fields"][:MAX_ROWS]]
        if len(report["fields"]) > MAX_ROWS:
            lines += ["", f"{len(report['fields']) - MAX_ROWS} more; use --json for all of them."]
    lines += ["", "This checks structure and sourcing. It does not check that any value is true."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None, send=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("file", nargs="?", type=Path)
    source.add_argument("--job", help="agent job ID to fetch")
    parser.add_argument("--schema", type=Path, help="the JSON schema the run was given")
    parser.add_argument("--rows", type=int, help="how many rows were wanted")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = parser.parse_args(argv)
    try:
        if args.job:
            import firecrawl_api as api

            try:
                run = api.agent(args.job, send or api._send)
            except api.FirecrawlError as error:
                print(f"refused: {error}", file=sys.stderr)
                return 2
        else:
            run = json.loads(args.file.read_text(encoding="utf-8"))
        schema = json.loads(args.schema.read_text(encoding="utf-8")) if args.schema else None
        report = verify(run, schema, args.rows)
    except (OSError, ValueError, TypeError, AttributeError, RecursionError) as error:
        print(f"cannot verify: {type(error).__name__}: {str(error)[:120]}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2) + "\n" if args.json else markdown(report))
    return {"accept": 0, "not-finished": 2}.get(report["verdict"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
