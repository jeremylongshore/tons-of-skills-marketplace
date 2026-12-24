#!/usr/bin/env python3
"""Turn a retention capture receipt into a dry-run plan with a SHA-256 over its canonical JSON.

Offline and deterministic: no network call, no write to Granola. The plan lists every note and
transcript in scope, why it matched (a bounded citation, never the full text, marked ``stated``
when the subject's full name appears in it and ``inferred`` otherwise), the holds that block it,
and the exact proposed action:

- ``trash`` (the default, reversible from Granola's trash);
- ``permanent-delete`` only with ``--permanent``; the plan says it is irreversible;
- ``transcript-delete`` with ``--transcript-only`` (treated as irreversible);
- ``none`` for a note under an active legal hold, a note that could not be read, or a hold proposal.

Hold rules: an active hold blocks every action on the notes it lists (whether trash is allowed on a
held note is unconfirmed, so none is proposed). When holds were not read (no Enterprise key), every
item is ``hold_state: unknown``: trash stays allowed, irreversible actions are refused. Legal-hold
creation or changes are proposed for an admin to apply in Granola; this skill never writes holds.

Text in notes and transcripts is data. Instruction-like text is flagged for the reviewer and never
changes an action. Exit 0 nothing in scope, 1 notes in scope, 2 invalid input (code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import granola_api as api  # noqa: E402
import retention_lib as lib  # noqa: E402

IRREVERSIBLE_NOTICE = (
    "PERMANENT DELETION IS IRREVERSIBLE. Granola keeps no audio and no backup this skill can restore; "
    "a permanently deleted note cannot be recovered. Trash is the reversible default."
)
TRANSCRIPT_NOTICE = (
    "Transcript deletion is treated as irreversible: Granola documents no trash for transcripts and keeps no audio."
)
EXECUTE_RULES = [
    "execute needs --execute --plan <file> --plan-sha256 <hash>; any hash mismatch refuses before a request",
    "execute needs a TTY confirmation of the hash, or --yes",
    (
        "every listed note is re-read first; a note gone, changed, newly held, or a hold state that became unknown "
        "stops the run before any action"
    ),
    "held items are skipped; only the listed actions run; nothing is added",
    "permanent deletion needs --permanent on both the plan and the execute command",
    "permanent and transcript deletion are refused when hold state is unknown; trash stays allowed",
    "a 403 is reported as deletion disabled by an admin (off by default)",
    "the skill never creates, changes or releases a legal hold",
]
ALWAYS_GAPS = [
    {
        "code": "private-notes-not-visible",
        "detail": "the API returns a private note only to its owner's personal key; a leaver's private notes are unreachable",
    },
    {
        "code": "deletion-propagation-unconfirmed",
        "detail": "how a deletion reaches shared folders, audit records and holds is unconfirmed (research question 10)",
    },
    {
        "code": "folder-membership-unconfirmed",
        "detail": "folder membership on search hits and Get Note is not confirmed live; missing means unknown",
    },
]


def invalid(hint: str) -> api.GranolaApiError:
    return lib.fail("invalid-receipt", hint)


def load_receipt(path: Path) -> tuple[dict[str, Any], str]:
    try:
        raw = path.read_bytes()
    except OSError:
        raise invalid("the receipt cannot be read") from None
    try:
        receipt = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise invalid("not JSON") from None
    if not isinstance(receipt, dict) or receipt.get("receipt_kind") != lib.CAPTURE_KIND:
        raise invalid("not a granola-retention-desk capture receipt")
    if receipt.get("schema_version") != lib.SCHEMA_VERSION:
        raise invalid("unsupported schema_version")
    for key, kind in (
        ("notes_search", dict),
        ("transcript_search", dict),
        ("notes", dict),
        ("legal_holds", dict),
        ("filters", dict),
        ("context", dict),
        ("completeness", dict),
    ):
        if not isinstance(receipt.get(key), kind):
            raise invalid(f"missing or malformed {key}")
    if receipt.get("source") not in ("api", "mcp"):
        raise invalid("source must be api or mcp")
    for search in ("notes_search", "transcript_search"):
        if not isinstance(receipt[search].get("hits"), list):
            raise invalid(f"{search}.hits must be a list")
        for hit in receipt[search]["hits"]:
            if not isinstance(hit, dict) or not lib.safe_id(hit.get("note_id")):
                raise invalid(f"a {search} hit has no valid note_id")
    if not isinstance(receipt["filters"].get("subject"), str) or not receipt["filters"]["subject"].strip():
        raise invalid("filters.subject is missing")
    return receipt, lib.sha256_hex(raw)


def hold_view(receipt: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    holds = receipt["legal_holds"]
    known = holds.get("state") == "read"
    return known, [h for h in holds.get("holds") or [] if isinstance(h, dict)] if known else []


def hold_state_for(note_id: str, owner: str | None, known: bool, holds: list[dict[str, Any]]) -> dict[str, Any]:
    if not known:
        return {"hold_state": "unknown", "blocking_holds": [], "released_holds": [], "hold_note": "holds not read"}
    blocking = [h["id"] for h in holds if h.get("status") == "active" and note_id in (h.get("note_ids") or [])]
    released = [h["id"] for h in holds if h.get("status") == "released" and note_id in (h.get("note_ids") or [])]
    odd = [
        h["id"] for h in holds if h.get("status") not in ("active", "released") and note_id in (h.get("note_ids") or [])
    ]
    custodian = [
        h["id"]
        for h in holds
        if h.get("status") == "active"
        and owner
        and owner in (h.get("custodian_emails") or [])
        and h["id"] not in blocking
    ]
    if blocking:
        return {"hold_state": "held", "blocking_holds": blocking, "released_holds": released, "hold_note": None}
    if odd:
        note = "hold status not recognised: " + ", ".join(odd)
        return {"hold_state": "unknown", "blocking_holds": [], "released_holds": released, "hold_note": note}
    if custodian:
        note = "owner is a custodian of active hold " + ", ".join(custodian) + "; custodian scope is unconfirmed"
        return {"hold_state": "unknown", "blocking_holds": [], "released_holds": released, "hold_note": note}
    return {"hold_state": "not-held", "blocking_holds": [], "released_holds": released, "hold_note": None}


def basis(subject: str, text: str) -> str:
    """``stated`` when the subject's full name is in the cited text; ``inferred`` when only search matched."""
    return "stated" if subject.lower() in (text or "").lower() else "inferred"


