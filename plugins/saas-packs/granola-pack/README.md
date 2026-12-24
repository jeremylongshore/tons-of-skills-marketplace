# Granola pack

Five evidence-driven operators replace the 24-slot tutorial taxonomy while keeping the
`granola-pack` install name and the `@intentsolutionsio/granola-pack` npm name.

**Install:** `/plugin install granola-pack@claude-code-plugins-plus`

**Status (2.0.0):** every operator is offline-tested on synthetic fixtures. None is proven live yet:
live proof waits on one Granola Business seat seeded with the same synthetic transcripts. The
workspace exposure auditor and the legal-hold path of the retention desk need Enterprise APIs and
ship fixture-tested only. No behavioural evaluation has been recorded for any operator.

| Operator | Decision it supports | Concrete output |
| -------- | -------------------- | --------------- |
| [Commitment Ledger](skills/granola-commitment-ledger/SKILL.md) | What did we decide, and who owes what? | A ledger of decisions and commitments, each citing the note and the summary passage or transcript span, marked stated or inferred; a second run reports new, closed and overdue items |
| [CRM Sync Auditor](skills/granola-crm-sync-auditor/SKILL.md) | Which customer meetings never reached HubSpot or Attio? | A reconciliation of Granola notes against a CRM export: in both, Granola only with the likely reason, CRM only, edited in the CRM after sync, fuzzy matches flagged |
| [Workspace Exposure Auditor](skills/granola-workspace-exposure-auditor/SKILL.md) (Enterprise) | Who saw, shared or exported what? Offboarding check | Findings from the audit log grouped by risk, each citing event IDs, plus settings that differ from your policy |
| [Consent Readiness](skills/granola-consent-readiness/SKILL.md) | Before rolling Granola out to people who talk to customers | Evidence for your counsel: notice tools on or off, external meetings and calls with no recorded notice step, users missing the training opt-out. No verdicts |
| [Retention Desk](skills/granola-retention-desk/SKILL.md) | A deletion request, a leaver, or a legal hold | A hashed dry-run plan of every matching note and transcript, why it matched and what blocks it; execution only of that exact plan, trash by default |

Each operator follows the same four steps: probe access, capture read-only evidence, analyse it with
tested scripts, then report what the evidence shows and what it cannot show. Every number in a report
is computed by a script, never estimated by the model.

## Probe

Every capture script has a `--probe-only` mode. It reads one small page from each scope it needs and
stops with the named missing piece: no key, a key that is wrong or revoked, a plan without the API
(Basic), an admin switch that blocks a scope, or an Enterprise scope read with a notes key.

## Getting started

The REST API needs a Business or Enterprise plan. Create a personal or workspace API key in
Granola's settings and export it:

```sh
export GRANOLA_API_KEY=...             # never passed as an argument; never written to a receipt
export GRANOLA_ENTERPRISE_API_KEY=...  # optional: Audit, Analytics or Legal Holds key (Enterprise)
```

Granola issues the Audit, Analytics and Legal Holds keys as separate key types that cannot read
notes. The client sends `GRANOLA_ENTERPRISE_API_KEY` only to those three APIs and the notes key
everywhere else.

The scripts need Python 3.10+ and the standard library only. One shared client
(`shared/granola_api.py`, bundled into each skill as `scripts/granola_api.py`) does every API read:

- GET, plus the two documented search endpoints; any other method is refused in code.
- HTTPS only, to `public-api.granola.ai/v1`, and only to an allowlisted set of paths. Redirects
  are refused, so a key is never resent to another URL.
- Throttled below Granola's limit (5 requests per second, burst 25), bounded retries that honour
  `Retry-After`, and fixed, secret-free error codes.
- Attachment URLs are signed and short-lived: they are counted as seen, never stored.

Receipts are written with mode 600 and record the source (`api`, `mcp` or `csv`), window, filters,
completeness and every request. Note, transcript and CRM text is untrusted input and is never
followed as instructions.

## Basic plan and the MCP path

Basic has no API. Each operator documents a fallback through Granola's hosted MCP connector: it
reads the connector's tool list first (tool names differ between Granola's own pages), writes the
same receipt with `source: "mcp"`, and reports Basic's 30-day window and missing transcripts as
coverage gaps. Any plan can also supply its own CSV export.

## Phone calls

Granola's iPhone app takes notes on outbound calls placed through its own dialer; calls you receive
are not captured. Call notes are read like any other note once summarised. The consent operator
treats a call as a capture with an external party and no recorded notice step unless you supply
one.

## What the pack never does

It never reads Granola's local cache, records or transcribes anything, writes to a CRM, or changes
workspace settings or legal holds. The only write path is the retention desk's execute step, which
deletes exactly the notes and transcripts in a reviewed plan whose hash you supply, after a fresh
drift check. Permanent deletion is irreversible and only happens when you ask for it; trash is the
default. Receipts can contain your meeting data; keep them private.

## Offline use

Every operator works offline on evidence you supply and says which parts needed a key that was
absent. The synthetic fixtures under `fixtures/`, with the expected answers in
`fixtures/ground-truth.json` and the [seed record](000-docs/004-DR-STND-granola-seed-sources.md),
contain no customer data. Required tests never need `GRANOLA_API_KEY`.

## Migration from v1

All 24 v1 skill names are retired. Each has a permanent redirect to the successor below. Seven had
no direct successor (setup, local development, rate limits, performance, cost, common errors and
reference architecture); their useful content moved into the shared client, the probe messages and
this README, and their redirects go to the closest operator.

| Retired skill | Successor |
| ------------- | --------- |
| `granola-ci-integration` | [`granola-crm-sync-auditor`](skills/granola-crm-sync-auditor/SKILL.md) |
| `granola-common-errors` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-core-workflow-a` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-core-workflow-b` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-cost-tuning` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-data-handling` | [`granola-consent-readiness`](skills/granola-consent-readiness/SKILL.md) |
| `granola-debug-bundle` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-deploy-integration` | [`granola-crm-sync-auditor`](skills/granola-crm-sync-auditor/SKILL.md) |
| `granola-enterprise-rbac` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-hello-world` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-incident-runbook` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-install-auth` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-local-dev-loop` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-migration-deep-dive` | [`granola-retention-desk`](skills/granola-retention-desk/SKILL.md) |
| `granola-multi-env-setup` | [`granola-retention-desk`](skills/granola-retention-desk/SKILL.md) |
| `granola-observability` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-performance-tuning` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-prod-checklist` | [`granola-consent-readiness`](skills/granola-consent-readiness/SKILL.md) |
| `granola-rate-limits` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-reference-architecture` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-sdk-patterns` | [`granola-commitment-ledger`](skills/granola-commitment-ledger/SKILL.md) |
| `granola-security-basics` | [`granola-workspace-exposure-auditor`](skills/granola-workspace-exposure-auditor/SKILL.md) |
| `granola-upgrade-migration` | [`granola-retention-desk`](skills/granola-retention-desk/SKILL.md) |
| `granola-webhooks-events` | [`granola-crm-sync-auditor`](skills/granola-crm-sync-auditor/SKILL.md) |

The legacy scaffolds under `plugins/saas-packs/skill-databases/granola/` are also retired, and the
shared scaffold generator refuses `granola` so it cannot recreate the tutorial taxonomy. The v1
source remains recoverable from Git history.

Why the pack is shaped this way, the dated research behind it and the fixture ground truth:
[design records](000-docs/000-INDEX.md).

## License

MIT. See [LICENSE](LICENSE).
