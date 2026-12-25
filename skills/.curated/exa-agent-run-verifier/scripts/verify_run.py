#!/usr/bin/env python3
"""Check a saved Exa Agent run: did it finish, does it fit its schema, and is each field cited?

Reads one run as returned by GET /agent/runs/{id}: a saved file, or --run-id to get it from Exa (free, needs
EXA_API_KEY) and keep it in memory. Values are never printed, because a run
can hold personal data; the report names fields only.
Exit codes: 0 accept, 1 partial or reject, 2 not an Agent run.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import exa_api

EARLY = {
    "budget_reached": "stopped at its cost cap",
    "time_limit_reached": "stopped at its time limit",
    "iteration_limit_reached": "stopped at its step limit",
    "token_limit_reached": "stopped at its token limit",
    "stopped": "was stopped by a user",
}
DEFAULT_CAPS = {"auto": 5, "ultra": 20}
TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
CHECKED = {
    "type",
    "properties",
    "required",
    "items",
    "enum",
    "minItems",
    "maxItems",
    "anyOf",
    "additionalProperties",
    "title",
    "description",
    "$schema",
    "examples",
    "default",
}


def normal(path: object) -> str:
    """Accept companies[0].name, $.companies[0].name and companies.0.name as the same field."""
    text = re.sub(r"\[['\"]?([^\]'\"]+)['\"]?\]", r".\1", str(path)).lstrip("$").strip(".")
    return re.sub(r"^(?:output\.)?structured\.", "", text)


def leaves(value: object, path: str = ""):
    if isinstance(value, dict) and value:
        for key, child in value.items():
            yield from leaves(child, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list) and value:
        for index, child in enumerate(value):
            yield from leaves(child, f"{path}.{index}" if path else str(index))
    else:
        yield path or "(root)", value


def _is_type(value: object, name: str) -> bool:
    if name in {"number", "integer"}:
        number = isinstance(value, (int, float)) and not isinstance(value, bool)
        return number and (name == "number" or float(value).is_integer())
    return isinstance(value, TYPES.get(name, object))


def check_schema(value, schema, path, problems, unchecked):
    if not isinstance(schema, dict):
        return
    unchecked.update(set(schema) - CHECKED)
    if "anyOf" in schema:
        attempts = []
        for option in schema["anyOf"]:
            attempt: list = []
            check_schema(value, option, path, attempt, unchecked)
            attempts.append(attempt)
        if all(attempts):
            problems.append((path, "matches none of the allowed shapes"))
    kinds = schema.get("type")
    kinds = [kinds] if isinstance(kinds, str) else kinds or []
    if kinds and not any(_is_type(value, kind) for kind in kinds):
        problems.append((path, f"is not {' or '.join(kinds)}"))
        return
    if "enum" in schema and value not in schema["enum"]:
        problems.append((path, "is not an allowed value"))
    if isinstance(value, dict):
        properties = schema.get("properties", {})
        for name in schema.get("required", []):
            if name not in value:
                problems.append((f"{path}.{name}" if path else name, "is required and missing"))
        for name, child in value.items():
            where = f"{path}.{name}" if path else name
            if name in properties:
                check_schema(child, properties[name], where, problems, unchecked)
            elif schema.get("additionalProperties") is False:
                problems.append((where, "is not in the schema"))
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            problems.append((path or "(root)", f"has {len(value)} items, fewer than {schema['minItems']}"))
        if len(value) > schema.get("maxItems", len(value)):
            problems.append((path or "(root)", f"has {len(value)} items, more than {schema['maxItems']}"))
        for index, child in enumerate(value):
            check_schema(child, schema.get("items"), f"{path}.{index}" if path else str(index), problems, unchecked)


def _web(url: object) -> bool:
    try:
        parts = urlsplit(str(url))
        return parts.scheme in {"http", "https"} and bool(parts.hostname)
    except ValueError:
        return False


def verify(run: dict, expect: dict[str, int]) -> dict:
    request = run.get("request") if isinstance(run.get("request"), dict) else {}
    output = run.get("output") if isinstance(run.get("output"), dict) else {}
    structured, stop = output.get("structured"), run.get("stopReason")
    schema = request.get("outputSchema")
    grounding = {}
    for item in output.get("grounding") or []:
        if isinstance(item, dict):
            grounding[normal(item.get("field"))] = item
    problems, unchecked, fields = [], set(), []
    if structured is not None:
        if schema:
            check_schema(structured, schema, "", problems, unchecked)
        broken = {path for path, _ in problems}
        for path, value in leaves(structured):
            chain = path.split(".")
            exact = grounding.get(path)
            parent = next(
                (
                    grounding[".".join(chain[:n])]
                    for n in range(len(chain) - 1, 0, -1)
                    if ".".join(chain[:n]) in grounding
                ),
                None,
            )
            source = exact or parent
            links = [c for c in (source or {}).get("citations") or [] if isinstance(c, dict) and _web(c.get("url"))]
            if path in broken:
                state, why = "reject", "does not fit the schema"
            elif value is None or value in ("", [], {}):
                state, why = "reject", "no value returned"
            elif not links:
                state, why = "reject", "no usable citation"
            elif source.get("confidence") == "low":
                state, why = "review", "the run reports low confidence"
            elif not exact:
                state, why = "review", "cited only at a higher level"
            else:
                state, why = "accept", ""
            fields.append({"field": path, "state": state, "reason": why, "citations": len(links)})
    counts = []
    for path, wanted in expect.items():
        node = structured
        for part in normal(path).split("."):
            node = node.get(part) if isinstance(node, dict) else None
        counts.append({"field": path, "wanted": wanted, "returned": len(node) if isinstance(node, list) else 0})
    short = [c for c in counts if c["returned"] < c["wanted"]]
    if run.get("status") != "completed":
        verdict, reason = "reject", f"the run is {str(run.get('status'))[:30]}, not completed"
    elif structured is None:
        verdict, reason = "partial", "no structured output, so fields and citations cannot be checked"
    elif stop in EARLY:
        verdict, reason = "partial", f"the run {EARLY[stop]} and returned what it had"
    elif stop != "schema_satisfied":
        verdict, reason = "partial", "the stop reason is missing or not recognised"
    elif problems or short or any(f["state"] != "accept" for f in fields):
        verdict, reason = "partial", "the run finished, but some of it needs work"
    else:
        verdict, reason = "accept", "the run finished and every field is cited"
    cost = run.get("costDollars") if isinstance(run.get("costDollars"), dict) else {}
    budget = request.get("budget") if isinstance(request.get("budget"), dict) else {}
    effort = request.get("effort") or "auto"
    return {
        "verdict": verdict,
        "reason": reason,
        "status": run.get("status"),
        "stop_reason": stop,
        "effort": effort,
        "cost": cost.get("total"),
        "cap": budget.get("maxCostDollars") or DEFAULT_CAPS.get(effort),
        "fields": fields,
        "states": dict(Counter(f["state"] for f in fields)),
        "schema_given": bool(schema),
        "schema_problems": [{"field": p or "(root)", "problem": why} for p, why in problems],
        "schema_not_checked": sorted(unchecked),
        "counts": counts,
    }


def markdown(report: dict) -> str:
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ").replace("`", "'")[:160]

    states = report["states"]
    lines = [
        "# Exa Agent run check",
        "",
        f"**Verdict:** {report['verdict']}: {report['reason']}.",
        f"**Run:** status {cell(report['status'])}, stop reason {cell(report['stop_reason'])}, effort "
        f"{cell(report['effort'])}, cost {'not reported' if report['cost'] is None else '$' + cell(report['cost'])}"
        f" (cap {'none' if report['cap'] is None else '$' + cell(report['cap'])}).",
        f"**Fields:** {len(report['fields'])} ({states.get('accept', 0)} accept, {states.get('review', 0)} review, "
        f"{states.get('reject', 0)} reject).",
        "",
        "A citation shows that the run named a source. It does not show that the source supports the claim.",
    ]
    todo = [f for f in report["fields"] if f["state"] != "accept"]
    if todo:
        lines += ["", "| Field | State | Why |", "| --- | --- | --- |"]
        lines += [f"| {cell(f['field'])} | {f['state']} | {f['reason']} |" for f in todo]
    for count in report["counts"]:
        lines += ["", f"**{cell(count['field'])}:** {count['returned']} returned, {count['wanted']} wanted."]
    if not report["schema_given"]:
        lines += ["", "**Schema:** the run has no output schema, so its shape was not checked."]
    if report["schema_problems"]:
        lines += ["", "**Schema problems:**", ""]
        lines += [f"- {cell(p['field'])} {cell(p['problem'])}" for p in report["schema_problems"]]
    if report["schema_not_checked"]:
        lines += ["", "**Schema rules not checked:** " + ", ".join(cell(k) for k in report["schema_not_checked"])]
    return "\n".join(lines) + "\n"


def _expect(text: str) -> tuple[str, int]:
    path, _, number = text.rpartition("=")
    if not path or not number.isdigit():
        raise argparse.ArgumentTypeError("use FIELD=NUMBER, for example companies=20")
    return path, int(number)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("run", type=Path, nargs="?", help="saved run")
    source.add_argument("--run-id", help="get this run from Exa")
    parser.add_argument("--expect", type=_expect, action="append", default=[], metavar="FIELD=NUMBER")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        run = exa_api.get_run(args.run_id) if args.run_id else json.loads(args.run.read_text(encoding="utf-8"))
        if not isinstance(run, dict) or run.get("object") != "agent_run":
            raise ValueError("not an Agent run")
        report = verify(run, dict(args.expect))
    except exa_api.ExaError as error:
        print(f"cannot check this run: {error}", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, AttributeError, RecursionError) as error:
        print(f"cannot check this file: {type(error).__name__}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, indent=2) + "\n" if args.json else markdown(report))
    return 0 if report["verdict"] == "accept" else 1


if __name__ == "__main__":
    raise SystemExit(main())
