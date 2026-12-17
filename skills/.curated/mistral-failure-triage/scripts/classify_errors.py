#!/usr/bin/env python3
"""Classify every response in a mistral-failure-triage receipt against Mistral's documented errors.

Reads the receipt written by ``capture_triage.py`` and maps each record's (HTTP status, Mistral
``code``) pair, plus the Free-mode rate-limit header, to a named class with:

- ``owner``: ``ours`` (our key, budget, limit or request), ``mistral`` (provider capacity or
  outage) or ``unknown`` (no documented basis for either);
- ``basis``: ``documented_code`` (the pair is in Mistral's error glossary), ``status_only`` (no
  code, or a code the glossary does not define) or ``issue_reported_undocumented`` (400/3740,
  seen in SDK issues but absent from the docs);
- ``confirmed``: true only when the basis is a documented code;
- ``next_action``: a fixed, read-only next step for a human.

No network calls. Output is JSON on stdout: classes with counts and the reference table's age.
No message, prompt, completion or key ever reaches the output. Exit 0 ok, 2 on a bad receipt.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import mistral_api as api  # noqa: E402

RECEIPT_KIND = "mistral-failure-triage"
SCHEMA_VERSION = 1
MAX_RECEIPT_BYTES = 128 * 1024 * 1024

REFERENCE_TABLE = {
    "source": "https://docs.mistral.ai/resources/error-glossary",
    "retrieved": "2026-12-16",
    "stale_after_days": 30,
}

# The `type` the error glossary pairs with each (status, code); a different type is reported as a
# cross-check mismatch, never used to reclassify. None means the glossary gives no type.
EXPECTED_TYPE: dict[tuple[int, str], str | None] = {
    (400, "1500"): "invalid_model",
    (400, "3730"): None,
    (402, "2300"): "billing_customer_monthly_spending_limit_reached",
    (402, "2302"): "billing_payment_failure",
    (402, "2303"): "billing_api_budget_exhausted",
    (402, "2304"): "billing_vibe_budget_exhausted",
    (402, "2306"): None,
    (402, "2308"): "billing_wallet_depleted",
    (402, "2309"): "billing_spend_limit_org",
    (402, "2310"): "billing_spend_limit_workspace",
    (402, "2311"): "billing_spend_limit_user_group",
    (402, "2312"): "billing_spend_limit_user",
    (402, "2313"): "billing_spend_limit_api_key",
    (402, "2314"): "billing_no_api_budget_configured",
    (403, "2305"): "billing_organization_inactive",
    (403, "2306"): "billing_api_tier_pending",
    (403, "2307"): "billing_spend_check_denied",
    (429, "1300"): "rate_limited",
    (429, "3505"): "backend_out_of_capacity",
    (429, "3801"): "backend_out_of_capacity",
    (503, "3505"): "internal_server_error",
    (503, "3801"): "internal_server_error",
    (500, "1000"): "internal_server_error",
    (503, "1000"): "internal_server_error",
    (503, "3800"): "internal_server_error",
}

# Observed in client-python issue 485, absent from the docs (research 002, section 3).
UNDOCUMENTED_REPORTED = {(400, "3740"): ("ocr_document_rejected_undocumented", "OCR rejected a document (code 3740)")}

SPEND = "the error message names the limit and when it resets; a person with the right role raises it or waits"
CLASS_TABLE: dict[str, tuple[str, str]] = {
    # name: (owner, next action). Every action is for a human; this skill changes nothing.
    "rate_limited_own_limit": (
        "ours",
        "Our Organization's per-model rate limit (shared by every Workspace and key). Lower concurrency "
        "and honour Retry-After; an Organization admin reviews the limit in the Admin Panel.",
    ),
    "free_mode_no_api_budget": (
        "ours",
        "Free mode: the limit is 0, so raising it cannot help. A billing admin enables pay-as-you-go or a plan.",
    ),
    "no_api_budget": ("ours", "No API budget on this Organization. A billing admin enables pay-as-you-go or Pro."),
    "api_budget_exhausted": ("ours", "Included API budget used up. A billing admin enables pay-as-you-go."),
    "vibe_budget_exhausted": ("ours", "The plan's Vibe Code budget is used up. A billing admin reviews the plan."),
    "wallet_depleted": ("ours", "Prepaid credits are used up. A billing admin tops up credits."),
    "monthly_spending_limit_reached": (
        "ours",
        "Monthly overage cap reached. An Admin or Billing role reviews the cap.",
    ),
    "payment_failure": ("ours", "A recent invoice payment failed. A billing admin fixes the payment method."),
    "organization_has_no_plan": ("ours", "This non-personal Organization has no plan. A billing admin chooses one."),
    "spend_limit_organization": ("ours", "Organization spending limit reached: " + SPEND + "."),
    "spend_limit_workspace": ("ours", "Workspace spending limit reached: " + SPEND + "."),
    "spend_limit_user_group": ("ours", "User-group spending limit reached: " + SPEND + "."),
    "spend_limit_user": ("ours", "User spending limit reached: " + SPEND + "."),
    "spend_limit_api_key": ("ours", "API-key spending limit reached: " + SPEND + "."),
    "organization_inactive": ("ours", "Organization inactive. An Organization admin contacts Mistral billing."),
    "api_tier_pending": ("ours", "API tier activation pending. Wait for activation or contact Mistral billing."),
    "spend_check_denied": (
        "ours",
        "Billing spend check denied (for example a dispute). A billing admin contacts Mistral.",
    ),
    "payment_required": (
        "ours",
        "A 402 with a code the glossary does not define. Read the message in the original log.",
    ),
    "invalid_api_key": ("ours", "Key missing, wrong, expired or revoked. The key owner checks it in the console."),
    "forbidden": ("ours", "This key cannot use that resource. Check the key's Workspace and the model's availability."),
    "invalid_model": (
        "ours",
        "Unknown, misspelled or retired model ID. Run the drift auditor; switch to the documented replacement.",
    ),
    "ocr_too_many_pages": ("ours", "OCR document over the page limit (1,000 pages for a PDF). Split the document."),
    "bad_request": ("ours", "Request rejected with no documented code. Inspect the request shape in the original log."),
    "validation_error": ("ours", "Request parameters rejected (422). Inspect the request shape in the original log."),
    "backend_out_of_capacity": (
        "mistral",
        "Mistral-side capacity for this model, not our limit. Back off, retry later or fall back to another "
        "model; check the status page.",
    ),
    "service_unavailable": ("mistral", "Mistral service unavailable. Back off and check the status page."),
    "server_error": ("mistral", "Mistral-side failure with no documented code. Back off and check the status page."),
    "rate_limited_unclassified": (
        "unknown",
        "A 429 with no documented code: cannot tell our limit from provider capacity. Capture the error body.",
    ),
    "ocr_document_rejected_undocumented": (
        "unknown",
        "Code 3740 is reported in SDK issues but not documented. Check the PDF and report it to Mistral support.",
    ),
    "not_found": ("unknown", "Endpoint or resource absent. Check the base URL, region and path."),
    "http_error": ("unknown", "Unexpected HTTP status. Inspect the original log."),
}


class ReceiptError(Exception):
    """A fixed, content-free reason the receipt cannot be analysed."""


def utc(value: str) -> dt.datetime:
    moment = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("timestamp without timezone")
    return moment.astimezone(dt.timezone.utc)


def iso(moment: dt.datetime) -> str:
    return moment.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_receipt(path: str | Path) -> dict[str, Any]:
    file = Path(path)
    try:
        if file.stat().st_size > MAX_RECEIPT_BYTES:
            raise ReceiptError("receipt-too-large")
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise ReceiptError("receipt-unreadable") from None
    validate_receipt(data)
    return data


def validate_receipt(data: Any) -> None:
    if not isinstance(data, dict) or data.get("receipt_kind") != RECEIPT_KIND:
        raise ReceiptError("not-a-triage-receipt")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ReceiptError("unsupported-schema-version")
    window = data.get("window")
    if not isinstance(window, dict):
        raise ReceiptError("window-missing")
    try:
        start, end = utc(window["start"]), utc(window["end"])
    except (KeyError, ValueError, TypeError):
        raise ReceiptError("window-invalid") from None
    if end <= start:
        raise ReceiptError("window-invalid")
    records = data.get("records")
    if not isinstance(records, list):
        raise ReceiptError("records-missing")
    for record in records:
        if not isinstance(record, dict) or type(record.get("status")) is not int:
            raise ReceiptError("record-invalid")
        try:
            moment = utc(record.get("ts"))
        except (ValueError, TypeError):
            raise ReceiptError("record-invalid") from None
        if not start <= moment < end:
            raise ReceiptError("record-outside-window")


def classify_record(record: dict[str, Any]) -> dict[str, Any]:
    """Class, owner, basis and confirmation for one normalised record. 2xx returns class ``ok``."""
    status = record["status"]
    code = record.get("code")
    if 200 <= status < 300:
        return {"class": "ok", "owner": None, "basis": None, "confirmed": None, "type_mismatch": False}
    if code is not None and (status, code) in UNDOCUMENTED_REPORTED:
        name = UNDOCUMENTED_REPORTED[(status, code)][0]
        owner = CLASS_TABLE[name][0]
        return {
            "class": name,
            "owner": owner,
            "basis": "issue_reported_undocumented",
            "confirmed": False,
            "type_mismatch": False,
        }
    verdict = api.classify_error(status, code, record.get("rate_limit_headers") or {})
    name = verdict["name"]
    owner = CLASS_TABLE.get(name, ("unknown", ""))[0]
    documented = bool(verdict["documented"]) and code is not None
    expected = EXPECTED_TYPE.get((status, code)) if code is not None else None
    record_type = record.get("type")
    mismatch = bool(documented and expected and record_type and record_type != expected)
    out = {
        "class": name,
        "owner": owner,
        "basis": "documented_code" if documented else "status_only",
        "confirmed": documented,
        "type_mismatch": mismatch,
    }
    if "spend_limit_scope" in verdict:
        out["spend_limit_scope"] = verdict["spend_limit_scope"]
    return out


def reference_age(receipt: dict[str, Any]) -> dict[str, Any]:
    """Age of the error table at capture time; stale past 30 days (PRD section 6 item 7)."""
    out = dict(REFERENCE_TABLE)
    captured = (receipt.get("capture") or {}).get("finished_at")
    try:
        age = (utc(captured).date() - dt.date.fromisoformat(REFERENCE_TABLE["retrieved"])).days
    except (TypeError, ValueError):
        out.update({"age_days": None, "stale": None})
        return out
    out.update({"age_days": age, "stale": age > REFERENCE_TABLE["stale_after_days"]})
    return out


def classify(receipt: dict[str, Any]) -> dict[str, Any]:
    classes: dict[str, dict[str, Any]] = {}
    ok = 0
    for record in sorted(receipt["records"], key=lambda r: utc(r["ts"])):
        verdict = classify_record(record)
        if verdict["class"] == "ok":
            ok += 1
            continue
        entry = classes.setdefault(
            verdict["class"],
            {
                "class": verdict["class"],
                "owner": verdict["owner"],
                "basis": verdict["basis"],
                "confirmed": verdict["confirmed"],
                "http_codes": {},
                "count": 0,
                "first_at": record["ts"],
                "type_mismatches": 0,
                "next_action": CLASS_TABLE.get(verdict["class"], ("unknown", "Inspect the original log."))[1],
            },
        )
        if "spend_limit_scope" in verdict:
            entry["spend_limit_scope"] = verdict["spend_limit_scope"]
        pair = f"{record['status']}/{record.get('code') or '-'}"
        entry["http_codes"][pair] = entry["http_codes"].get(pair, 0) + 1
        entry["count"] += 1
        entry["type_mismatches"] += int(verdict["type_mismatch"])
        if verdict["basis"] != entry["basis"]:  # same class reached by a documented and an undocumented path
            entry["basis"] = "mixed"
            entry["confirmed"] = False
    ordered = sorted(classes.values(), key=lambda c: (-c["count"], c["class"]))
    for entry in ordered:
        entry["http_codes"] = dict(sorted(entry["http_codes"].items()))
    return {
        "records": len(receipt["records"]),
        "ok": ok,
        "errors": sum(c["count"] for c in ordered),
        "classes": ordered,
        "reference_table": reference_age(receipt),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt", help="receipt JSON written by capture_triage.py")
    args = parser.parse_args(argv)
    try:
        receipt = load_receipt(args.receipt)
    except ReceiptError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(classify(receipt), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
