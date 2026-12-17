#!/usr/bin/env python3
"""Price normalised application usage records at the dated price table (offline, deterministic).

Every figure is a log-priced estimate, never a bill. Rules:
- prices come from references/price-table.json (source URL and retrieval date recorded); the table
  is flagged stale when the as-of date is more than ``stale_after_days`` after retrieval;
- batch records get the documented 50% batch discount;
- cached input uses a listed cached rate where one exists, otherwise the full input rate (an upper
  bound, flagged);
- Mistral Large is priced at both the docs price and the alternative marketing price, and the range
  is reported (research question 9);
- a model not in the table, or a retired ID, stays unpriced: unknown is never zero.

Standard library only; amounts are Decimal.
"""

from __future__ import annotations

import datetime as dt
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from load_usage import SpendError, to_decimal

PRICE_TABLE_PATH = Path(__file__).resolve().parents[1] / "references" / "price-table.json"
MILLION = Decimal(1_000_000)
THOUSAND = Decimal(1000)


def load_price_table(path: str | Path = PRICE_TABLE_PATH) -> dict[str, Any]:
    try:
        table = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise SpendError("price_table_unreadable", "references/price-table.json") from None
    if table.get("schema_version") != 1 or not isinstance(table.get("models"), dict):
        raise SpendError("price_table_unreadable", "schema_version 1 with a models object expected")
    return table


def staleness(table: dict[str, Any], as_of: dt.date) -> dict[str, Any]:
    retrieved = dt.date.fromisoformat(table["retrieved"])
    age = (as_of - retrieved).days
    limit = int(table.get("stale_after_days", 30))
    return {"retrieved": table["retrieved"], "as_of": as_of.isoformat(), "age_days": age, "stale": age > limit}


def period_fit(table: dict[str, Any], period_end_exclusive: dt.date) -> dict[str, Any]:
    """How far the table's retrieval date lies after the billed period ended.

    Staleness (above) compares the table with the as-of date only. A month long before the
    retrieval date is priced at prices that may not be the ones billed for it, so the gap between
    the period's end and the retrieval date is checked against the same ``stale_after_days``.
    """
    retrieved = dt.date.fromisoformat(table["retrieved"])
    last_day = period_end_exclusive - dt.timedelta(days=1)
    after = (retrieved - last_day).days
    limit = int(table.get("stale_after_days", 30))
    return {"period_last_day": last_day.isoformat(), "days_after_period": after, "after_period": after > limit}


def _rate(entry: dict[str, Any], key: str) -> Decimal | None:
    value = entry.get(key)
    return None if value is None else to_decimal(value, "price_table_unreadable")


def _token_cost(record: dict[str, Any], prices: dict[str, Any]) -> tuple[Decimal, bool]:
    """Cost at one price set; returns (cost, cached_rate_unlisted)."""
    rate_in = _rate(prices, "input") or Decimal(0)
    rate_out = _rate(prices, "output") or Decimal(0)
    rate_cached = _rate(prices, "cached_input")
    cached = record["cached_tokens"]
    unlisted = cached > 0 and rate_cached is None
    if rate_cached is None:
        rate_cached = rate_in
    uncached = record["prompt_tokens"] - cached
    cost = (
        Decimal(uncached) * rate_in + Decimal(cached) * rate_cached + Decimal(record["completion_tokens"]) * rate_out
    ) / MILLION
    return cost, unlisted


def price_record(record: dict[str, Any], table: dict[str, Any]) -> dict[str, Any]:
    """Return the record with ``priced``, ``cost_docs``, ``cost_alt`` and flags added."""
    out = dict(record)
    retired = set(table.get("retired_ids", {}).get("ids", []))
    entry = table["models"].get(record["model"])
    out.update(
        priced=False,
        cost_docs=None,
        cost_alt=None,
        retired_id=record["model"] in retired,
        cached_rate_unlisted=False,
        alias=False,
        has_alternative=False,
    )
    if entry is None or out["retired_id"]:
        return out
    discount = (
        to_decimal(table.get("batch_discount", "0.5"), "price_table_unreadable") if record["batch"] else Decimal(1)
    )
    if entry["unit"] == "pages":
        if record["endpoint"] != "ocr":
            return out
        cost = Decimal(record["pages"]) * to_decimal(entry["per_1000_pages"], "price_table_unreadable") / THOUSAND
        cost_alt, unlisted = cost, False
    else:
        if record["endpoint"] == "ocr":
            return out
        cost, unlisted = _token_cost(record, entry)
        alternative = entry.get("alternative")
        if isinstance(alternative, dict):
            cost_alt, _alt_unlisted = _token_cost(record, alternative)  # stated in the range note
            out["has_alternative"] = True
        else:
            cost_alt = cost
    out.update(
        priced=True,
        cost_docs=cost * discount,
        cost_alt=cost_alt * discount,
        cached_rate_unlisted=unlisted,
        alias=bool(entry.get("alias")),
    )
    return out


def price_records(records: list[dict[str, Any]], table: dict[str, Any]) -> list[dict[str, Any]]:
    return [price_record(r, table) for r in records]
