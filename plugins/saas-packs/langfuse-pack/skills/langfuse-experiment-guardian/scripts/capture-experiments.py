#!/usr/bin/env python3
"""Capture a baseline/candidate experiment receipt pair for compare.py (read-only).

Runs an access probe (GET /api/public/projects) first and stops with a fixed error code if the
key cannot read. For each of the two named experiments it then reads, through the current
Langfuse public API:

  GET /api/public/experiments        the experiment record (by id or name, in a start window)
  GET /api/public/experiment-items   every item of that experiment (case id + content fields)
  GET /api/public/v3/scores          the scores attached to that experiment's items

and writes the receipt pair described in references/receipt-contract.md to --out (mode 0600),
merging in the caller's reviewed policy file unchanged. Only content hashes, task states and
selected evaluator values are written: raw inputs, outputs and score comments are not.

Only GET requests are sent. Credentials come from LANGFUSE_BASE_URL, LANGFUSE_PUBLIC_KEY and
LANGFUSE_SECRET_KEY and are never printed or written. No experiment, task or evaluator runs.

Exit codes: 0 captured (or probe passed), 2 error (a fixed, secret-free JSON code on stdout).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import sys
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langfuse_api import Client, Config, LangfuseApiError, emit_error  # noqa: E402

EXPERIMENTS_PATH = "/api/public/experiments"
ITEMS_PATH = "/api/public/experiment-items"
SCORES_PATH = "/api/public/v3/scores"
# core: ids, traceId, timing, level; dataset: experimentItemVersion; io: input/expectedOutput
# (output is also returned by this group but is never copied); itemMetadata: dataset item metadata.
ITEM_FIELDS = "core,dataset,io,itemMetadata"
PAGE_LIMIT = 100  # documented maximum for all three endpoints
RECEIPT_LIMIT = 2 * 1024 * 1024  # compare.py's input limit
MAX_SAFE_INTEGER = 2**53 - 1
CONTEXT_KEYS = ("application_ref", "dataset_version", "evaluator_versions")


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(value: dt.datetime) -> str:
    return value.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_instant(value: str, flag: str) -> dt.datetime:
    try:
        parsed = dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise LangfuseApiError("invalid-window", f"{flag} must be ISO-8601, e.g. 2026-11-01T00:00:00Z") from None
    if parsed.tzinfo is None:
        raise LangfuseApiError("invalid-window", f"{flag} needs a timezone (Z or +hh:mm)")
    return parsed.astimezone(dt.timezone.utc)


# --- Content hash: the same canonical form as project-result.mjs caseContentDigest() ----------


def _js_number(value: int | float) -> str:
    """Render a number exactly as JavaScript's JSON.stringify would."""
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise LangfuseApiError("unsafe-json-number", "case content holds an integer beyond 2^53")
        return str(value)
    if value != value or value in (float("inf"), float("-inf")):
        raise LangfuseApiError("unsafe-json-number", "case content holds a non-finite number")
    if value.is_integer() and abs(value) > MAX_SAFE_INTEGER:
        raise LangfuseApiError("unsafe-json-number", "case content holds an integer beyond 2^53")
    if value == 0:
        return "0"
    sign, digits, exponent = Decimal(repr(value)).normalize().as_tuple()
    text = "".join(map(str, digits))
    k, n = len(text), exponent + len(text)
    prefix = "-" if sign else ""
    if k <= n <= 21:
        body = text + "0" * (n - k)
    elif 0 < n <= 21:
        body = text[:n] + "." + text[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + text
    else:
        e = n - 1
        mantissa = text if k == 1 else text[0] + "." + text[1:]
        body = f"{mantissa}e{'+' if e >= 0 else '-'}{abs(e)}"
    return prefix + body


def canonical_json(value: Any, depth: int = 0) -> str:
    """UTF-16-sorted keys, JSON.stringify scalars, no whitespace."""
    if depth > 64:
        raise LangfuseApiError("case-content-too-complex", "nesting deeper than 64")
    if value is None or isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, (int, float)):
        return _js_number(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(canonical_json(v, depth + 1) for v in value) + "]"
    if isinstance(value, dict):
        keys = sorted(value, key=lambda k: k.encode("utf-16-be"))
        return (
            "{"
            + ",".join(json.dumps(k, ensure_ascii=False) + ":" + canonical_json(value[k], depth + 1) for k in keys)
            + "}"
        )
    raise LangfuseApiError("case-content-must-be-json", type(value).__name__)


def case_content_sha256(content: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(content).encode("utf-8")).hexdigest()


# --- Field mapping: the one place that interprets Langfuse response fields --------------------


def map_experiment_item(row: dict[str, Any]) -> dict[str, Any]:
    """Map one /api/public/experiment-items row (OpenAPI ``ExperimentItem``) to receipt terms.

    Assumptions, stated once:
    - ``experimentItemId`` is the dataset item id, the same id project-result.mjs records as
      ``case_id`` for hosted datasets (``item.id``).
    - The hashed content is the dataset item's ``input``, ``expectedOutput`` and metadata
      (``experimentItemMetadata``), mirroring caseContentDigest(item). A key the API omits is
      left out, as the JS digest leaves out an undefined field; ``null`` is hashed as null.
    - Task state comes from Langfuse's own record: level ERROR -> "error"; no endTime ->
      "unknown"; otherwise "ok". A score or a nonempty output never makes a case "ok".
    """
    content: dict[str, Any] = {}
    for api_key, digest_key in (
        ("input", "input"),
        ("expectedOutput", "expectedOutput"),
        ("experimentItemMetadata", "metadata"),
    ):
        if api_key in row:
            content[digest_key] = row[api_key]
    level = row.get("level")
    if level == "ERROR":
        state = "error"
    elif not row.get("endTime") or not isinstance(level, str):
        state = "unknown"
    else:
        state = "ok"
    return {
        "case_id": row.get("experimentItemId"),
        "trace_id": row.get("traceId"),
        "observation_id": row.get("id"),
        "experiment_id": row.get("experimentId"),
        "content_sha256": case_content_sha256(content),
        "task_state": state,
    }


def score_target(score: dict[str, Any]) -> tuple[str, str] | None:
    """Return ("trace", id) or ("observation", id) for a v3 score subject; None otherwise."""
    subject = score.get("subject")
    if not isinstance(subject, dict) or not isinstance(subject.get("id"), str):
        return None
    if subject.get("kind") == "trace":
        return ("trace", subject["id"])
    if subject.get("kind") == "observation":
        return ("observation", subject["id"])
    return None  # session- or experiment-level scores are not per-case evidence


def score_value(score: dict[str, Any]) -> int | float | None:
    """NUMERIC stays numeric; BOOLEAN becomes 1/0; categorical/text/correction stay missing."""
    value = score.get("value")
    if score.get("dataType") == "BOOLEAN" and isinstance(value, bool):
        return 1 if value else 0
    if score.get("dataType") == "NUMERIC" and isinstance(value, (int, float)) and not isinstance(value, bool):
        return value
    return None


# --- Capture ---------------------------------------------------------------------------------


def load_json_file(path: str, code: str) -> Any:
    try:
        with open(path, "rb") as handle:
            raw = handle.read(RECEIPT_LIMIT + 1)
    except OSError:
        raise LangfuseApiError(code, f"cannot read {path}") from None
    if len(raw) > RECEIPT_LIMIT:
        raise LangfuseApiError(code, "file is larger than 2 MiB")
    try:
        return json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LangfuseApiError(code, f"{path} is not valid JSON") from None


def policy_evaluators(policy: Any) -> list[str]:
    if not isinstance(policy, dict):
        raise LangfuseApiError("invalid-policy", "the policy file must hold a JSON object")
    names = [e.get("name") for e in policy.get("evaluators") or [] if isinstance(e, dict)]
    if not names or not all(isinstance(n, str) and n for n in names):
        raise LangfuseApiError("invalid-policy", "policy.evaluators must name at least one evaluator")
    return names


def find_experiment(
    client: Client, window: dict[str, str], selector: dict[str, str], max_pages: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    params = dict(window, **selector, fields="core,metadata", limit=PAGE_LIMIT)
    pages, complete = client.cursor_pages(EXPERIMENTS_PATH, params, max_pages)
    rows = [r for p in pages for r in (p["response"].get("data") or []) if isinstance(r, dict)]
    key, wanted = next(iter(selector.items()))
    matches = [r for r in rows if r.get(key) == wanted]
    if not matches:
        raise LangfuseApiError(
            "experiment-not-found",
            f"no experiment with {key}={wanted} started in the window; widen --from/--to or check the {key}",
        )
    if len(matches) > 1:
        raise LangfuseApiError(
            "ambiguous-experiment-name", f"{len(matches)} experiments are named {wanted}; pass the id instead"
        )
    return matches[0], {"pages": len(pages), "complete": complete}


def collect_scores(
    client: Client, experiment_id: str, evaluators: list[str], window_from: str, max_pages: int
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    params = {
        "experimentId": experiment_id,
        "name": ",".join(evaluators),
        "fields": "subject",
        "fromTimestamp": window_from,
        "limit": PAGE_LIMIT,
    }
    pages, complete = client.cursor_pages(SCORES_PATH, params, max_pages)
    scores = [s for p in pages for s in (p["response"].get("data") or []) if isinstance(s, dict)]
    return scores, {"pages": len(pages), "complete": complete}


def capture_run(
    client: Client,
    label: str,
    selector: dict[str, str],
    window: dict[str, str],
    evaluators: list[str],
    project_id: str | None,
    context: dict[str, Any],
    max_pages: int,
) -> dict[str, Any]:
    started = utc_now()
    experiment, exp_meta = find_experiment(client, window, selector, max_pages)
    experiment_id = experiment["id"]

    item_params = dict(window, experimentId=experiment_id, fields=ITEM_FIELDS, limit=PAGE_LIMIT)
    item_pages, items_complete = client.cursor_pages(ITEMS_PATH, item_params, max_pages)
    rows = [r for p in item_pages for r in (p["response"].get("data") or []) if isinstance(r, dict)]
    mapped = [map_experiment_item(r) for r in rows if r.get("experimentId") in (None, experiment_id)]

    by_case: dict[str, dict[str, Any]] = {}
    repeated: set[str] = set()
    unidentified = 0
    for item in mapped:
        case_id = item["case_id"]
        if not isinstance(case_id, str) or not case_id:
            unidentified += 1
            continue
        if case_id in by_case:
            repeated.add(case_id)  # several executions of one case cannot prove one result
            continue
        by_case[case_id] = item
    for case_id in repeated:
        by_case[case_id]["task_state"] = "unknown"

    scores, score_meta = collect_scores(client, experiment_id, evaluators, window["fromStartTime"], max_pages)
    by_trace = {i["trace_id"]: c for c, i in by_case.items() if i["trace_id"]}
    by_observation = {i["observation_id"]: c for c, i in by_case.items() if i["observation_id"]}
    values: dict[tuple[str, str], list[Any]] = {}
    unmapped = non_numeric = 0
    for score in scores:
        target = score_target(score)
        case_id = None
        if target and target[0] == "trace":
            case_id = by_trace.get(target[1])
        elif target:
            case_id = by_observation.get(target[1]) or by_trace.get((score.get("subject") or {}).get("traceId"))
        if case_id is None or score.get("name") not in evaluators:
            unmapped += 1
            continue
        value = score_value(score)
        if value is None:
            non_numeric += 1
            continue
        values.setdefault((case_id, score["name"]), []).append(value)

    ambiguous = 0
    cases = []
    for case_id in sorted(by_case):
        item = by_case[case_id]
        evaluations = []
        for name in evaluators:
            found = values.get((case_id, name), [])
            if len(found) > 1:
                ambiguous += 1
            if len(found) == 1:  # missing or ambiguous scores are omitted, never zero-filled
                evaluations.append({"name": name, "value": found[0]})
        cases.append(
            {
                "case_id": case_id,
                "content_sha256": item["content_sha256"],
                "task_state": item["task_state"],
                "evaluations": evaluations,
            }
        )

    item_count = experiment.get("itemCount")
    complete = (
        exp_meta["complete"]
        and items_complete
        and score_meta["complete"]
        and not repeated
        and not unidentified
        and isinstance(item_count, int)
        and item_count == len(rows)
    )
    metadata = experiment.get("metadata") if isinstance(experiment.get("metadata"), dict) else {}
    resolved, conflicts = {}, []
    for key in CONTEXT_KEYS:
        from_service, from_context = metadata.get(key), context.get(key)
        if from_service is not None and from_context is not None and from_service != from_context:
            conflicts.append(key)
            resolved[key] = None
        else:
            resolved[key] = from_service if from_service is not None else from_context
    finished = utc_now()
    return {
        "run_id": experiment_id,
        "project_id": project_id,
        "dataset_id": experiment.get("datasetId"),
        "dataset_version": resolved["dataset_version"],
        "application_ref": resolved["application_ref"],
        "export_complete": bool(complete),
        "evaluator_versions": resolved["evaluator_versions"]
        if isinstance(resolved["evaluator_versions"], dict)
        else {},
        "cases": cases,
        "capture": {
            "label": label,
            "experiment_name": experiment.get("name"),
            "collected_from": iso(started),
            "collected_to": iso(finished),
            "experiment_item_count": item_count,
            "item_rows_read": len(rows),
            "pages": {"experiments": exp_meta["pages"], "items": len(item_pages), "scores": score_meta["pages"]},
            "truncated": not (exp_meta["complete"] and items_complete and score_meta["complete"]),
            "repeated_cases": len(repeated),
            "unidentified_items": unidentified,
            "scores_read": len(scores),
            "scores_unmapped": unmapped,
            "scores_non_numeric": non_numeric,
            "ambiguous_scores": ambiguous,
            "missing_scores": sum(len(evaluators) - len(c["evaluations"]) for c in cases),
            "context_conflicts": conflicts,
            "context_source": {
                k: (
                    "metadata"
                    if metadata.get(k) is not None
                    else "context-file"
                    if context.get(k) is not None
                    else "absent"
                )
                for k in CONTEXT_KEYS
            },
        },
    }


def write_private(path: Path, data: bytes, force: bool) -> None:
    if path.exists() and not force:
        raise LangfuseApiError("output-exists", f"{path} exists; pass --force to replace it")
    directory = path.parent if str(path.parent) else Path(".")
    fd, tmp = tempfile.mkstemp(prefix=".capture-", dir=directory)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(tmp, path)
    except OSError:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise LangfuseApiError("output-not-written", f"cannot write {path}") from None


def selector_for(run_id: str | None, run_name: str | None, flag: str) -> dict[str, str]:
    if bool(run_id) == bool(run_name):
        raise LangfuseApiError("invalid-selector", f"give exactly one of --{flag}-id or --{flag}-name")
    return {"id": run_id} if run_id else {"name": run_name}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Capture a Langfuse experiment receipt pair for compare.py (read-only)."
    )
    parser.add_argument("--probe-only", action="store_true", help="run the access probe and stop")
    parser.add_argument("--policy", help="reviewed policy JSON (the receipt's 'policy' object)")
    parser.add_argument("--baseline-id", help="baseline experiment id (default: policy.baseline_run_id)")
    parser.add_argument("--baseline-name", help="baseline experiment name (must be unique in the window)")
    parser.add_argument("--candidate-id", help="candidate experiment id")
    parser.add_argument("--candidate-name", help="candidate experiment name (must be unique in the window)")
    parser.add_argument(
        "--from", dest="window_from", help="fromStartTime, ISO-8601 with timezone (required by Langfuse)"
    )
    parser.add_argument("--to", dest="window_to", help="toStartTime, optional upper bound")
    parser.add_argument(
        "--context",
        help="optional JSON {baseline: {...}, candidate: {...}} with application_ref, dataset_version, evaluator_versions",
    )
    parser.add_argument(
        "--max-pages", type=int, default=50, help="page cap per endpoint and run (default 50; 100 rows per page)"
    )
    parser.add_argument("--out", help="receipt path to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace an existing --out file")
    return parser


def run(argv: list[str] | None = None, client: Client | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        client = client or Client(Config.from_env())
        probe = client.probe()
        if args.probe_only:
            print(json.dumps({"status": "probe-ok", "auth": probe["auth"], "projects": len(probe["projects"])}))
            return 0
        if not args.policy or not args.out or not args.window_from:
            raise LangfuseApiError("missing-argument", "--policy, --from and --out are required unless --probe-only")
        if not 1 <= args.max_pages <= 1000:
            raise LangfuseApiError("invalid-max-pages", "--max-pages must be between 1 and 1000")
        out = Path(args.out)
        if out.exists() and not args.force:
            raise LangfuseApiError("output-exists", f"{out} exists; pass --force to replace it")
        policy = load_json_file(args.policy, "invalid-policy")
        evaluators = policy_evaluators(policy)
        context = load_json_file(args.context, "invalid-context") if args.context else {}
        if not isinstance(context, dict):
            raise LangfuseApiError("invalid-context", "the context file must hold a JSON object")
        start = parse_instant(args.window_from, "--from")
        window = {"fromStartTime": iso(start)}
        if args.window_to:
            end = parse_instant(args.window_to, "--to")
            if end <= start:
                raise LangfuseApiError("invalid-window", "--to must be after --from")
            window["toStartTime"] = iso(end)
        baseline_id = args.baseline_id or (None if args.baseline_name else policy.get("baseline_run_id"))
        selectors = {
            "baseline": selector_for(baseline_id, args.baseline_name, "baseline"),
            "candidate": selector_for(args.candidate_id, args.candidate_name, "candidate"),
        }
        project_id = probe["projects"][0]["id"] if len(probe["projects"]) == 1 else None
        receipt: dict[str, Any] = {"schema_version": 1, "policy": policy}
        for label, selector in selectors.items():
            run_context = context.get(label) if isinstance(context.get(label), dict) else {}
            receipt[label] = capture_run(
                client, label, selector, window, evaluators, project_id, run_context, args.max_pages
            )
        receipt["capture"] = {
            "tool": "langfuse-experiment-guardian/capture-experiments.py",
            "base_url": client.config.base_url,
            "window": window,
            "endpoints": [EXPERIMENTS_PATH, ITEMS_PATH, SCORES_PATH],
            "requests": client.request_count,
            "project_id_source": "probe" if project_id else "unknown (key sees more than one project)",
        }
        data = (json.dumps(receipt, indent=2, sort_keys=False) + "\n").encode("utf-8")
        if len(data) > RECEIPT_LIMIT:
            raise LangfuseApiError("receipt-too-large", "more than 2 MiB; compare.py would refuse it")
        write_private(out, data, args.force)
    except LangfuseApiError as exc:
        return emit_error(exc)
    summary = {"status": "captured", "out": str(out), "requests": client.request_count}
    for label in ("baseline", "candidate"):
        cap = receipt[label]["capture"]
        summary[label] = {
            "run_id": receipt[label]["run_id"],
            "cases": len(receipt[label]["cases"]),
            "export_complete": receipt[label]["export_complete"],
            "truncated": cap["truncated"],
            "missing_scores": cap["missing_scores"],
        }
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(run())