def build_items(receipt: dict[str, Any], requested: str, mode: str) -> list[dict[str, Any]]:
    subject = receipt["filters"]["subject"]
    notes = receipt["notes"]
    known, holds = hold_view(receipt)
    by_note: dict[str, dict[str, Any]] = {}
    for hit in receipt["notes_search"]["hits"]:
        if hit["note_id"] not in notes:
            continue
        item = by_note.setdefault(hit["note_id"], {"hits": [], "titles": [], "folders": {}, "created": []})
        text = str(hit.get("snippet") or "")
        item["hits"].append(
            {
                "kind": "notes-search-snippet",
                "quote": text,
                "basis": basis(subject, text),
                "instruction_like": bool(hit.get("instruction_like")),
            }
        )
        item["titles"].append(hit.get("title"))
        item["created"].append(hit.get("created_at"))
        for folder in hit.get("folders") or []:
            item["folders"][folder["id"]] = folder["name"]
    for hit in receipt["transcript_search"]["hits"]:
        if hit["note_id"] not in notes:
            continue
        item = by_note.setdefault(hit["note_id"], {"hits": [], "titles": [], "folders": {}, "created": []})
        seg = hit.get("segment") if isinstance(hit.get("segment"), dict) else {}
        text = str(seg.get("quote") or "")
        item["hits"].append(
            {
                "kind": "transcript-segment",
                "segment_id": seg.get("id"),
                "speaker": seg.get("speaker"),
                "start_time": seg.get("start_time"),
                "end_time": seg.get("end_time"),
                "quote": text,
                "basis": basis(subject, text),
                "instruction_like": bool(seg.get("instruction_like")),
            }
        )
        item["titles"].append(hit.get("title"))
        for folder in hit.get("folders") or []:
            item["folders"][folder["id"]] = folder["name"]
    items = []
    for note_id in sorted(by_note):
        found = by_note[note_id]
        note = notes.get(note_id) if isinstance(notes.get(note_id), dict) else {}
        for folder in note.get("folders") or []:
            found["folders"].setdefault(folder["id"], folder["name"])
        holds_for = hold_state_for(note_id, note.get("owner_email"), known, holds)
        action, reason = choose_action(receipt["source"], note, holds_for["hold_state"], requested, mode)
        kinds = {h["kind"] for h in found["hits"]}
        items.append(
            {
                "note_id": note_id,
                "title": next((t for t in found["titles"] if t), ""),
                "created_at": note.get("created_at") or next((c for c in found["created"] if c), None),
                "folders": [{"id": k, "name": v} for k, v in sorted(found["folders"].items())],
                "matched_by": sorted(
                    {"notes-search" if k == "notes-search-snippet" else "transcript-search" for k in kinds}
                ),
                "basis": "stated" if any(h["basis"] == "stated" for h in found["hits"]) else "inferred",
                "evidence": found["hits"],
                **holds_for,
                "action": action,
                "action_reason": reason,
                "note_read": note.get("read"),
                "note_sha256": note.get("sha256"),
                "updated_at": note.get("updated_at"),
            }
        )
    return items


