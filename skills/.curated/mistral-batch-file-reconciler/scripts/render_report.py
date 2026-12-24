#!/usr/bin/env python3
"""Build the batch and file reconciliation report from a capture receipt and an optional ledger.

Runs classify_jobs, reconcile_ledger and file_hygiene over the receipt, then adds the proposed
cleanup list (actions a human executes, each with its consequence), what was not read, and
warnings. Every number comes from those scripts. Nothing is cancelled, deleted or resubmitted.

Usage:
  render_report.py RECEIPT [--ledger LEDGER] [--format json|markdown] [--today YYYY-MM-DD]

Exit codes: 0 nothing to act on; 1 findings to review; 2 invalid input (nothing reported).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from classify_jobs import classify  # noqa: E402
from file_hygiene import analyse  # noqa: E402
from reconcile_ledger import load_ledger, reconcile  # noqa: E402
from reconciler_common import REFERENCE, ReconcilerError, emit, load_receipt, reference_staleness  # noqa: E402

NOT_READ = [
    "file content (GET /v1/files/{id}/content is refused by the client by design)",
    "jobs and files in other Workspaces (a key sees one Workspace)",
    "conversation and library content (beta lists are counted only)",
    "ledger columns other than job_id, status and created_at",
    "job metadata and file names (kept out of the receipt; names are hashed)",
]

# (class, where the IDs come from, proposed human action, consequence)
ACTIONS = (
    (
        "past_own_timeout",
        "jobs",
        "Re-capture once. If the job is still active past its own timeout_hours, a human decides: open a "
        "Mistral support ticket, or cancel it (POST /v1/batch/jobs/{id}/cancel) outside this skill.",
        "Cancelling stops unfinished requests; requests already processed stay billed. Not reversible: "
        "a resubmission is a new, billable job.",
    ),
    (
        "timeout_unknown",
        "jobs",
        "Find the timeout_hours the job was created with (the submitting code or its logs). Do not assume "
        "the documented 24-hour default.",
        "None: read-only follow-up.",
    ),
    (
        "partial_failure",
        "jobs",
        "Review the job's error_file in the Mistral console or another approved tool (this skill never reads "
        "file content), then decide whether to resubmit only the failed requests.",
        "Resubmission is billable and creates a new job. Batch files are outside ZDR.",
    ),
    (
        "partial_failure_error_file_missing",
        "jobs",
        "Ask Mistral support for the failed requests; without an error_file they cannot be identified.",
        "None until a resubmission is chosen.",
    ),
    (
        "failed",
        "jobs",
        "Read the job's errors in the console before any resubmission.",
        "Resubmission is billable.",
    ),
    (
        "unknown_to_app",
        "ledger",
        "Find which service submitted these jobs before touching them; add them to the ledger, or cancel "
        "one only after its owner confirms.",
        "Cancel is not reversible for unfinished requests.",
    ),
    (
        "missing_at_provider",
        "ledger",
        "Check the ledger row's Workspace matches this key's Workspace and whether the job or its files "
        "were deleted; then correct the ledger.",
        "None: ledger correction only.",
    ),
    (
        "missing_at_provider_unconfirmed",
        "ledger",
        "Re-capture with a larger --max-pages and without --created-after (or add created_at to the "
        "ledger rows) before treating these as missing.",
        "None.",
    ),
    (
        "status_mismatch",
        "ledger",
        "Update the ledger from the provider status after a human check.",
        "None: ledger correction only.",
    ),
    (
        "orphaned_batch_inputs",
        "files",
        "Confirm no other system uses these files, then a human deletes them (DELETE /v1/files/{id}) outside "
        "this skill.",
        "Deletion is permanent. Until deleted, batch files stay stored and are outside ZDR.",
    ),
    (
        "orphaned_batch_outputs",
        "files",
        "Confirm the results were consumed, then a human deletes them outside this skill.",
        "Deletion is permanent; the results cannot be downloaded again.",
    ),
    (
        "no_expiry",
        "files",
        "Review retention. Files without expiry are kept until deleted; expiry (1-336 hours) is an upload "
        "parameter and this skill knows no documented way to add it later.",
        "Re-uploading with an expiry creates new file IDs that callers must pick up.",
    ),
    (
        "workspace_visibility",
        "files",
        "Confirm every member of the Workspace may read these files; user visibility is an upload-time "
        "setting (field name doc-only).",
        "Restricting means re-uploading and deleting the original: new IDs, permanent deletion.",
    ),
)


def build_report(
    receipt: dict[str, Any], receipt_sha256: str, ledger: dict[str, Any] | None, today: dt.date
) -> dict[str, Any]:
    jobs = classify(receipt)
    files = analyse(receipt)
    recon = reconcile(receipt, ledger) if ledger is not None else None
    sources = {"jobs": jobs["classes"], "files": files, "ledger": recon or {}}
    cleanup = []
    for name, where, action, consequence in ACTIONS:
        ids = sources[where].get(name) or []
        if where == "ledger" and name == "status_mismatch":
            ids = [m["id"] for m in ids]
        if ids:
            cleanup.append(
                {
                    "finding": name,
                    "ids": ids,
                    "proposed_action": action,
                    "consequence": consequence,
                    "executed_by": "human",
                }
            )
    staleness = reference_staleness(today)
    warnings = []
    if staleness["stale"]:
        warnings.append(
            f"reference_table_stale: batch and file facts were retrieved {staleness['retrieved']}, "
            f"{staleness['age_days']} days ago; re-check the sources before acting"
        )
    if not receipt.get("collection_complete"):
        warnings.append("capture_incomplete: a list hit --max-pages; missing and orphan findings are unconfirmed")
    if (receipt.get("filters") or {}).get("created_after"):
        warnings.append(
            "capture_filtered: jobs were captured with created_after; orphan findings are unconfirmed "
            "(an older job may reference a file); re-capture without --created-after before any deletion"
        )
    if ledger is None:
        warnings.append(
            "ledger_not_supplied: unknown_to_app, missing_at_provider and status_mismatch were not computed"
        )
    detail_errors = (receipt["sections"].get("job_details") or {}).get("errors") or {}
    if detail_errors:
        warnings.append(f"job_detail_reads_failed: {len(detail_errors)}")
    beta = receipt["sections"].get("beta") or {}
    return {
        "kind": "mistral-batch-file-reconciliation",
        "report_version": 1,
        "receipt_sha256": receipt_sha256,
        "source_host": receipt.get("source", {}).get("host"),
        "offline_capture": bool(receipt.get("source", {}).get("offline")),
        "as_of": receipt["window"]["as_of"],
        "window": receipt["window"],
        "scope": receipt.get("scope_note"),
        "collection_complete": bool(receipt.get("collection_complete")),
        "reference": {**staleness, "sources": REFERENCE["sources"]},
        "jobs": jobs,
        "ledger": recon if recon is not None else {"state": "not_supplied"},
        "files": files,
        "beta_counts": {
            name: {"state": block.get("state"), "count": block.get("count")} for name, block in sorted(beta.items())
        },
        "proposed_cleanup": cleanup,
        "not_read": NOT_READ,
        "warnings": warnings,
        "authority": "read-only: nothing was cancelled, deleted or resubmitted; every action above is for a human",
        "status": "needs_review" if cleanup else "nothing_to_act_on",
    }


def to_markdown(report: dict[str, Any]) -> str:
    jobs, files, ledger = report["jobs"], report["files"], report["ledger"]
    lines = [
        "# Mistral batch and file reconciliation",
        "",
        f"- As of: {report['as_of']} (host {report['source_host']}, offline capture: {report['offline_capture']})",
        f"- Collection complete: {report['collection_complete']}",
        f"- Scope: {report['scope']}",
        f"- Receipt SHA-256: `{report['receipt_sha256']}`",
        f"- Reference facts retrieved {report['reference']['retrieved']} (stale: {report['reference']['stale']})",
        "",
        "## Jobs (provider facts)",
        "",
        "| Class | Count | IDs |",
        "| --- | --- | --- |",
    ]
    for name, ids in jobs["classes"].items():
        if ids:
            lines.append(f"| {name} | {len(ids)} | {', '.join(ids)} |")
    lines += ["", "## Ledger (provider fact versus ledger claim)", ""]
    if ledger.get("state") == "not_supplied":
        lines.append("Not supplied.")
    else:
        lines += ["| Class | Count | IDs |", "| --- | --- | --- |"]
        for name in (
            "unknown_to_app",
            "missing_at_provider",
            "missing_at_provider_unconfirmed",
            "outside_capture_filter",
        ):
            lines.append(f"| {name} | {ledger['counts'][name]} | {', '.join(ledger[name]) or '-'} |")
        mismatch = ", ".join(
            f"{m['id']} ({m['ledger_status']} vs {m['provider_status']})" for m in ledger["status_mismatch"]
        )
        lines.append(f"| status_mismatch | {ledger['counts']['status_mismatch']} | {mismatch or '-'} |")
    lines += [
        "",
        "## Files",
        "",
        f"- Files: {files['total_files']}, {files['total_bytes']} bytes",
        f"- No expiry: {files['no_expiry_count']} files, {files['no_expiry_bytes']} bytes",
        f"- Workspace visibility: {', '.join(files['workspace_visibility']) or '-'} ({files['workspace_visibility_bytes']} bytes)",
        f"- Orphaned batch inputs (inferred): {', '.join(files['orphaned_batch_inputs']) or '-'} "
        f"({files['orphaned_batch_inputs_bytes']} bytes)",
        f"- Orphaned batch outputs (inferred): {', '.join(files['orphaned_batch_outputs']) or '-'}",
    ]
    if files.get("orphaned_batch_files_unconfirmed"):
        lines.append(
            f"- Orphan candidates, unconfirmed (job list incomplete or filtered): {', '.join(files['orphaned_batch_files_unconfirmed'])}"
        )
    for name, block in report["beta_counts"].items():
        lines.append(f"- Beta {name} (counted only, ZDR-excluded storage): {block['count']} ({block['state']})")
    lines += [
        "",
        "## Proposed cleanup (a human executes; nothing was changed)",
        "",
    ]
    for item in report["proposed_cleanup"]:
        lines.append(
            f"- **{item['finding']}** ({', '.join(item['ids'])}): {item['proposed_action']} "
            f"Consequence: {item['consequence']}"
        )
    if not report["proposed_cleanup"]:
        lines.append("- Nothing to act on.")
    lines += ["", "## Not read", ""] + [f"- {item}" for item in report["not_read"]]
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report["warnings"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt")
    parser.add_argument("--ledger", help="the application's job ledger (CSV or JSON)")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--today", help="date for the reference staleness check (default: today, UTC)")
    args = parser.parse_args(argv)
    try:
        today = dt.date.fromisoformat(args.today) if args.today else dt.datetime.now(dt.timezone.utc).date()
    except ValueError:
        return emit(ReconcilerError("invalid_time", "--today must be YYYY-MM-DD"))
    try:
        receipt, digest = load_receipt(args.receipt)
        ledger = load_ledger(args.ledger) if args.ledger else None
        report = build_report(receipt, digest, ledger, today)
    except ReconcilerError as exc:
        return emit(exc)
    if args.format == "markdown":
        sys.stdout.write(to_markdown(report))
    else:
        print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["proposed_cleanup"] else 0


if __name__ == "__main__":
    sys.exit(main())
