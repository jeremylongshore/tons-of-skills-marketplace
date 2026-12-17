# Mistral pack

Five evidence-driven operators replace the 24-slot tutorial taxonomy while keeping the `mistral-pack`
install name and the `@intentsolutionsio/mistral-pack` npm name.

**Install:** `/plugin install mistral-pack@claude-code-plugins-plus`

**Status (2.0.0):** every operator is offline-tested on synthetic fixtures. Each was also run once
against a new, unseeded, prepaid Mistral account on 2026-12-17
([live proof record](000-docs/005-RA-REPT-mistral-live-proof-2026-12-17.md)). That account had no
files, batch jobs or usage, so only the parts below ran on live data:

| Operator | Run live on 2026-12-17 | Offline only |
| -------- | ---------------------- | ------------ |
| Model and SDK Drift Auditor | Probe, `GET /v1/models` capture (63 models), classification against the live list | n/a |
| Failure Triage | Probe, status page read | Error classes (the log was synthetic) |
| Spend Forensics | Probe, non-Enterprise capture | Pricing, drivers, invoice gap (no usage existed); Enterprise path |
| Batch and File Reconciler | Probe, complete job and file listing (both empty) | Job and file classes (nothing to classify) |
| Data Boundary Auditor | Probe, model and file listing (no files) | Files-at-rest classes; Enterprise access section |

No behavioural evaluation has been recorded for any operator.

| Operator | Decision it supports | Concrete output |
| -------- | -------------------- | --------------- |
| [Model and SDK Drift Auditor](skills/mistral-model-sdk-drift-auditor/SKILL.md) | A model retires, an SDK major ships or an advisory lands | Every model ID, SDK pin and SDK call in the code, classified against `GET /v1/models` deprecation fields and a dated retirement and advisory table: days left, alias risk, breaking SDK changes, MAI-2026-002 affected versions |
| [Failure Triage](skills/mistral-failure-triage/SKILL.md) | Errors, 429s, 402s or latency spike in production | A triage packet that separates our limits, budgets and keys from Mistral capacity, window statistics against the public status page, and a redacted support bundle |
| [Spend Forensics](skills/mistral-spend-forensics/SKILL.md) | A bill is unexpected, credits run low or a budget review needs evidence | Usage logs priced at a dated price table (estimates), ranked drivers, labelled savings hypotheses, and the gap to an invoice total you supply. Never states a confirmed total |
| [Batch and File Reconciler](skills/mistral-batch-file-reconciler/SKILL.md) | A batch job looks stuck, results are incomplete or files pile up | Jobs past their own timeout, partial failures, jobs the app lost track of, ledger jobs missing at the provider, files with no expiry, Workspace-wide files and orphaned batch inputs, for a human to review |
| [Data Boundary Auditor](skills/mistral-data-boundary-auditor/SKILL.md) | A security or privacy review, a ZDR request or a region requirement | Every code path that sends data to Mistral, classified ZDR-eligible, ZDR-excluded or excluded as Public Preview; host region against the required one; stored files with no expiry or Workspace-wide visibility |

Each operator follows the same four steps: probe access, capture read-only evidence, analyse it with
tested scripts, then report what the evidence shows and what it cannot show. Every number in a report
is computed by a script, never estimated by the model.

## Probe

Every capture script has a `--probe-only` mode. It calls `GET /v1/models` and stops with the named
missing piece: no key, invalid key (401), no API budget (402, code 2314), organization inactive
(403, code 2305), and on the Enterprise paths no admin key or an admin key without access to the
endpoint that operator reads. This replaces the old hello-world and install-auth skills.

## Getting started

Create an API key in Mistral's console for the Workspace you are auditing, and export it:

```sh
export MISTRAL_API_KEY=...          # never passed as an argument; never written to a receipt
```

The scripts need Python 3.10+ and the standard library only. They do not depend on the `mistralai`
SDK, which also keeps the pack clear of SDK supply-chain risk. One shared client
(`shared/mistral_api.py`, bundled into each skill as `scripts/mistral_api.py`) does every API read:

- GET only; any other method is refused in code before a request is built.
- HTTPS only, to `api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai`, and only to an
  allowlisted set of read paths. The public status page (`status.mistral.ai`) is read without a key.
