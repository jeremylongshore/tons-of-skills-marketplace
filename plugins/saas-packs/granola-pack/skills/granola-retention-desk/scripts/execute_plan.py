#!/usr/bin/env python3
"""Verify a reviewed retention plan and, only with ``--execute``, carry out exactly what it lists.

Without ``--execute`` this is a verify-only run: it checks the plan hash and re-reads every listed
note, prints what it would do, and writes nothing anywhere.

With ``--execute --plan <file> --plan-sha256 <hash> --out <receipt>``, in this order:

1. Recompute SHA-256 over the plan's canonical JSON; refuse on any mismatch (no request is sent).
2. Refuse a plan this skill must not run: a hold proposal, an MCP source, deletion stated disabled,
   a permanent deletion without ``--permanent`` on this command, an irreversible action on an item
   whose hold state is unknown, or any action on a held item.
3. Ask for confirmation on a TTY (type the first 12 characters of the hash), or take ``--yes``.
4. Re-read every listed note (``GET /notes/{id}``) and the legal holds when they were read for the
   plan. Stop before acting on anything if a note is gone, changed, newly held, or the hold state
   became unknown.
5. Skip held items; perform only the listed actions through ``write_transport.py`` (the only module
   that can send ``DELETE``); stop at the first failure. A 403 is reported as deletion disabled by an
   admin (off by default).
6. Write an execute receipt (mode 0600) with every read and write request.

Exit 0 completed (or verified with no drift), 1 stopped (drift or a failed action), 2 refused or invalid
input (a fixed code on stdout). Fixture replay (``--fixtures``) is verify-only: it never executes.
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402
import retention_lib as lib  # noqa: E402
import write_transport as wt  # noqa: E402

CONFIRM_CHARS = 12


def load_plan(path: Path, stated_hash: str) -> tuple[dict[str, Any], str]:
    if not lib.SHA256_HEX.match(stated_hash or ""):
        raise lib.fail("invalid-plan-sha256", "give the 64-character lowercase hex hash printed by plan_retention.py")
    doc = lib.load_json(path, "invalid-plan")
    if not isinstance(doc, dict) or not isinstance(doc.get("plan"), dict):
        raise lib.fail("invalid-plan", "not a retention plan file")
    plan = doc["plan"]
    try:
        digest = lib.plan_hash(plan)
    except (TypeError, ValueError):
        raise lib.fail("invalid-plan", "the plan is not plain JSON") from None
    if digest != stated_hash or doc.get("plan_sha256") != stated_hash:
        raise lib.fail("plan-hash-mismatch", "the plan changed after review, or the wrong hash was given; re-plan")
    if plan.get("plan_kind") != lib.PLAN_KIND or plan.get("schema_version") != lib.SCHEMA_VERSION:
        raise lib.fail("invalid-plan", "not a granola-retention-desk plan")
    if not isinstance(plan.get("items"), list):
        raise lib.fail("invalid-plan", "items must be a list")
    for item in plan["items"]:
        if not isinstance(item, dict) or not lib.safe_id(item.get("note_id")) or item.get("action") not in lib.ACTIONS:
            raise lib.fail("invalid-plan", "every item needs a valid note_id and a known action")
        if item.get("hold_state") not in ("held", "not-held", "unknown"):
            raise lib.fail("invalid-plan", "every item needs a hold_state")
    return plan, digest


def refusals(plan: dict[str, Any], permanent_flag: bool) -> None:
    """Rules checked before any request. The first one that applies refuses the whole plan."""
    if plan.get("mode") != "delete":
        raise lib.fail("nothing-to-execute", "a hold proposal is applied by an admin in Granola, never by this skill")
    if plan.get("source") != "api":
        raise lib.fail("source-not-api", "only an API capture can be executed; apply MCP plans in the Granola app")
    if (plan.get("deletion_permission") or {}).get("state") == "disabled":
        raise lib.fail("deletion-disabled-stated", "an admin must enable API deletion, then capture and plan again")
    items = plan["items"]
    if any(i["action"] == "permanent-delete" for i in items):
        if plan.get("permanent_flag") is not True:
            raise lib.fail("permanent-flag-missing", "the plan was not made with --permanent")
        if not permanent_flag:
            raise lib.fail("permanent-flag-required", "permanent deletion is irreversible: pass --permanent to execute")
    for item in items:
        if item["action"] in lib.IRREVERSIBLE and item["hold_state"] == "unknown":
            raise lib.fail(
                "hold-state-unknown", "permanent and transcript deletion are refused while hold state is unknown"
            )
        if item["action"] != "none" and item["hold_state"] == "held":
            raise lib.fail("invalid-plan", "a held item carries an action")
        if item["action"] != "none" and not lib.SHA256_HEX.match(str(item.get("note_sha256") or "")):
            raise lib.fail("invalid-plan", "an actionable item has no note fingerprint for the drift check")


def drift_check(plan: dict[str, Any], client: api.Client) -> list[dict[str, str]]:
    """Re-read every actionable note and, when possible, the holds. Return every drift found."""
    drift: list[dict[str, str]] = []
    actionable = [i for i in plan["items"] if i["action"] != "none"]
    for item in actionable:
        try:
            data = client.get("/notes/" + api.path_segment(item["note_id"]))
        except api.GranolaApiError as exc:
            reason = "note-gone" if exc.code == "not-found" else "note-unreadable:" + exc.code
            drift.append({"note_id": item["note_id"], "reason": reason})
            continue
        if lib.sha256_hex(lib.canonical_bytes(data)) != item["note_sha256"]:
            drift.append({"note_id": item["note_id"], "reason": "note-changed"})
    readable = client.offline or client.config.has_enterprise_key
    if plan.get("hold_state_source") == "read" or readable:
        if not readable:
            drift.append(
                {"note_id": "*", "reason": "hold-state-unknown: no GRANOLA_ENTERPRISE_API_KEY to re-read holds"}
            )
            return drift
        try:
            holds, complete = client.list_all("/legal-holds")
        except api.GranolaApiError as exc:
            if plan.get("hold_state_source") == "read":
                drift.append({"note_id": "*", "reason": "hold-state-unknown:" + exc.code})
            return drift
        if not complete and plan.get("hold_state_source") == "read":
            drift.append({"note_id": "*", "reason": "hold-state-unknown: hold list incomplete"})
        for item in actionable:
            for hold in holds:
                if (
                    isinstance(hold, dict)
                    and hold.get("status") != "released"
                    and item["note_id"] in (hold.get("note_ids") or [])
                ):
                    drift.append({"note_id": item["note_id"], "reason": "newly-held:" + str(hold.get("id"))[:80]})
    return drift


def act(plan: dict[str, Any], writer: wt.WriteClient) -> tuple[list[dict[str, Any]], str, str]:
    """Perform only the listed actions; stop at the first failure. Returns (results, status, permission)."""
    results: list[dict[str, Any]] = []
    status, permission, stopped = "completed", "unknown", False
    for item in plan["items"]:
        note_id, action = item["note_id"], item["action"]
        if action == "none":
            outcome = "skipped-held" if item["hold_state"] == "held" else "skipped-no-action"
            results.append({"note_id": note_id, "action": action, "outcome": outcome})
            continue
        if stopped:
            results.append({"note_id": note_id, "action": action, "outcome": "not-attempted"})
            continue
        try:
            if action == "transcript-delete":
                done = writer.delete_transcript(note_id)
            else:
                done = writer.delete_note(note_id, permanent=action == "permanent-delete")
            results.append({"note_id": note_id, **done})
            permission = "enabled (a deletion succeeded)"
        except api.GranolaApiError as exc:
            entry = {"note_id": note_id, "action": action, "outcome": "failed", "error": exc.code}
            if exc.status is not None:
                entry["http_status"] = exc.status
            if exc.code == "deletion-disabled":
                entry["detail"] = wt.DELETION_DISABLED
                permission = wt.DELETION_DISABLED
            results.append(entry)
            status, stopped = "stopped-error", True
    return results, status, permission


def confirm(digest: str, plan: dict[str, Any], args: argparse.Namespace, stdin: Any, isatty: Callable[[], bool]) -> str:
    if args.yes:
        return "--yes"
    if not isatty():
        raise lib.fail("confirmation-required", "run on a terminal to confirm, or pass --yes after reviewing the plan")
    t = plan["totals"]
    sys.stderr.write(
        f"About to act on {t['notes_in_scope'] - t['no_action']} item(s): trash {t['trash']}, permanent "
        f"{t['permanent_delete']}, transcript {t['transcript_delete']}; {t['no_action']} skipped.\n"
        f"Type the first {CONFIRM_CHARS} characters of the plan hash to confirm: "
    )
    sys.stderr.flush()
    answer = (stdin.readline() or "").strip()
    if answer != digest[:CONFIRM_CHARS]:
        raise lib.fail("confirmation-mismatch", "nothing was done")
    return "tty"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--plan", required=True, help="plan file from plan_retention.py")
    p.add_argument("--plan-sha256", required=True, help="the hash plan_retention.py printed")
    p.add_argument("--execute", action="store_true", help="act; without it the run only verifies")
    p.add_argument("--yes", action="store_true", help="skip the TTY confirmation (the plan was reviewed)")
    p.add_argument("--permanent", action="store_true", help="required when the plan holds a permanent deletion")
    p.add_argument("--out", help="execute receipt path (mode 0600); required with --execute")
    p.add_argument("--force", action="store_true", help="replace an existing execute receipt")
    p.add_argument("--fixtures", action="append", help="verify-only replay of saved reads (never executes)")
    return p


def main(
    argv: list[str] | None = None,
    read_client: api.Client | None = None,
    write_client: wt.WriteClient | None = None,
    now: Callable[[], dt.datetime] | None = None,
    stdin: Any = None,
    isatty: Callable[[], bool] | None = None,
) -> int:
    args = parser().parse_args(argv)
    clock = now or (lambda: dt.datetime.now(dt.timezone.utc))
    stdin = stdin if stdin is not None else sys.stdin
    isatty = isatty or (lambda: bool(getattr(stdin, "isatty", lambda: False)()))
    try:
        plan, digest = load_plan(Path(args.plan), args.plan_sha256)
        if not args.execute:
            reader = read_client or (lib.fixture_client(args.fixtures) if args.fixtures else api.Client.from_env())
            drift = drift_check(plan, reader) if plan.get("mode") == "delete" else []
            lib.emit(
                {
                    "status": "verified" if not drift else "drift",
                    "plan_sha256": digest,
                    "execute_available": plan.get("execute_available"),
                    "would_act_on": sum(1 for i in plan["items"] if i["action"] != "none"),
                    "drift": drift,
                    "requests": reader.request_count,
                }
            )
            return 1 if drift else 0
        if args.fixtures:
            raise lib.fail("execute-offline-refused", "fixture replay verifies only; it never executes")
        refusals(plan, args.permanent)
        if not args.out:
            raise lib.fail("missing-argument", "--execute needs --out for the execute receipt")
        out = Path(args.out)
        if out.exists() and not args.force:
            raise lib.fail("output-exists", "refusing to overwrite; choose a new path or pass --force")
        reader = read_client or api.Client.from_env()
        writer = write_client or wt.WriteClient.from_env()
        if not writer.config.api_key:
            raise lib.fail("missing-api-key", "set GRANOLA_API_KEY (the notes key; Enterprise keys never delete)")
        how = confirm(digest, plan, args, stdin, isatty)
        started = clock()
        drift = drift_check(plan, reader)
        if drift:
            results = [
                {"note_id": i["note_id"], "action": i["action"], "outcome": "not-attempted"} for i in plan["items"]
            ]
            status, permission = "stopped-drift", "unknown"
        else:
            results, status, permission = act(plan, writer)
        receipt = {
            "schema_version": lib.SCHEMA_VERSION,
            "receipt_kind": lib.EXECUTE_KIND,
            "plan_sha256": digest,
            "plan_file": Path(args.plan).name,
            "subject": plan.get("subject"),
            "confirmation": how,
            "started_at": lib.iso(started),
            "finished_at": lib.iso(clock()),
            "status": status,
            "drift": drift,
            "results": results,
            "deletion_permission_observed": permission,
            "totals": {
                outcome: sum(1 for r in results if r["outcome"] == outcome)
                for outcome in ("done", "failed", "not-attempted", "skipped-held", "skipped-no-action")
            },
            "requests": {"read": reader.request_log, "write": writer.request_log},
            "rules": [
                "only actions listed in the hashed plan were attempted",
                "permanent deletion is refused when hold state is unknown; trash stays allowed",
                "the skill never creates, changes or releases a legal hold",
            ],
        }
        lib.write_private(out, lib.dumps(receipt), args.force)
        summary = {"status": status, "out": str(out), "plan_sha256": digest, **receipt["totals"]}
        if drift:
            summary["drift"] = drift
        if permission == wt.DELETION_DISABLED:
            summary["deletion_permission"] = permission
        lib.emit(summary)
        return 0 if status == "completed" else 1
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
