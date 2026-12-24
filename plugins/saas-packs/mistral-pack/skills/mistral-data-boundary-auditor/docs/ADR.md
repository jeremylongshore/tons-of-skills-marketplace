# ADR: mistral-data-boundary-auditor — offline code scan, minimal read-only capture, dated tables

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Accepted

## Context

The pack PRD (§ 5.5) asks for a report of every code path that sends data to Mistral with its ZDR
class and region, plus files at rest and an optional Enterprise access section. ZDR approval is
visible only in the Admin Panel, the default retention period is undocumented, and the Admin API
response shape is partly Unknown. The build method (849) requires probe → capture → analyse →
report, with every number from tested code.

## Decision

1. **Code scan is offline and separate** (`scan_endpoints.py`). It needs no key, so the core
   question can be answered on any repository. It emits file, line, surface, model literal and
   host only, never source text.
2. **Classification uses dated tables** (`boundary_tables.py`, retrieved 2026-12-16) for surfaces,
   Public Preview models, host regions and region-unavailable models. The report warns after 30
   days. The API has no documented stage field, so stage comes from the table; `GET /v1/models`
   only checks that the key can see each model.
3. **Capture is minimal and allowlisted** (`capture_boundary.py`, the pack's GET-only client). It
   keeps allowlisted fields; file names and e-mail addresses become SHA-256 because they are
   customer content and can carry instructions or key-shaped strings. Receipts are mode 0600,
   `O_EXCL`, and checked for every configured key before writing.
4. **Enterprise section runs only when the admin probe passes**, labelled "fixture-tested, not
   proven live" (owner decision 4a).
5. **Documented class versus account state.** `zdr_eligible` never means covered. ZDR approval,
   default retention and training opt-out are open items in every report.
6. **The reviewer states requirements in a file** (`required_region`, `zdr_required_paths`)
   rather than the scanner guessing them from application config.

## Alternatives considered

- **Use the `mistralai` SDK.** Rejected: adds a dependency with a recent supply-chain advisory
  (MAI-2026-002) and is not needed for GET reads.
- **Parse code with a language AST.** Rejected for now: one AST per language; regex lines with a
  model window cover the SDK call shapes. Missed models show as null.
- **Keep file names verbatim in the receipt.** Rejected: they are customer content; IDs suffice.
- **Infer GA for models not in the table.** Rejected: unknown stage is an open item.

## Consequences

The Observability pattern is heuristic until the Studio Observability client surface is read.
Live proof needs the seeded account (owner decision 2); the Enterprise section stays fixture-only.