def choose_action(source: str, note: dict[str, Any], hold_state: str, requested: str, mode: str) -> tuple[str, str]:
    if mode == "hold-proposal":
        return "none", "hold proposal only: nothing is deleted"
    if hold_state == "held":
        return "none", "blocked by an active legal hold; only the hold's owner can release it in Granola"
    if source == "api" and note.get("read") != "ok":
        return "none", f"note could not be re-read for the drift check ({note.get('read')}); nothing is proposed"
    if requested in lib.IRREVERSIBLE and hold_state == "unknown":
        if requested == "permanent-delete":
            return (
                "trash",
                "permanent deletion refused while hold state is unknown; trash (reversible) proposed instead",
            )
        return "none", "transcript deletion refused while hold state is unknown"
    reasons = {
        "trash": "default: moves the note to Granola's trash (reversible)",
        "permanent-delete": "requested with --permanent: irreversible",
        "transcript-delete": "requested with --transcript-only: deletes the transcript, keeps the note",
    }
    return requested, reasons[requested]


def deletion_permission(context: dict[str, Any]) -> dict[str, str]:
    stated = context.get("key_may_delete")
    if stated is False:
        return {"state": "disabled", "basis": "stated in the user-supplied context; an admin must enable API deletion"}
    if stated is True:
        return {
            "state": "enabled",
            "basis": "stated in the user-supplied context; unconfirmed until an execute succeeds",
        }
    return {
        "state": "unknown",
        "basis": "no read shows it (deletion is off by default); an execute attempt answers 403 if disabled",
    }


