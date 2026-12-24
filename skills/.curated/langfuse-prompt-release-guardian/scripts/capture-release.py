#!/usr/bin/env python3
"""Capture a Langfuse prompt release receipt with read-only GET requests.

Runs an access probe first, then fetches the label-resolved current version and the
explicit candidate version of one prompt through the native v2 prompt API, plus the
prompt's v3 index entry, and writes the receipt that ``inspect-release.py`` reads.

It never creates, edits, labels or deletes a prompt. It prints a short summary only:
no prompt text, configuration or credentials. Exit 0 on success, 2 on any error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from langfuse_api import Client, Config, LangfuseApiError, base_host, emit_error, path_segment  # noqa: E402

INDEX_PATH = "/api/public/v3/prompts"
INDEX_MAX_PAGES = 5
DEFAULT_MAX_AGE_SECONDS = 300


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def name_list(value: str | None) -> list[str] | None:
    if value is None:
        return None
    items = [item.strip() for item in value.split(",") if item.strip()]
    if len(set(items)) != len(items):
        raise LangfuseApiError("duplicate-runtime-name", "each runtime name may appear once")
    return items


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--probe-only", action="store_true", help="check access and list visible projects, then stop")
    parser.add_argument("--name", help="prompt name, including any folder path")
    parser.add_argument("--label", default="production", help="target label (default: production)")
    parser.add_argument("--candidate-version", type=int, help="explicit version to promote or roll back to")
    parser.add_argument(
        "--current-version", type=int, help="version you expect the label to hold (default: the observed one)"
    )
    parser.add_argument("--runtime-variables", help="comma-separated template variable names the app sends")
    parser.add_argument("--runtime-placeholders", help="comma-separated chat message placeholder names the app sends")
    parser.add_argument("--allow-config-change", action="store_true", help="owner permits a config change")
    parser.add_argument(
        "--max-age-seconds", type=int, default=DEFAULT_MAX_AGE_SECONDS, help="evidence-age policy (1-86400)"
    )
    parser.add_argument("--out", help="receipt path to write (mode 0600)")
    parser.add_argument("--force", action="store_true", help="overwrite an existing --out file")
    return parser.parse_args(argv)


def validate_args(args: argparse.Namespace) -> None:
    if args.probe_only:
        return
    missing = [
        flag
        for flag, value in (("--name", args.name), ("--candidate-version", args.candidate_version), ("--out", args.out))
        if value in (None, "")
    ]
    if missing:
        raise LangfuseApiError("missing-argument", "set " + ", ".join(missing))
    if not args.label or args.label == "latest":
        raise LangfuseApiError("label-not-a-release-target", "latest is maintained automatically; name a real label")
    for flag, value in (("--candidate-version", args.candidate_version), ("--current-version", args.current_version)):
        if value is not None and not 0 < value < 2**31:
            raise LangfuseApiError("invalid-version", flag + " must be a positive integer")
    if not 0 < args.max_age_seconds <= 86400:
        raise LangfuseApiError("invalid-max-age", "--max-age-seconds must be between 1 and 86400")
    args.runtime_variable_names = name_list(args.runtime_variables)
    args.runtime_placeholder_names = name_list(args.runtime_placeholders)
    if os.path.lexists(args.out) and not args.force:
        raise LangfuseApiError("output-exists", "refusing to overwrite; pass --force to replace it")


def select_project(probe: dict, config: Config) -> dict:
    projects = probe["projects"]
    if config.project_id:
        match = [p for p in projects if p.get("id") == config.project_id]
        if not match:
            raise LangfuseApiError("project-not-visible", "LANGFUSE_PROJECT_ID is not visible to this key")
        return match[0]
    if len(projects) != 1:
        raise LangfuseApiError("project-ambiguous", "set LANGFUSE_PROJECT_ID to the project under review")
    return projects[0]


def find_index(client: Client, name: str, label: str | None = None) -> tuple[list, list]:
    params = {"name": name, "limit": 100}
    if label is not None:
        params["label"] = label
    pages, _complete = client.cursor_pages(INDEX_PATH, params, INDEX_MAX_PAGES)
    entries = []
    for page in pages:
        data = page["response"].get("data") if isinstance(page["response"], dict) else None
        if not isinstance(data, list):
            raise LangfuseApiError("unexpected-response-shape", INDEX_PATH)
        entries.extend(item for item in data if isinstance(item, dict) and item.get("name") == name)
    return pages, entries


def fetch_prompt(client: Client, name: str, request: dict, missing_code: str, hint: str) -> dict:
    path = "/api/public/v2/prompts/" + path_segment(name)
    try:
        response = client.get(path, request)
    except LangfuseApiError as exc:
        if exc.code == "not-found":
            raise LangfuseApiError(missing_code, hint, exc.status) from None
        raise
    if not isinstance(response, dict) or response.get("name") != name or type(response.get("version")) is not int:
        raise LangfuseApiError("unexpected-response-shape", "/api/public/v2/prompts/{promptName}")
    return {"name": name, "captured_at": now_utc(), "request": dict(request), "response": response}


def write_receipt(path: str, receipt: dict, force: bool) -> None:
    flags = os.O_WRONLY | os.O_CREAT | (os.O_TRUNC if force else os.O_EXCL)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        raise LangfuseApiError("output-exists", "refusing to overwrite; pass --force to replace it") from None
    except OSError as exc:
        raise LangfuseApiError("output-unwritable", type(exc).__name__) from None
    os.fchmod(descriptor, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def capture(args: argparse.Namespace, client: Client, config: Config) -> dict:
    started = now_utc()
    probe = client.probe()
    if args.probe_only:
        return {"status": "probe-ok", "auth": probe["auth"], "projects": probe["projects"]}
    project = select_project(probe, config)
    runtime_variables = args.runtime_variable_names
    runtime_placeholders = args.runtime_placeholder_names

    index_pages, entries = find_index(client, args.name)
    if not entries:
        raise LangfuseApiError("prompt-not-found", "no prompt with that exact name in this project", 404)
    current = fetch_prompt(
        client,
        args.name,
        {"label": args.label, "resolve": True},
        "label-not-found",
        "the prompt exists but no version carries the requested label",
    )
    candidate = fetch_prompt(
        client,
        args.name,
        {"version": args.candidate_version, "resolve": True},
        "candidate-version-not-found",
        "the prompt exists but has no such version",
    )
    completed = now_utc()
    observed_current = current["response"]["version"]
    policy = {
        "project_id": project["id"],
        "name": args.name,
        "label": args.label,
        "current_version": args.current_version if args.current_version is not None else observed_current,
        "candidate_version": args.candidate_version,
        "allow_config_change": bool(args.allow_config_change),
    }
    still_to_supply = ["policy.review_ref", "policy.current_sha256", "policy.candidate_sha256"]
    for key, value in (("runtime_variables", runtime_variables), ("runtime_placeholders", runtime_placeholders)):
        if value is None:
            still_to_supply.append("policy." + key)
        else:
            policy[key] = value
    host = base_host(config)
    receipt = {
        "schema_version": 1,
        "receipt_kind": "prompt-release-review",
        "context": {
            "project_id": project["id"],
            "project_binding_review_ref": f"api-probe:{host}:{project['id']}:{started}",
            "reviewed_at": completed,
            "maximum_age_seconds": args.max_age_seconds,
        },
        "policy": policy,
        "current": current,
        "candidate": candidate,
        "capture": {
            "tool": "capture-release.py",
            "started_at": started,
            "completed_at": completed,
            "base_url_host": host,
            "auth": client.auth_used,
            "request_count": client.request_count,
            "method": "GET only",
            "index": index_pages,
        },
    }
    write_receipt(args.out, receipt, args.force)
    entry = entries[0]
    candidate_labels = candidate["response"].get("labels") or []
    return {
        "status": "captured",
        "out": args.out,
        "direction": "promotion"
        if args.candidate_version > observed_current
        else ("rollback" if args.candidate_version < observed_current else "same-version"),
        "observed_current_version": observed_current,
        "candidate_version": args.candidate_version,
        "current_type": current["response"].get("type"),
        "candidate_type": candidate["response"].get("type"),
        "candidate_already_has_label": args.label in candidate_labels,
        "latest_version": entry.get("latestVersion"),
        "production_version": entry.get("productionVersion"),
        "request_count": client.request_count,
        "still_to_supply": still_to_supply,
        "next": f"python3 {Path(__file__).with_name('inspect-release.py')} --fingerprints {args.out}",
    }


def main(argv: list[str] | None = None, transport=None, sleep=None, env=None) -> int:
    try:
        args = parse_args(argv)
        validate_args(args)
        config = Config.from_env(env)
        kwargs = {}
        if transport is not None:
            kwargs["transport"] = transport
        if sleep is not None:
            kwargs["sleep"] = sleep
        client = Client(config, **kwargs)
        summary = capture(args, client, config)
    except LangfuseApiError as exc:
        return emit_error(exc)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
