# ADR: langfuse-cost-forensics: read-only v2 capture, offline arithmetic, withheld totals

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-15
**Status:** Accepted

## Context

A cost figure is only useful if the reader knows what population it covers. Langfuse
records cost per observation, and that value can be ingested, inferred from a model price
definition, explicitly zero, or missing. The Observations API v2 returns cost only when
the `usage` field group is requested, pages with an opaque `meta.cursor`, and shares a
per-organization rate limit (Hobby 30 requests a minute). The Metrics API v2 can sum cost
server-side but allows only 100 queries a day on Hobby. Langfuse Cloud removed the v1
`/traces` and `/observations` reads on 2026-11-16.

Version 2.0 of this skill audited a supplied receipt well but gave no way to produce one,
which fails rule 2a of the operator skill standard (843).

## Decision

1. **Probe, then capture, then analyse, as three separate steps.** `capture-costs.py`
   first calls `GET /api/public/projects` and stops on any failure with a fixed code. It
   then reads only `GET /api/public/v2/observations` for an explicit closed window and
   writes the native pages unchanged, so the analyzer sees exactly what Langfuse returned.
2. **Arithmetic stays offline in `inspect-costs.py`.** Decimal summation, cursor-chain
   checks and identity checks are tested; the agent does not add numbers.
3. **Totals are withheld, not approximated.** Any gap (unknown cost, missing usage,
   truncated capture, cursor break, scope change) nulls the complete-set subtotal; the
   known-row subtotal is always labelled partial.
4. **The shared client is imported, not forked.** `scripts/langfuse_api.py` is a generated
   copy of the pack's `shared/langfuse_api.py` (GET-only, `/api/public/` paths only,
   `Retry-After` handling, secret-free errors).

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Use the Metrics API for the total | One query cannot show which rows lack cost, and Hobby allows 100 a day. Kept as a manual cross-check. |
| Fetch with the Python SDK | Adds a dependency (`langfuse>=5`) and hides the exact request; the standard library suffices. |
| Treat a null cost as zero | The defect the skill exists to catch. |
| Fill missing cost from a public price list | Invents a number Langfuse did not record and confuses recorded cost with a bill. |
| Strip fields from the receipt to save space | The analyzer must see native pages; `io` and `metadata` are simply never requested. |

## Consequences

**Positive:** every figure traces to a receipt with real collection times and a SHA-256;
a truncated or partial capture cannot produce a complete-looking total; no Langfuse state
can change.

**Accepted trade-offs:** large windows need several captures because the analyzer caps
input at 2 MiB and 10,000 rows; capture speed is bounded by the plan's rate limit; the
skill reports recorded cost only and cannot reconcile an invoice.

## Tool-permission scope

| Tool | Why |
| --- | --- |
| `Read` | Load the references and read the report. |
| `Bash(python3:*)` | Run `capture-costs.py` (GET-only network reads) and `inspect-costs.py` (offline). |
| `Bash(date:*)` | Compute a closed, past UTC window for the capture command (GNU `date -d`; on macOS use `date -v-7d`). |

No `Write` or `Edit`: the capture script writes its own receipt with mode 0600 and the
analyzer prints to stdout.