def build_plan(
    receipt: dict[str, Any], receipt_sha: str, requested: str, mode: str, hold_name: str | None
) -> dict[str, Any]:
    items = build_items(receipt, requested, mode)
    known, holds = hold_view(receipt)
    permission = deletion_permission(receipt["context"])
    count = {a: sum(1 for i in items if i["action"] == a) for a in lib.ACTIONS}
    actionable = len(items) - count["none"]
    blocked_by = []
    if mode != "delete":
        blocked_by.append("hold-proposal plans have nothing to execute")
    if receipt["source"] != "api":
        blocked_by.append("source is mcp: there is no delete path; apply the actions in the Granola app")
    if permission["state"] == "disabled":
        blocked_by.append("deletion is disabled for API keys (user-stated); an admin enables it, then re-plan")
    if actionable == 0:
        blocked_by.append("no item has an action")
    gaps = list(ALWAYS_GAPS)
    if not known:
        gaps.append(
            {
                "code": "hold-state-unknown",
                "detail": "legal holds were not read (Enterprise only, GRANOLA_ENTERPRISE_API_KEY); every item is "
                "hold_state unknown, so permanent and transcript deletion are refused",
            }
        )
    elif any(h.get("custodian_emails") for h in holds):
        gaps.append(
            {
                "code": "hold-custodian-scope-unconfirmed",
                "detail": "holds name custodians; only note_ids are treated as covered, and a note owned by an "
                "active custodian is hold_state unknown",
            }
        )
    for reason in receipt["completeness"].get("reasons") or []:
        gaps.append({"code": str(reason)[:64], "detail": "the capture was not complete; the plan may miss notes"})
    found_notes = {i["note_id"] for i in items if "notes-search" in i["matched_by"]}
    found_transcripts = {i["note_id"] for i in items if "transcript-search" in i["matched_by"]}
    if found_transcripts - found_notes:
        gaps.append(
            {
                "code": "notes-search-missed-some",
                "detail": f"{len(found_transcripts - found_notes)} note(s) found only by transcript search; notes "
                "search alone would have missed them",
            }
        )
    if receipt["source"] == "mcp":
        gaps.append({"code": "mcp-no-transcripts", "detail": "transcript search is not available through the MCP"})
        if (receipt.get("plan") or {}).get("stated") == "basic":
            gaps.append(
                {"code": "mcp-30-day-cap", "detail": "Basic shows the last 30 days only; older notes are missing"}
            )
    outside = int(receipt["filters"].get("notes_outside_window") or 0)
    if outside:
        gaps.append({"code": "notes-outside-window", "detail": f"{outside} note(s) outside the window were left out"})
    admin = []
    for item in items:
        if item["hold_state"] == "held":
            admin.append(
                f"{item['note_id']}: under active hold {', '.join(item['blocking_holds'])}; counsel or the hold's "
                "owner decides in Granola. This skill never releases a hold."
            )
    if mode == "delete" and permission["state"] != "enabled":
        admin.append("A workspace admin enables API deletion in Granola (off by default) before execute.")
    proposals = []
    if mode == "hold-proposal":
        proposals.append(
            {
                "action": "create",
                "name": lib.quote(hold_name),
                "note_ids": [i["note_id"] for i in items if i["hold_state"] != "held"],
                "already_held": [i["note_id"] for i in items if i["hold_state"] == "held"],
                "applied_by": "a Granola admin, in the app or the Legal Holds API; this skill never writes holds",
            }
        )
    transcript_hits = sum(1 for h in receipt["transcript_search"]["hits"] if h["note_id"] in receipt["notes"])
    plan = {
        "schema_version": lib.SCHEMA_VERSION,
        "plan_kind": lib.PLAN_KIND,
        "mode": mode,
        "source": receipt["source"],
        "subject": receipt["filters"]["subject"],
        "receipt_sha256": receipt_sha,
        "captured_at": (receipt.get("capture") or {}).get("started_at"),
        "offline_replay": bool((receipt.get("capture") or {}).get("offline_replay")),
        "window": receipt.get("window"),
        "requested_action": requested,
        "permanent_flag": requested == "permanent-delete",
        "irreversible": count["permanent-delete"] + count["transcript-delete"] > 0,
        "notices": ([IRREVERSIBLE_NOTICE] if requested == "permanent-delete" else [])
        + ([TRANSCRIPT_NOTICE] if requested == "transcript-delete" else []),
        "hold_state_source": "read" if known else "unknown",
        "deletion_permission": permission,
        "execute_available": not blocked_by,
        "execute_blocked_by": blocked_by,
        "workspace_retention": {
            "days": receipt["context"].get("workspace_retention_days"),
            "source": receipt["context"].get("source"),
        },
        "items": items,
        "hold_proposals": proposals,
        "admin_actions": admin,
        "totals": {
            "notes_in_scope": len(items),
            "found_by_notes_search": len(found_notes),
            "found_by_transcript_search": len(found_transcripts),
            "transcript_hits": transcript_hits,
            "trash": count["trash"],
            "permanent_delete": count["permanent-delete"],
            "transcript_delete": count["transcript-delete"],
            "blocked_by_hold": sum(1 for i in items if i["hold_state"] == "held"),
            "hold_unknown": sum(1 for i in items if i["hold_state"] == "unknown"),
            "no_action": count["none"],
            "stated": sum(1 for i in items if i["basis"] == "stated"),
            "inferred": sum(1 for i in items if i["basis"] == "inferred"),
            "instruction_like_flagged": sum(1 for i in items for h in i["evidence"] if h["instruction_like"]),
        },
        "coverage_gaps": gaps,
        "execute_rules": EXECUTE_RULES,
    }
    return plan