- Bounded retries that honour `Retry-After`; every `x-ratelimit-*` header a response carries is
  recorded, and "no rate-limit headers observed" is recorded as a named state.
- Fixed, secret-free error codes; keys, prompts, completions and captured text never go to
  standard output.

Receipts are written with mode 600 and record the source host, window, filters, capture plan,
whether collection was complete, and every request with its status. Text captured from logs, file
names or model descriptions is untrusted input and is never followed as instructions.

## Offline use

Every operator works offline on evidence you supply (code, application logs, a job ledger, a saved
receipt) and says which parts needed a key that was absent. The failure triage, drift auditor and
data-boundary code scan run without any key. Each skill ships synthetic fixtures, labelled
synthetic, with the expected results recorded in
[`000-docs/004-DR-STND-mistral-seed-sources.md`](000-docs/004-DR-STND-mistral-seed-sources.md);
they contain no customer data. Use them to try a skill before pointing it at real evidence, and to
keep your own CI offline: required tests never need `MISTRAL_API_KEY`.

## Enterprise sections (not proven live)

Two operators have an optional Enterprise path that reads the Admin API with a separate key in
`MISTRAL_ADMIN_API_KEY` (sent as `x-api-key`):

- **Spend Forensics:** `GET /v1/admin/usage` adds provider-reported usage by Workspace.
- **Data Boundary Auditor:** `GET /v1/admin/users` and `GET /v1/admin/roles` add an access section.

Both paths are tested on synthetic fixtures only and are **not proven live**: the response shapes
come from Mistral's documentation, and fields the docs do not confirm are marked in each skill's
receipt contract. Without an admin key the operator reports `enterprise_admin_key_absent` and
continues on its standard path.

## What the pack never does

No call that costs money or changes state: no completions, embeddings, OCR, moderation, audio,
batch submission or cancellation, file upload or deletion, model update or archive, and no key
creation or revocation. It does not fix SDK or model bugs; it classifies symptoms and flags affected
versions. Receipts can contain your operational data; keep them private.

## Migration from v1

All 24 v1 skill names are retired. Each has a permanent redirect to the successor below; the
content that survived moved into that operator's references or into this README.

| Retired skill | Successor |
| ------------- | --------- |
| `mistral-ci-integration` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-common-errors` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-core-workflow-a` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-core-workflow-b` | [`mistral-data-boundary-auditor`](skills/mistral-data-boundary-auditor/SKILL.md) |
| `mistral-cost-tuning` | [`mistral-spend-forensics`](skills/mistral-spend-forensics/SKILL.md) |
| `mistral-data-handling` | [`mistral-data-boundary-auditor`](skills/mistral-data-boundary-auditor/SKILL.md) |
| `mistral-debug-bundle` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-deploy-integration` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-enterprise-rbac` | [`mistral-data-boundary-auditor`](skills/mistral-data-boundary-auditor/SKILL.md) |
| `mistral-hello-world` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-incident-runbook` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-install-auth` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-local-dev-loop` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-migration-deep-dive` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-multi-env-setup` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-observability` | [`mistral-data-boundary-auditor`](skills/mistral-data-boundary-auditor/SKILL.md) |
| `mistral-performance-tuning` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-prod-checklist` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-rate-limits` | [`mistral-failure-triage`](skills/mistral-failure-triage/SKILL.md) |
| `mistral-reference-architecture` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-sdk-patterns` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-security-basics` | [`mistral-data-boundary-auditor`](skills/mistral-data-boundary-auditor/SKILL.md) |
| `mistral-upgrade-migration` | [`mistral-model-sdk-drift-auditor`](skills/mistral-model-sdk-drift-auditor/SKILL.md) |
| `mistral-webhooks-events` | [`mistral-batch-file-reconciler`](skills/mistral-batch-file-reconciler/SKILL.md) |

The legacy scaffolds under `plugins/saas-packs/skill-databases/mistral/` are also retired, and the
shared scaffold generator refuses `mistral` so it cannot recreate the tutorial taxonomy. The v1
source remains recoverable from Git history.

Why the pack is shaped this way, the dated research behind it and the fixture ground truth:
[design records](000-docs/000-INDEX.md).

## License

MIT. See [LICENSE](LICENSE).
