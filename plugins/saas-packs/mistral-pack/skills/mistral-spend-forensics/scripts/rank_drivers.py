#!/usr/bin/env python3
"""Rank spend drivers and compute savings hypotheses from priced records (offline, deterministic).

Drivers are shares of the log-priced estimate (docs prices), grouped by model, Workspace and
endpoint. Hypotheses are labelled as hypotheses: they say what might be saved if a change were made,
never what will be saved. Three kinds, as PRD section 5.3 lists them: batch eligibility, cache, and
smaller model.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

ZERO = Decimal(0)
ONE = Decimal(1)
MILLION = Decimal(1_000_000)
TOP_N = 10


def rank(priced: list[dict[str, Any]], field: str) -> list[dict[str, Any]]:
    totals: dict[str, Decimal] = {}
    request_counts: dict[str, int] = {}
    for record in priced:
        if not record["priced"]:
            continue
        key = record[field]
        totals[key] = totals.get(key, ZERO) + record["cost_docs"]
        request_counts[key] = request_counts.get(key, 0) + record["requests"]
    grand = sum(totals.values(), ZERO)
    ordered = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))[:TOP_N]
    return [
        {
            field: key,
            "estimate_docs": value,
            "share": (value / grand) if grand else ZERO,
            "requests": request_counts[key],
        }
        for key, value in ordered
    ]


def unpriced(priced: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [r for r in priced if not r["priced"]]
    models: dict[str, int] = {}
    for r in rows:
        models[r["model"]] = models.get(r["model"], 0) + r["requests"]
    return {
        "records": len(rows),
        "requests": sum(r["requests"] for r in rows),
        "retired_id_records": sum(1 for r in rows if r["retired_id"]),
        "models": [{"model": k, "requests": v} for k, v in sorted(models.items())],
    }


def _cache_hypothesis(
    priced: list[dict[str, Any]], table: dict[str, Any], batch_discount: Decimal
) -> dict[str, Any] | None:
    """Uncached input spend on models that list a cached-input rate, and the ceiling saving.

    The ceiling assumes every uncached input token could have been a cache hit (a stated share of
    1.0), which no real workload reaches; the saving at any smaller share scales linearly. Docs
    prices only. Models without a listed cached rate are left out: there is no rate to compare.
    """
    uncached_tokens = 0
    uncached_cost = ZERO
    ceiling = ZERO
    models: set[str] = set()
    for record in priced:
        if not record["priced"] or record["endpoint"] == "ocr":
            continue
        entry = table.get("models", {}).get(record["model"], {})
        if entry.get("cached_input") is None:
            continue
        rate_in = Decimal(str(entry["input"]))
        rate_cached = Decimal(str(entry["cached_input"]))
        factor = batch_discount if record["batch"] else ONE
        uncached = record["prompt_tokens"] - record["cached_tokens"]
        uncached_tokens += uncached
        uncached_cost += Decimal(uncached) * rate_in / MILLION * factor
        ceiling += Decimal(uncached) * (rate_in - rate_cached) / MILLION * factor
        models.add(record["model"])
    if not models:
        return None
    return {
        "kind": "cache",
        "label": "hypothesis",
        "basis": "uncached input tokens on models whose price table lists a cached-input rate; "
        "ceiling assumes every one of them were a cache hit, which no real workload reaches",
        "models": sorted(models),
        "uncached_input_tokens": uncached_tokens,
        "uncached_input_estimate_docs": uncached_cost,
        "assumed_cached_share": ONE,
        "ceiling_saving_docs": ceiling,
    }


def hypotheses(
    priced: list[dict[str, Any]], batch_discount: Decimal, table: dict[str, Any] | None = None
) -> list[dict[str, Any]]:
    chat = [r for r in priced if r["priced"] and r["category"] == "chat"]
    out: list[dict[str, Any]] = []
    chat_requests = sum(r["requests"] for r in chat)
    eligible = [r for r in chat if not r["batch"] and r["deferrable"] is True]
    unknown = [r for r in chat if not r["batch"] and r["deferrable"] is None]
    if chat_requests:
        eligible_requests = sum(r["requests"] for r in eligible)
        eligible_cost = sum((r["cost_docs"] for r in eligible), ZERO)
        out.append(
            {
                "kind": "batch_eligible",
                "label": "hypothesis",
                "basis": "non-batch chat requests the application labelled deferrable",
                "batch_discount": batch_discount,
                "eligible_requests": eligible_requests,
                "chat_requests": chat_requests,
                "share_of_chat_requests": Decimal(eligible_requests) / Decimal(chat_requests),
                "eligible_estimate_docs": eligible_cost,
                "hypothetical_saving_docs": eligible_cost * (Decimal(1) - batch_discount),
                "requests_with_unknown_deferrability": sum(r["requests"] for r in unknown),
            }
        )
    cache = _cache_hypothesis(priced, table, batch_discount) if table else None
    if cache:
        out.append(cache)
    large = [r for r in chat if r["has_alternative"]]
    if large:
        out.append(
            {
                "kind": "smaller_model",
                "label": "hypothesis",
                "basis": "Mistral Large spend that a smaller model might serve; quality not assessed, no saving computed",
                "large_estimate_docs": sum((r["cost_docs"] for r in large), ZERO),
                "large_requests": sum(r["requests"] for r in large),
            }
        )
    return out
