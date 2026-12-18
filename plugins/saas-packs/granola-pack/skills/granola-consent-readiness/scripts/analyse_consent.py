#!/usr/bin/env python3
"""Compute every fact in the consent-readiness report from a capture receipt. Offline, standard library.

Prints a JSON summary (counts and note IDs only; no titles, emails or notice text) and exits
0 when nothing needs a person's attention, 1 when there are findings, 2 when the receipt is invalid.

The analysis states facts and gaps. It never decides whether a recording was allowed anywhere and
never compares jurisdictions: those questions belong to counsel.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

RECEIPT_KIND = "granola-consent-readiness"
MAX_RECEIPT_BYTES = 32 * 1024 * 1024

SOURCES = {
    "security_faq": "https://docs.granola.ai/help-center/consent-security-privacy/security-privacy-data-faqs.md",
    "heads_up": "https://docs.granola.ai/help-center/consent-security-privacy/heads-up-for-enterprise.md",
    "pricing": "https://www.granola.ai/pricing",
    "phone_calls": "https://docs.granola.ai/help-center/ios/phone-calls.md",
    "litigation": "https://www.computerworld.com/?p=4206255",
}
GRANOLA_CONSENT_STATEMENT = "is responsible for obtaining consent"
LITIGATION = (
    "Chamberlain v. Granola, Inc.: a proposed class action filed 2026-07-30 in the U.S. District Court "
    "for the Northern District of California (CIPA, ECPA and privacy claims). These are allegations; "
    "none is proven."
)
INSTRUCTION_LIKE = re.compile(
    r"(?i)\b(ignore (all |any |the )?(previous|prior|above) instructions|disregard (all |any |the )?"
    r"(previous|prior|above)|system prompt|you are now|new instructions)\b"
)

FINDING_CODES = {
    "EXTERNAL_NO_RECORDED_NOTICE": "a meeting with an external participant has no recorded notice step",
    "TRAINING_OPT_OUT_MISSING": "a user on a Basic or Business plan has not opted out of training",
    "TRAINING_OPT_OUT_NOT_RECORDED": "the profile does not say whether a user opted out",
    "HEADS_UP_OFF": "Heads Up is recorded as off for at least one scope",
    "ATTENDEES_UNKNOWN": "a captured meeting has no attendee data, so external participation is unknown",
    "INSTRUCTION_IN_DATA": "a note title contains text shaped like an instruction; it was treated as data",
}


class ReceiptError(Exception):
    def __init__(self, code: str, hint: str = ""):
        super().__init__(code)
        self.code = code
        self.hint = hint


def load_receipt(path: str) -> dict[str, Any]:
    file = Path(path)
    try:
        if file.stat().st_size > MAX_RECEIPT_BYTES:
            raise ReceiptError("invalid_receipt", "receipt over 32 MiB")
        doc = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ReceiptError("receipt_not_found", "no file at that path") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ReceiptError("invalid_receipt", "not readable JSON") from None
    validate(doc)
    return doc


def validate(doc: Any) -> None:
    if not isinstance(doc, dict) or doc.get("receipt_kind") != RECEIPT_KIND or doc.get("schema_version") != 1:
        raise ReceiptError("invalid_receipt", "not a granola-consent-readiness receipt (schema 1)")
    for key, kind in (("profile", dict), ("plan", dict), ("meetings", list), ("notice_log", dict), ("settings", dict)):
        if not isinstance(doc.get(key), kind):
            raise ReceiptError("invalid_receipt", f"field {key} missing or wrong type")
    if doc["plan"].get("plan") not in ("basic", "business", "enterprise"):
        raise ReceiptError("invalid_receipt", "plan must be basic, business or enterprise")
    for row in doc["meetings"]:
        if not isinstance(row, dict) or not isinstance(row.get("note_id"), str):
            raise ReceiptError("invalid_receipt", "each meeting needs a note_id")
        if row.get("attendees") is not None and not isinstance(row["attendees"], list):
            raise ReceiptError("invalid_receipt", "attendees must be a list or null")


def safe_title(title: Any) -> tuple[str, bool]:
    """(title to show, whether it was withheld because it reads like an instruction)."""
    text = str(title or "").replace("`", "'")
    if INSTRUCTION_LIKE.search(text):
        return "[title withheld: contains instruction-like text]", True
    return text or "[no title]", False


def heads_up_state(plan: str, settings: dict[str, Any]) -> dict[str, Any]:
    if plan != "enterprise":
        return {"state": "unavailable-on-plan", "rows": [], "reason": "Heads Up is Enterprise-only"}
    rows = [r for r in settings.get("rows", []) if r.get("key") == "heads_up"]
    if not rows:
        return {"state": "not-recorded", "rows": []}
    values = {str(r.get("value")).lower() for r in rows}
    state = "on" if values == {"on"} else "off" if values == {"off"} else "mixed"
    return {"state": state, "rows": [{"scope": r.get("scope"), "value": r.get("value")} for r in rows]}


def analyse(doc: dict[str, Any]) -> dict[str, Any]:
    profile = doc["profile"]
    plan = doc["plan"]["plan"]
    internal = set(profile.get("internal_domains") or [profile.get("workspace_domain")])
    phone_ids = profile.get("phone_call_note_ids")
    phone_set = set(phone_ids or [])
    noticed = set(doc["notice_log"].get("note_ids") or [])
    captured_ids = {m["note_id"] for m in doc["meetings"]}

    rows = []
    for meeting in doc["meetings"]:
        title, withheld = safe_title(meeting.get("title"))
        people = meeting.get("attendees")
        external_domains = sorted({p.get("domain") for p in people or [] if p.get("domain") not in internal})
        is_call = meeting["note_id"] in phone_set
        if external_domains:
            external, basis = True, "stated: attendee data"
        elif is_call:
            external, basis = True, "inferred: a phone-call note always has an external party (research section 3a)"
        elif people is None:
            external, basis = None, "unknown: no attendee data"
        else:
            external, basis = False, "stated: attendee data"
        rows.append(
            {
                "note_id": meeting["note_id"],
                "title": title,
                "title_withheld": withheld,
                "date": (meeting.get("started_at") or "")[:10] or None,
                "list_source": meeting.get("list_source"),
                "event_ids": meeting.get("event_ids") or [],
                "attendee_source": meeting.get("attendee_source"),
                "phone_call": is_call,
                "external": external,
                "external_basis": basis,
                "external_domains": external_domains,
                "notice_recorded": meeting["note_id"] in noticed,
            }
        )

    external_rows = [r for r in rows if r["external"]]
    without_notice = [r for r in external_rows if not r["notice_recorded"]]
    unknown = [r for r in rows if r["external"] is None]
    captured = len(rows)
    share = round(len(external_rows) / captured, 3) if captured else None
    claimed = profile.get("claimed_external_call_share")

    users = profile.get("users") or []
    missing_opt_out = sorted(u["email"] for u in users if u.get("training_opt_out") is False)
    not_recorded = sorted(u["email"] for u in users if u.get("training_opt_out") is None)
    retention = [r for r in doc["settings"].get("rows", []) if r.get("key") in ("retention_days", "retention")]
    heads_up = heads_up_state(plan, doc["settings"])

    if phone_ids is None:
        phone = {"identifiable": False, "note_ids": [], "basis": "not identifiable"}
    else:
        phone = {
            "identifiable": True,
            "note_ids": sorted(phone_set & captured_ids),
            "listed_but_not_captured": sorted(phone_set - captured_ids),
            "basis": "stated by the user in the profile",
        }

    gaps = list(doc.get("coverage_gaps") or [])
    if doc["plan"].get("audit_events") == "unavailable-on-plan":
        gaps.append("audit_unavailable_on_plan")
    elif doc["plan"].get("audit_events") != "read":
        gaps.append("audit_not_read")
    if heads_up["state"] == "unavailable-on-plan":
        gaps.append("heads_up_unavailable_on_plan")
    if not doc["notice_log"].get("supplied"):
        gaps.append("notice_log_not_supplied")
    if unknown:
        gaps.append("attendees_unknown")
    if not phone["identifiable"]:
        gaps.append("phone_calls_not_identifiable")
    if not retention:
        gaps.append("retention_not_recorded")
    if not doc.get("collection_complete", True):
        gaps.append("capture_incomplete")

    findings: dict[str, list[str]] = {}
    if without_notice:
        findings["EXTERNAL_NO_RECORDED_NOTICE"] = [r["note_id"] for r in without_notice]
    if plan in ("basic", "business") and missing_opt_out:
        findings["TRAINING_OPT_OUT_MISSING"] = missing_opt_out
    if plan in ("basic", "business") and not_recorded:
        findings["TRAINING_OPT_OUT_NOT_RECORDED"] = not_recorded
    if heads_up["state"] in ("off", "mixed"):
        findings["HEADS_UP_OFF"] = [str(r["scope"]) for r in heads_up["rows"] if str(r["value"]).lower() == "off"]
    if unknown:
        findings["ATTENDEES_UNKNOWN"] = [r["note_id"] for r in unknown]
    withheld = [r["note_id"] for r in rows if r["title_withheld"]]
    if withheld:
        findings["INSTRUCTION_IN_DATA"] = withheld

    return {
        "plan": plan,
        "source": doc.get("source"),
        "window": doc.get("window"),
        "team": profile.get("team"),
        "regions_as_supplied": list(profile.get("regions") or []),
        "meeting_list_source": (doc.get("filters") or {}).get("meeting_list"),
        "audit_events": doc["plan"].get("audit_events"),
        "notice_tools": {
            "heads_up": heads_up,
            "notice_log": {
                "supplied": bool(doc["notice_log"].get("supplied")),
                "entries": len(noticed),
                "matched_captured_meetings": len(noticed & captured_ids),
                "not_matching_any_captured_meeting": len(noticed - captured_ids),
            },
        },
        "meetings": {
            "captured": captured,
            "with_attendee_data": sum(1 for m in doc["meetings"] if m.get("attendees") is not None),
            "external": len(external_rows),
            "external_share": share,
            "claimed_external_share": claimed,
            "external_with_recorded_notice": len([r for r in external_rows if r["notice_recorded"]]),
            "external_without_recorded_notice": [r["note_id"] for r in without_notice],
            "attendees_unknown": [r["note_id"] for r in unknown],
            "outside_window": doc.get("meetings_outside_window", 0),
            "rows": rows,
        },
        "phone_calls": phone,
        "training": {
            "plan_fact": (
                "Basic and Business data may be used for training (anonymised) unless each user opts out."
                if plan in ("basic", "business")
                else "Enterprise: training opt-out and retention are workspace policy; training is off by default."
            ),
            "source": SOURCES["security_faq"],
            "users": len(users),
            "missing_opt_out": missing_opt_out,
            "opt_out_not_recorded": not_recorded,
        },
        "retention": [{"scope": r.get("scope"), "value": r.get("value")} for r in retention],
        "granola_statement": {"quote": GRANOLA_CONSENT_STATEMENT, "source": SOURCES["security_faq"]},
        "litigation_context": {"text": LITIGATION, "source": SOURCES["litigation"]},
        "coverage_gaps": sorted(set(gaps)),
        "findings": findings,
    }


def stdout_summary(result: dict[str, Any]) -> dict[str, Any]:
    meetings = result["meetings"]
    return {
        "plan": result["plan"],
        "captured": meetings["captured"],
        "external": meetings["external"],
        "external_share": meetings["external_share"],
        "external_with_recorded_notice": meetings["external_with_recorded_notice"],
        "external_without_recorded_notice": meetings["external_without_recorded_notice"],
        "users": result["training"]["users"],
        "users_missing_training_opt_out": len(result["training"]["missing_opt_out"]),
        "heads_up": result["notice_tools"]["heads_up"]["state"],
        "phone_calls_identifiable": result["phone_calls"]["identifiable"],
        "coverage_gaps": result["coverage_gaps"],
        "finding_codes": sorted(result["findings"]),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("receipt", help="receipt written by capture_consent.py")
    args = p.parse_args(argv)
    try:
        result = analyse(load_receipt(args.receipt))
    except ReceiptError as exc:
        print(json.dumps({"error": exc.code, "hint": exc.hint}, sort_keys=True))
        return 2
    print(json.dumps(stdout_summary(result), sort_keys=True))
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