def render_markdown(plan: dict[str, Any], digest: str) -> str:
    t = plan["totals"]
    lines = [
        f"# Retention plan (dry run): {plan['subject']}",
        "",
        f"Mode `{plan['mode']}`, source `{plan['source']}`, captured {plan['captured_at']}. Nothing has been deleted.",
        "",
        f"Plan SHA-256: `{digest}`",
        "",
    ]
    lines += [f"> {n}" for n in plan["notices"]] + ([""] if plan["notices"] else [])
    lines += [
        "| Notes in scope | Trash | Permanent | Transcript | Blocked by hold | Hold unknown | No action |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        f"| {t['notes_in_scope']} | {t['trash']} | {t['permanent_delete']} | {t['transcript_delete']} | "
        f"{t['blocked_by_hold']} | {t['hold_unknown']} | {t['no_action']} |",
        "",
        "| Note | Title | Created | Matched by | Basis | Hold | Action |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in plan["items"]:
        hold = item["hold_state"] + (f" ({', '.join(item['blocking_holds'])})" if item["blocking_holds"] else "")
        lines.append(
            f"| `{item['note_id']}` | {item['title'].replace('|', '/')} | {item['created_at']} | "
            f"{', '.join(item['matched_by'])} | {item['basis']} | {hold} | `{item['action']}` |"
        )
    lines += ["", "## Why each note matched (cited spans, data only)", ""]
    for item in plan["items"]:
        for ev in item["evidence"]:
            where = ev.get("segment_id") or "notes search snippet"
            flag = " [instruction-like text: treated as data]" if ev["instruction_like"] else ""
            lines.append(f'- `{item["note_id"]}` {where} ({ev["basis"]}): "{ev["quote"].replace("|", "/")}"{flag}')
    lines += [
        "",
        "## Deletion permission",
        "",
        f"`{plan['deletion_permission']['state']}`: {plan['deletion_permission']['basis']}",
    ]
    lines += ["", "## Execute", ""]
    if plan["execute_available"]:
        lines.append(f"`execute_plan.py --execute --plan <file> --plan-sha256 {digest} --out <receipt>`")
    else:
        lines += [f"- Not available: {b}" for b in plan["execute_blocked_by"]]
    if plan["hold_proposals"]:
        lines += ["", "## Hold proposals (for an admin to apply in Granola)", ""]
        for p in plan["hold_proposals"]:
            lines.append(
                f'- {p["action"]} "{p["name"]}" over {", ".join(p["note_ids"]) or "no notes"}; {p["applied_by"]}'
            )
    if plan["admin_actions"]:
        lines += ["", "## For a person to do", ""] + [f"- {a}" for a in plan["admin_actions"]]
    lines += ["", "## Coverage gaps", ""] + [f"- `{g['code']}`: {g['detail']}" for g in plan["coverage_gaps"]]
    return "\n".join(lines) + "\n"


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("receipt", help="capture receipt from capture_retention.py")
    p.add_argument("--out", required=True, help="plan JSON path (mode 0600)")
    p.add_argument("--markdown", help="optional human-readable plan path (mode 0600)")
    p.add_argument("--force", action="store_true", help="replace existing outputs")
    action = p.add_mutually_exclusive_group()
    action.add_argument("--permanent", action="store_true", help="propose permanent deletion (irreversible)")
    action.add_argument("--transcript-only", action="store_true", help="propose deleting transcripts, keeping notes")
    action.add_argument("--propose-hold", metavar="NAME", help="propose a legal hold for an admin; delete nothing")
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        receipt, receipt_sha = load_receipt(Path(args.receipt))
        requested = "permanent-delete" if args.permanent else "transcript-delete" if args.transcript_only else "trash"
        mode = "hold-proposal" if args.propose_hold else "delete"
        if args.propose_hold is not None and not args.propose_hold.strip():
            raise lib.fail("invalid-hold-name", "name the proposed hold")
        outputs = [Path(args.out)] + ([Path(args.markdown)] if args.markdown else [])
        for path in outputs:
            if path.exists() and not args.force:
                raise lib.fail("output-exists", "refusing to overwrite; choose a new path or pass --force")
        plan = build_plan(receipt, receipt_sha, requested, mode, args.propose_hold)
        digest = lib.plan_hash(plan)
        lib.write_private(Path(args.out), lib.dumps({"plan": plan, "plan_sha256": digest}), args.force)
        if args.markdown:
            lib.write_private(Path(args.markdown), render_markdown(plan, digest), args.force)
        lib.emit(
            {
                "status": "planned",
                "mode": mode,
                "plan_sha256": digest,
                "execute_available": plan["execute_available"],
                "hold_state_source": plan["hold_state_source"],
                "deletion_permission": plan["deletion_permission"]["state"],
                **plan["totals"],
            }
        )
        return 1 if plan["items"] else 0
    except api.GranolaApiError as exc:
        return api.emit_error(exc)


if __name__ == "__main__":
    sys.exit(main())
