#!/usr/bin/env python3
"""Group a workspace exposure receipt's audit events into findings by risk. Offline, standard library only.

Categories (each finding cites its event IDs and ``collected_at``):

- ``external_access_grant``: ``document.access_granted`` to a grantee outside the workspace. Basis
  ``stated`` when the event says ``grantee_external``; ``inferred`` when decided by email domain.
- ``transcript_view_non_owner``: ``transcript.viewed`` by someone who is not the note's owner.
- ``data_export``: ``data_export.requested``.
- ``notes_transfer_out``: ``notes.transfer_out``; linked to an export by the same actor within 72 hours.
- ``failed_login``: ``auth.login_failed``.
- ``api_key_use``: ``workspace.public_api_key_used`` grouped by API key ID.
- ``mcp_use``: ``mcp.tool_used`` grouped by actor. MCP uses OAuth, so there is no key: actors are reported.

``--subject`` (a member ID, an email, or the SHA-256 hex of the lower-cased email, at least 16
characters) narrows the findings to events where that person is the actor, the note owner or the
grantee: the offboarding view. Settings drift is reported by ``settings_drift.py``.

Exit 0 no findings, 1 findings, 2 invalid input (a fixed error code on stdout).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from exposure_common import (  # noqa: E402
    ExposureError,
    email_hash,
    emit,
    load_receipt,
    utc,
)

RISK = {
    "external_access_grant": "high",
    "notes_transfer_out": "high",
    "data_export": "high",
    "transcript_view_non_owner": "medium",
    "failed_login": "medium",
    "api_key_use": "review",
    "mcp_use": "review",
}
ORDER = tuple(RISK)
KNOWN_TYPES = {
    "document.access_granted",
    "transcript.viewed",
    "data_export.requested",
    "notes.transfer_out",
    "auth.login_failed",
    "workspace.public_api_key_used",
    "mcp.tool_used",
    "document.viewed",
    "transcription.started",
    "transcription.ended",
    "workspace.member_added",
}
LINK_HOURS = 72
# Optional fields whose presence is reported as coverage (unconfirmed live, research question 6).
COVERAGE_FIELDS = (
    ("actor.id", lambda e: (e.get("actor") or {}).get("id")),
    ("actor.email", lambda e: (e.get("actor") or {}).get("email")),
    ("target.note_id", lambda e: (e.get("target") or {}).get("note_id")),
    ("target.note_owner_email", lambda e: _owners(e)),
    ("metadata.grantee_email", lambda e: _meta(e).get("grantee_email")),
    ("metadata.grantee_external", lambda e: _meta(e).get("grantee_external")),
    ("metadata.api_key_id", lambda e: _meta(e).get("api_key_id")),
)
FIELD_APPLIES = {
    "target.note_id": {"document.access_granted", "transcript.viewed", "document.viewed"},
    "target.note_owner_email": {"transcript.viewed", "document.access_granted"},
    "metadata.grantee_email": {"document.access_granted"},
    "metadata.grantee_external": {"document.access_granted"},
    "metadata.api_key_id": {"workspace.public_api_key_used"},
}
BAD = ("[unrecognised]", "[redacted]")


def _meta(event: dict[str, Any]) -> dict[str, Any]:
    return event.get("metadata") or {}


def _email(value: Any) -> str | None:
    return value.lower() if isinstance(value, str) and "@" in value and value not in BAD else None


def _owners(event: dict[str, Any]) -> list[str]:
    target = event.get("target") or {}
    owners = [_email(target.get("note_owner_email"))]
    owners += [_email(o) for o in target.get("note_owner_emails") or []]
    return [o for o in owners if o]


def _actor(event: dict[str, Any]) -> str:
    actor = event.get("actor") or {}
    return _email(actor.get("email")) or (actor.get("id") if actor.get("id") not in (None, *BAD) else "unknown-actor")


def _cite(event: dict[str, Any]) -> dict[str, Any]:
    return {"event_id": event["id"], "collected_at": event["collected_at"]}


def workspace_domains(events: list[dict[str, Any]], supplied: list[str]) -> tuple[list[str], str]:
    if supplied:
        return sorted({d.lower().lstrip("@") for d in supplied}), "stated (--workspace-domain)"
    domains = set()
    for event in events:
        email = _email((event.get("actor") or {}).get("email"))
        if email:
            domains.add(email.rsplit("@", 1)[1])
    return sorted(domains), "inferred (domains of audit actors, who are workspace members)"


def subject_matcher(subject: str | None):
    if not subject:
        return None
    wanted = subject.strip().lower()
    if not wanted:
        raise ExposureError("invalid_subject", "give a member ID, an email or an email hash")
    is_hash = len(wanted) >= 16 and all(c in "0123456789abcdef" for c in wanted)

    def values(event: dict[str, Any]) -> list[str]:
        actor = event.get("actor") or {}
        meta = _meta(event)
        out = [str(actor.get("id") or "").lower()]
        out += [_email(actor.get("email")) or ""]
        out += _owners(event)
        out += [_email(meta.get(k)) or "" for k in ("grantee_email", "member_email", "email", "destination_email")]
        return [v for v in out if v]

    def match(event: dict[str, Any]) -> bool:
        for value in values(event):
            if value == wanted:
                return True
            if is_hash and "@" in value and email_hash(value).startswith(wanted):
                return True
        return False

    return match


def analyse(receipt: dict[str, Any], subject: str | None = None, domains: list[str] | None = None) -> dict[str, Any]:
    events = receipt["events"]
    match = subject_matcher(subject)
    ws_domains, domain_basis = workspace_domains(events, domains or [])
    scoped = [e for e in events if match is None or match(e)]

    findings: dict[str, list[dict[str, Any]]] = {name: [] for name in ORDER}
    noise = Counter()
    unclassified: list[dict[str, Any]] = []
    type_counts = Counter(e["type"] for e in scoped)

    for event in scoped:
        etype = event["type"]
        meta = _meta(event)
        if etype == "document.access_granted":
            grantee = _email(meta.get("grantee_email"))
            if isinstance(meta.get("grantee_external"), bool):
                external, basis = meta["grantee_external"], "stated (grantee_external in the event)"
            elif grantee and ws_domains:
                external, basis = (
                    grantee.rsplit("@", 1)[1] not in ws_domains,
                    f"inferred (grantee domain vs {domain_basis})",
                )
            else:
                unclassified.append({**_cite(event), "type": etype, "reason": "grantee unknown"})
                continue
            if external:
                findings["external_access_grant"].append(
                    {
                        **_cite(event),
                        "actor": _actor(event),
                        "grantee": grantee or "not reported",
                        "note_id": (event.get("target") or {}).get("note_id"),
                        "access": meta.get("access"),
                        "basis": basis,
                    }
                )
            else:
                noise["internal_access_grant"] += 1
        elif etype == "transcript.viewed":
            owners = _owners(event)
            viewer = _email((event.get("actor") or {}).get("email"))
            if not owners or not viewer:
                unclassified.append({**_cite(event), "type": etype, "reason": "viewer or note owner not reported"})
                continue
            if viewer in owners:
                noise["transcript_view_by_owner"] += 1
            else:
                findings["transcript_view_non_owner"].append(
                    {
                        **_cite(event),
                        "actor": viewer,
                        "note_id": (event.get("target") or {}).get("note_id"),
                        "note_owners": owners,
                        "basis": "stated (actor and note owner in the event)",
                    }
                )
        elif etype == "data_export.requested":
            findings["data_export"].append(
                {
                    **_cite(event),
                    "actor": _actor(event),
                    "format": meta.get("format"),
                    "scope": meta.get("scope"),
                    "basis": "stated",
                }
            )
        elif etype == "notes.transfer_out":
            findings["notes_transfer_out"].append(
                {
                    **_cite(event),
                    "actor": _actor(event),
                    "destination": _email(meta.get("destination_email")) or "not reported",
                    "note_count": meta.get("note_count"),
                    "basis": "stated",
                }
            )
        elif etype == "auth.login_failed":
            findings["failed_login"].append(
                {
                    **_cite(event),
                    "actor": _actor(event),
                    "ip_address": meta.get("ip_address"),
                    "attempted_email": _email(meta.get("email")),
                    "basis": "stated",
                }
            )

    for transfer in findings["notes_transfer_out"]:
        linked = []
        for export in findings["data_export"]:
            hours = (utc(transfer["collected_at"]) - utc(export["collected_at"])).total_seconds() / 3600
            if export["actor"] == transfer["actor"] and 0 <= hours <= LINK_HOURS:
                linked.append({"event_id": export["event_id"], "hours_after_export": round(hours, 1)})
        if linked:
            transfer["linked_exports"] = linked
            transfer["link_basis"] = f"inferred (same actor, within {LINK_HOURS} hours)"

    findings["api_key_use"] = _grouped(
        [e for e in scoped if e["type"] == "workspace.public_api_key_used"],
        lambda e: (
            _meta(e).get("api_key_id") if _meta(e).get("api_key_id") not in (None, *BAD) else "key id not reported"
        ),
        "api_key_id",
    )
    findings["mcp_use"] = _grouped([e for e in scoped if e["type"] == "mcp.tool_used"], _actor, "actor")

    by_risk: dict[str, list[str]] = defaultdict(list)
    for name in ORDER:
        if findings[name]:
            by_risk[RISK[name]].append(name)
    totals = {
        "external_access_grants": len(findings["external_access_grant"]),
        "transcript_views_by_non_owners": len(findings["transcript_view_non_owner"]),
        "data_exports": len(findings["data_export"]),
        "notes_transfer_out": len(findings["notes_transfer_out"]),
        "failed_logins": len(findings["failed_login"]),
        "api_keys_used": len(findings["api_key_use"]),
        "api_key_use_events": sum(g["events"] for g in findings["api_key_use"]),
        "mcp_actors": len(findings["mcp_use"]),
        "mcp_use_events": sum(g["events"] for g in findings["mcp_use"]),
    }
    coverage = {}
    for name, getter in COVERAGE_FIELDS:
        applies = [e for e in scoped if name not in FIELD_APPLIES or e["type"] in FIELD_APPLIES[name]]
        present = sum(1 for e in applies if getter(e) not in (None, [], *BAD))
        coverage[name] = {"present": present, "of": len(applies)}
    coverage["event_id"] = {"present": sum(1 for e in scoped if e.get("id_reported", True)), "of": len(scoped)}

    gaps = list(receipt.get("gaps", []))
    if unclassified:
        gaps.append("events_unclassified")
    unknown = sorted(t for t in type_counts if t not in KNOWN_TYPES)
    if unknown:
        gaps.append("unknown_event_types")
    if match is not None:
        gaps.append("subject_view_excludes_workspace_settings")

    return {
        "window": receipt["window"],
        "source": receipt.get("source"),
        "audit_retention": receipt.get("audit_retention"),
        "subject": "applied" if match is not None else None,
        "events_considered": len(scoped),
        "events_in_receipt": len(events),
        "workspace_domains": {"domains": ws_domains, "basis": domain_basis},
        "totals": totals,
        "findings": findings,
        "risk_groups": {level: by_risk.get(level, []) for level in ("high", "medium", "review")},
        "noise": dict(sorted(noise.items())),
        "unclassified": unclassified,
        "event_types": dict(sorted(type_counts.items())),
        "unknown_event_types": unknown,
        "field_coverage": coverage,
        "gaps": sorted(set(gaps)),
    }


def _grouped(events: list[dict[str, Any]], key, label: str) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in events:
        groups[key(event)].append(event)
    out = []
    for name in sorted(groups, key=lambda k: (-len(groups[k]), k)):
        items = groups[name]
        row = {
            label: name,
            "events": len(items),
            "first_collected_at": items[0]["collected_at"],
            "last_collected_at": items[-1]["collected_at"],
            "citations": [_cite(e) for e in items],
            "basis": "stated",
        }
        if label == "api_key_id":
            row["actors"] = sorted({_actor(e) for e in items})
        else:
            row["tools"] = sorted({str(_meta(e).get("tool")) for e in items if _meta(e).get("tool")})
        out.append(row)
    return out


def has_findings(result: dict[str, Any]) -> bool:
    return any(result["findings"][name] for name in ORDER)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--subject", help="member ID, email, or SHA-256 hex of the email (offboarding view)")
    parser.add_argument("--workspace-domain", action="append", default=[], help="a workspace email domain (repeatable)")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return emit(ExposureError("invalid_arguments", "see --help"))
    try:
        result = analyse(load_receipt(args.receipt), args.subject, args.workspace_domain)
    except ExposureError as exc:
        return emit(exc)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if has_findings(result) else 0


if __name__ == "__main__":
    sys.exit(main())
