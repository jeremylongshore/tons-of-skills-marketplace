#!/usr/bin/env python3
"""Compare log-priced estimates with provider-side figures and report the unexplained gap.

Offline and deterministic. Three kinds of provider-side figure, never mixed and never called
"confirmed" by this skill:
- ``provider_reported_admin_api``: Enterprise GET /v1/admin/usage, per category and optionally per
  Workspace. Tested on synthetic fixtures only; not proven live.
- ``export_stated_unverified_format``: the Admin Panel export, whose real format is Unknown
  (research question 11).
- ``user_supplied_invoice_total``: a total the user typed in from an invoice; this skill does not
  verify it.

A gap is provider figure minus estimate. Positive means the provider shows more spend than the
application logs explain.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from load_usage import CATEGORIES

ZERO = Decimal(0)


def summarise(priced: list[dict[str, Any]]) -> dict[str, Any]:
    """Totals of priced records per category and per (workspace, category), at both price sets."""
    by_category: dict[str, dict[str, Decimal]] = {}
    by_workspace: dict[str, dict[str, dict[str, Decimal]]] = {}
    for record in priced:
        if not record["priced"]:
            continue
        category = record["category"] or "unmapped"
        for key, value in (("docs", record["cost_docs"]), ("alt", record["cost_alt"])):
            by_category.setdefault(category, {"docs": ZERO, "alt": ZERO})[key] += value
            ws = by_workspace.setdefault(record["workspace"], {})
            ws.setdefault(category, {"docs": ZERO, "alt": ZERO})[key] += value
    total = {
        "docs": sum((v["docs"] for v in by_category.values()), ZERO),
        "alt": sum((v["alt"] for v in by_category.values()), ZERO),
    }
    return {"by_category": by_category, "by_workspace": by_workspace, "total": total}


def _gap(provider: Decimal, estimate: dict[str, Decimal]) -> dict[str, Decimal]:
    return {
        "provider": provider,
        "estimate_docs": estimate["docs"],
        "estimate_alt": estimate["alt"],
        "gap_docs": provider - estimate["docs"],
        "gap_alt": provider - estimate["alt"],
    }


def by_category(provider: dict[str, Decimal], summary: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per documented category that either side reports, plus unmapped log spend."""
    rows = []
    names = [c for c in CATEGORIES if c in provider or c in summary["by_category"]]
    if "unmapped" in summary["by_category"]:
        names.append("unmapped")
    for name in names:
        if provider.get(name, ZERO) == ZERO and name not in summary["by_category"]:
            continue  # a documented category that is zero on both sides
        estimate = summary["by_category"].get(name, {"docs": ZERO, "alt": ZERO})
        row = {"category": name, **_gap(provider.get(name, ZERO), estimate)}
        row["provider_has_category"] = name in provider
        row["logs_have_category"] = name in summary["by_category"]
        rows.append(row)
    return rows


def by_workspace(
    admin_workspaces: dict[str, Any], summary: dict[str, Any], log_workspaces: set[str]
) -> list[dict[str, Any]]:
    """Per-Workspace comparison for every category the Admin API reports for that Workspace."""
    rows = []
    for workspace, body in sorted(admin_workspaces.items()):
        estimates = summary["by_workspace"].get(workspace, {})
        for category, amount in sorted(body["categories"].items()):
            if amount == ZERO and category not in estimates:
                continue
            estimate = estimates.get(category, {"docs": ZERO, "alt": ZERO})
            row = {"workspace": workspace, "category": category, **_gap(amount, estimate)}
            row["no_application_logs"] = workspace not in log_workspaces
            rows.append(row)
    return rows


def against_total(total: Decimal, summary: dict[str, Any]) -> dict[str, Decimal]:
    return _gap(total, summary["total"])
