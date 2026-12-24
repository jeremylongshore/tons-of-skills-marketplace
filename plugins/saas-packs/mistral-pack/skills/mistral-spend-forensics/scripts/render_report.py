#!/usr/bin/env python3
"""Build the Mistral spend report: log-priced estimates, provider-side figures, gaps, drivers.

Runs load_usage -> price_usage -> reconcile -> rank_drivers over supplied evidence, offline. Every
number in the report is computed here; nothing is estimated by hand.

Inputs:
  --app-logs FILE        application usage log, JSON Lines (required)
  --receipt FILE         capture_spend.py receipt (Enterprise Admin API figures, probe state)
  --export FILE          Admin Panel usage export CSV (format Unknown, research question 11)
  --invoice-total N      an invoice total the user read off the bill (not verified here)
  --month M --year Y     the calendar month (taken from the receipt when one is given)

The report never states a confirmed total: Admin API figures are "provider-reported, not proven
live", export figures are "format unverified", the invoice total is "user-supplied", and the
application-side figure is an estimate.

Exit codes: 0 report written, nothing needs attention; 1 report written with findings that need
attention (for example an unexplained gap); 2 refused (a fixed error code on stdout, nothing
written).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import load_usage  # noqa: E402
import price_usage  # noqa: E402
import rank_drivers  # noqa: E402
import reconcile  # noqa: E402

CENT = Decimal("0.01")
SHARE = Decimal("0.0001")
TOLERANCE = Decimal("0.01")
NOT_READ_ALWAYS = (
    "beta billing reads /v1/billing/* (research question 2 open: not used as evidence)",
    "Studio console and Admin Panel views (UI only)",
)
LABELS = {
    "provider_reported_admin_api": "Provider-reported by the Enterprise Admin API; fixture-tested, not proven live",
    "export_stated_unverified_format": "Stated by an Admin Panel export whose format is Unknown (research question 11); not a confirmed total",
    "user_supplied_invoice_total": "Invoice total supplied by the user; not verified by this skill",
    "estimate_log_priced": "Estimate: application logs priced at the dated price table; not a bill",
}
INFO_FINDINGS = {
    "alias_priced_at_current_target",
    "enterprise_not_proven_live",
    "export_format_unverified",
    "out_of_window_records",
    "large_price_conflict",
    "export_rows_other_months",
}


def money(value: Decimal) -> str:
    return str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def share(value: Decimal) -> str:
    return str(value.quantize(SHARE, rounding=ROUND_HALF_UP))


def jsonable(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: jsonable(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [jsonable(v, key) for v in value]
    if isinstance(value, Decimal):
        is_ratio = key.startswith("share") or key.endswith("_share") or key == "batch_discount"
        return share(value) if is_ratio else money(value)
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--app-logs", required=True)
    parser.add_argument("--receipt")
    parser.add_argument("--export")
    parser.add_argument("--invoice-total")
    parser.add_argument("--invoice-currency", default="USD")
    parser.add_argument("--month", type=int)
    parser.add_argument("--year", type=int)
    parser.add_argument("--as-of", help="YYYY-MM-DD used for price-table staleness (default: today, UTC)")
    parser.add_argument("--price-table", default=str(price_usage.PRICE_TABLE_PATH))
    parser.add_argument("--out-json", help="write the JSON report here (mode 0600) instead of stdout")
    parser.add_argument("--out-md", help="also write a Markdown rendering (mode 0600)")
    parser.add_argument("--force", action="store_true", help="replace existing output files")
    return parser


def finding(code: str, **detail: Any) -> dict[str, Any]:
    return {"code": code, "severity": "info" if code in INFO_FINDINGS else "attention", **detail}


def comparison(
    source: str, rows: list[dict[str, Any]] | None = None, total: dict[str, Any] | None = None
) -> dict[str, Any]:
    entry: dict[str, Any] = {"source": source, "label": LABELS[source]}
    if rows is not None:
        entry["by_category"] = rows
    if total is not None:
        entry["total"] = total
    return entry


def analyse(args: argparse.Namespace, as_of: dt.date) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    receipt = load_usage.load_receipt(args.receipt) if args.receipt else None
    year, month = args.year, args.month
    if receipt:
        if (year is not None and year != receipt["year"]) or (month is not None and month != receipt["month"]):
            raise load_usage.SpendError("period_mismatch", "--month/--year differ from the receipt's period")
        year, month = receipt["year"], receipt["month"]
    if year is None or month is None:
        raise load_usage.SpendError("period_missing", "give --month and --year, or a receipt")
    start, end = load_usage.month_window(year, month)

    table = price_usage.load_price_table(args.price_table)
    currency = table.get("currency", "USD")
    stale = price_usage.staleness(table, as_of)
    if stale["stale"]:
        findings.append(finding("price_table_stale", age_days=stale["age_days"]))
    fit = price_usage.period_fit(table, end.date())
    if fit["after_period"]:
        findings.append(
            finding(
                "price_table_after_period",
                retrieved=stale["retrieved"],
                period_last_day=fit["period_last_day"],
                days_after_period=fit["days_after_period"],
                hint="prices retrieved long after the month ended may not be the ones billed for it",
            )
        )
    if as_of < end.date():
        findings.append(finding("period_not_closed", hint="the month had not ended on the as-of date"))

    logs = load_usage.load_app_logs(args.app_logs, year, month)
    if logs["invalid_records"]:
        findings.append(finding("invalid_log_records", count=logs["invalid_records"], lines=logs["invalid_lines"]))
    if logs["out_of_window_records"]:
        findings.append(finding("out_of_window_records", count=logs["out_of_window_records"]))
    priced = price_usage.price_records(logs["records"], table)
    summary = reconcile.summarise(priced)
    missing = rank_drivers.unpriced(priced)
    if missing["records"]:
        findings.append(finding("unpriced_model_records", records=missing["records"], requests=missing["requests"]))
    if missing["retired_id_records"]:
        findings.append(finding("retired_model_id_in_logs", records=missing["retired_id_records"]))
    if any(r["cached_rate_unlisted"] for r in priced):
        findings.append(finding("cached_rate_unlisted", hint="cached tokens priced at the full input rate"))
    if any(r["priced"] and r["alias"] for r in priced):
        findings.append(finding("alias_priced_at_current_target", hint="-latest aliases priced at the table's target"))
    if any(r["priced"] and r["has_alternative"] for r in priced):
        findings.append(
            finding("large_price_conflict", hint="Large priced at docs and marketing prices; see estimate range")
        )

    comparisons: list[dict[str, Any]] = []
    log_workspaces = {r["workspace"] for r in logs["records"]}
    evidence_path = "log_only"
    if receipt:
        evidence_path = receipt["path"]
        if not receipt["collection_complete"]:
            findings.append(finding("capture_incomplete", hint="re-run capture_spend.py; figures may be partial"))
        if receipt["standard_state"] != "ok":
            findings.append(finding("standard_key_state", state=receipt["standard_state"]))
        if receipt["admin"]:
            org = receipt["admin"]["organization"]
            if org["currency"] != currency:
                raise load_usage.SpendError(
                    "currency_mismatch", f"Admin API currency is not {currency}; no conversion is attempted"
                )
            findings.append(finding("enterprise_not_proven_live"))
            if org["unrecognised_fields"]:
                findings.append(finding("admin_unrecognised_fields", fields=org["unrecognised_fields"][:20]))
            scopes = [("organization", org)] + sorted(receipt["admin"]["workspaces"].items())
            for scope, body in scopes:
                if body["compat_fields_nonzero"]:
                    findings.append(
                        finding(
                            "admin_compat_field_nonzero",
                            scope=scope,
                            fields=body["compat_fields_nonzero"],
                            hint="documented as always empty or 0; this spend is not in any figure here",
                        )
                    )
            rows = reconcile.by_category(org["categories"], summary)
            entry = comparison(
                "provider_reported_admin_api",
                rows,
                reconcile.against_total(sum(org["categories"].values(), Decimal(0)), summary),
            )
            if receipt["admin"]["workspaces"]:
                ws_rows = reconcile.by_workspace(receipt["admin"]["workspaces"], summary, log_workspaces)
                entry["by_workspace"] = ws_rows
                if not log_workspaces & set(receipt["admin"]["workspaces"]):
                    # The log labels are not Workspace IDs (key labels or names, say): every
                    # Workspace would look log-less, so one finding replaces the misleading ones.
                    findings.append(
                        finding(
                            "workspace_labels_unmatched",
                            count=len(receipt["admin"]["workspaces"]),
                            hint="no log workspace label equals a captured Workspace ID; "
                            "log the Workspace ID in the workspace field",
                        )
                    )
                else:
                    for name in sorted({r["workspace"] for r in ws_rows if r["no_application_logs"]}):
                        findings.append(finding("workspace_without_logs", workspace=name))
            comparisons.append(entry)
    if args.export:
        export = load_usage.load_export(args.export, year, month)
        if export["currency"] not in (None, currency):
            raise load_usage.SpendError(
                "currency_mismatch", f"export currency is not {currency}; no conversion is attempted"
            )
        findings.append(finding("export_format_unverified"))
        if export["rows_for_other_months"]:
            findings.append(finding("export_rows_other_months", count=export["rows_for_other_months"]))
        rows = reconcile.by_category(export["categories"], summary)
        comparisons.append(
            comparison(
                "export_stated_unverified_format",
                rows,
                reconcile.against_total(sum(export["categories"].values(), Decimal(0)), summary),
            )
        )
    if args.invoice_total is not None:
        if args.invoice_currency != currency:
            raise load_usage.SpendError(
                "currency_mismatch", f"invoice currency is not {currency}; no conversion is attempted"
            )
        total = load_usage.to_decimal(args.invoice_total, "invalid_invoice_total")
        if total < 0:
            raise load_usage.SpendError("invalid_invoice_total", "must not be negative")
        comparisons.append(comparison("user_supplied_invoice_total", total=reconcile.against_total(total, summary)))
    if not comparisons:
        findings.append(
            finding("no_provider_figure", hint="supply --invoice-total; without it only the estimate exists")
        )

    for entry in comparisons:
        rows = entry.get("by_category", [])
        for row in rows:
            if row["provider_has_category"] and not row["logs_have_category"]:
                findings.append(
                    finding("provider_category_not_in_logs", source=entry["source"], category=row["category"])
                )
            elif row["logs_have_category"] and abs(row["gap_docs"]) >= TOLERANCE:
                findings.append(
                    finding("category_gap", source=entry["source"], category=row["category"], gap_docs=row["gap_docs"])
                )
        gap = entry["total"]["gap_docs"]
        if abs(gap) >= TOLERANCE:
            findings.append(
                finding("unexplained_gap", source=entry["source"], gap_docs=gap, gap_alt=entry["total"]["gap_alt"])
            )

    estimate = {
        "label": LABELS["estimate_log_priced"],
        "price_table": {"source_url": table["source_url"], **stale},
        "by_category": {k: v for k, v in sorted(summary["by_category"].items())},
        "ocr_pages": sum(r["pages"] for r in priced if r["priced"] and r["endpoint"] == "ocr"),
        "total_docs": summary["total"]["docs"],
        "total_alt": summary["total"]["alt"],
        "period_fit": fit,
        "range_note": "total_alt prices Mistral Large at https://mistral.ai/pricing (research question 9), which lists no cached rate, so cached Large tokens are priced there at its full input rate; other models are identical",
        "records_priced": sum(1 for r in priced if r["priced"]),
        "records_unpriced": missing["records"],
    }
    drivers = {
        "by_model": rank_drivers.rank(priced, "model"),
        "by_workspace": rank_drivers.rank(priced, "workspace"),
        "by_endpoint": rank_drivers.rank(priced, "endpoint"),
        "unpriced": missing,
    }
    discount = load_usage.to_decimal(table.get("batch_discount", "0.5"), "price_table_unreadable")
    sources_read = ["application usage log"]
    if receipt:
        sources_read.append("capture receipt (" + ("Enterprise Admin API" if receipt["admin"] else "probe only") + ")")
    if args.export:
        sources_read.append("Admin Panel export (format unverified)")
    if args.invoice_total is not None:
        sources_read.append("user-supplied invoice total")
    not_read = list(NOT_READ_ALWAYS)
    if not (receipt and receipt["admin"]):
        not_read.insert(0, "Enterprise Admin API usage (no admin capture in this run)")
    findings.sort(key=lambda f: (f["severity"] != "attention", f["code"]))
    return {
        "report_kind": "mistral-spend-forensics",
        "schema_version": 1,
        "period": {
            "year": year,
            "month": month,
            "start": start.date().isoformat(),
            "end_exclusive": end.date().isoformat(),
        },
        "currency": currency,
        "evidence": {
            "path": evidence_path,
            "read": sources_read,
            "not_read": not_read,
            "app_logs_sha256": logs["sha256"],
            "receipt_sha256": receipt["sha256"] if receipt else None,
            "collection_complete": receipt["collection_complete"] if receipt else None,
            "standard_key_state": receipt["standard_state"] if receipt else "not_probed",
            "admin_state": receipt["admin_state"] if receipt else "not_probed",
            "records_read": len(logs["records"]),
        },
        "confirmed_total": None,
        "confirmed_total_note": "This skill never states a confirmed total; compare the figures below by their labels.",
        "estimate": estimate,
        "comparisons": comparisons,
        "drivers": drivers,
        "hypotheses": rank_drivers.hypotheses(priced, discount, table),
        "findings": findings,
    }


def _md_table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    r = jsonable(report)
    p = r["period"]
    est = r["estimate"]
    out = [f"# Mistral spend report: {p['year']}-{p['month']:02d}", ""]
    out += [f"Evidence path: `{r['evidence']['path']}`. Currency: {r['currency']}. No confirmed total is stated.", ""]
    out += ["## Estimate (log-priced, not a bill)", ""]
    out += [
        f"Price table: {est['price_table']['source_url']}, retrieved {est['price_table']['retrieved']}"
        f" ({est['price_table']['age_days']} days before {est['price_table']['as_of']}"
        f"{', STALE' if est['price_table']['stale'] else ''}).",
        "",
    ]
    out += _md_table(
        ["Category", "Docs prices", "Large at marketing price"],
        [[k, v["docs"], v["alt"]] for k, v in est["by_category"].items()]
        + [["**total**", est["total_docs"], est["total_alt"]]],
    )
    for entry in r["comparisons"]:
        out += ["", f"## {entry['label']}", ""]
        if "by_category" in entry:
            out += _md_table(
                ["Category", "Provider side", "Estimate", "Gap (docs)", "Gap (Large alt)"],
                [
                    [row["category"], row["provider"], row["estimate_docs"], row["gap_docs"], row["gap_alt"]]
                    for row in entry["by_category"]
                ],
            )
            out.append("")
        if "by_workspace" in entry:
            out += _md_table(
                ["Workspace", "Category", "Provider side", "Estimate", "Gap (docs)", "Logs present"],
                [
                    [
                        row["workspace"],
                        row["category"],
                        row["provider"],
                        row["estimate_docs"],
                        row["gap_docs"],
                        "no" if row["no_application_logs"] else "yes",
                    ]
                    for row in entry["by_workspace"]
                ],
            )
            out.append("")
        t = entry["total"]
        out.append(
            f"Total: provider side {t['provider']}, estimate {t['estimate_docs']} (Large alt {t['estimate_alt']}), "
            f"gap {t['gap_docs']} (Large alt {t['gap_alt']})."
        )
    out += ["", "## Drivers (share of the estimate, docs prices)", ""]
    out += _md_table(
        ["Model", "Estimate", "Share", "Requests"],
        [[d["model"], d["estimate_docs"], d["share"], str(d["requests"])] for d in r["drivers"]["by_model"]],
    )
    out += ["", "## Hypotheses (not facts)", ""]
    for raw, h in zip(report["hypotheses"], r["hypotheses"]):
        if h["kind"] == "batch_eligible":
            rate = (raw["batch_discount"] * 100).normalize()
            out.append(
                f"- Batch: {h['eligible_requests']} of {h['chat_requests']} chat requests ({h['share_of_chat_requests']}) "
                f"are labelled deferrable; at the {rate:f}% batch discount they might cost "
                f"{h['hypothetical_saving_docs']} less."
            )
        elif h["kind"] == "cache":
            out.append(
                f"- Cache: {h['uncached_input_tokens']} uncached input tokens on {', '.join(h['models'])} cost "
                f"{h['uncached_input_estimate_docs']}; if every one were a cache hit (a ceiling no real workload "
                f"reaches) they might cost {h['ceiling_saving_docs']} less."
            )
        else:
            out.append(
                f"- Smaller model: Mistral Large accounts for {h['large_estimate_docs']} of the estimate; "
                "quality on a smaller model is untested, so no saving is computed."
            )
    out += ["", "## Findings", ""]
    detail_keys = (
        "source",
        "category",
        "workspace",
        "state",
        "count",
        "records",
        "requests",
        "age_days",
        "days_after_period",
        "scope",
        "gap_docs",
        "gap_alt",
    )
    for f in r["findings"]:
        detail = ", ".join(f"{k} {f[k]}" for k in detail_keys if k in f)
        out.append(f"- `{f['code']}` ({f['severity']})" + (f": {detail}" if detail else ""))
    if not r["findings"]:
        out.append("- none")
    out += ["", "Not read: " + "; ".join(r["evidence"]["not_read"]) + "."]
    return "\n".join(out) + "\n"


def check_output(path: Path, force: bool) -> None:
    """Refuse an output path before anything is written (exit 2 means nothing written)."""
    if path.exists() or path.is_symlink():
        if not force:
            raise load_usage.SpendError("output_exists", "choose a new path or pass --force")
        if path.is_symlink() or not path.is_file():
            raise load_usage.SpendError("output_not_regular_file", "output must be a regular file path")


def write_private(path: Path, data: str, force: bool) -> None:
    check_output(path, force)
    if path.exists():
        path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except OSError as exc:
        raise load_usage.SpendError("output_not_writable", type(exc).__name__) from None
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(data)
    os.chmod(path, 0o600)


def main(argv: list[str] | None = None, today: dt.date | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        as_of = dt.date.fromisoformat(args.as_of) if args.as_of else (today or dt.datetime.now(dt.timezone.utc).date())
    except ValueError:
        print(json.dumps({"error": "invalid_as_of", "hint": "use YYYY-MM-DD"}))
        return 2
    try:
        report = analyse(args, as_of)
        text = json.dumps(jsonable(report), indent=2, sort_keys=False) + "\n"
        outputs = [Path(p) for p in (args.out_json, args.out_md) if p]
        if len(outputs) == 2 and outputs[0].resolve() == outputs[1].resolve():
            raise load_usage.SpendError("output_paths_identical", "--out-json and --out-md must differ")
        for path in outputs:
            check_output(path, args.force)
        markdown = render_markdown(report) if args.out_md else ""
        if args.out_json:
            write_private(Path(args.out_json), text, args.force)
        if args.out_md:
            try:
                write_private(Path(args.out_md), markdown, args.force)
            except load_usage.SpendError:
                if args.out_json:
                    Path(args.out_json).unlink(missing_ok=True)  # keep "exit 2: nothing written"
                raise
    except load_usage.SpendError as exc:
        print(json.dumps(exc.as_dict(), sort_keys=True))
        return 2
    if not args.out_json:
        sys.stdout.write(text)
    attention = any(f["severity"] == "attention" for f in report["findings"])
    return 1 if attention else 0


if __name__ == "__main__":
    sys.exit(main())
