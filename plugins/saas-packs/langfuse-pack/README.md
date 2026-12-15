# Langfuse pack

Five evidence-driven operators replace the 24-slot tutorial taxonomy while retaining the `langfuse-pack` install and npm identities.

**Install:** `/plugin install langfuse-pack@claude-code-plugins-plus`

| Operator                                                                    | Concrete output                                                                                                  |
| --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| [Trace Ingestion Medic](skills/langfuse-trace-ingestion-medic/SKILL.md)     | Captured OTLP batch/readback correspondence, lifecycle/context findings and coverage gaps.                       |
| [Experiment Guardian](skills/langfuse-experiment-guardian/SKILL.md)         | Case-level baseline/candidate policy result with missing evidence and critical regressions preserved.            |
| [Prompt Release Guardian](skills/langfuse-prompt-release-guardian/SKILL.md) | Explicit version/label proposal, runtime-name compatibility findings and optional supplied-webhook verification. |
| [Cost Forensics](skills/langfuse-cost-forensics/SKILL.md)                   | Recorded-cost/usage coverage, known-row subtotals and reasons to withhold complete-set totals.                   |
| [Data Boundary Auditor](skills/langfuse-data-boundary-auditor/SKILL.md)     | Reviewed field-policy correspondence, native project retention evidence and separate coverage gaps.              |

Each operator follows the same four steps: probe access, capture read-only evidence, analyse it with a
tested script, then report what the evidence shows and what it cannot show.

## Getting started

Set the same variables the Langfuse SDKs use (a project API key pair from **Project settings → API keys**):

```sh
export LANGFUSE_BASE_URL=https://cloud.langfuse.com   # EU; US: https://us.cloud.langfuse.com,
                                                     # JP: https://jp.cloud.langfuse.com,
                                                     # HIPAA: https://hipaa.cloud.langfuse.com, or your self-hosted origin
export LANGFUSE_PUBLIC_KEY=pk-lf-...
export LANGFUSE_SECRET_KEY=sk-lf-...
```

Every capture script starts with an access probe (`GET /api/public/projects`) and stops with a named error
(`unauthorized`, `forbidden`, `not-found`, `rate-limited`) before reading anything else. Captures are GET-only,
use only the current public API (the legacy v1 read endpoints Langfuse removed on 2026-11-16 are never called),
honour `Retry-After` on HTTP 429, and write a private receipt file with mode 600. Langfuse rate limits are per
organization: the general API allows 30 requests per minute on Hobby, 100 on Core and 1,000 on Pro.

Python 3.10+ with the standard library is all the scripts need. Analysis also works offline on a receipt you
already have. If you prefer the SDKs for your own code, the current majors are Python `langfuse>=5` and
JS/TS `@langfuse/client@6`.

**What the pack never does:** rerun business operations or models, create or rotate keys, change permissions,
promote prompt labels, change retention or delete data. Receipts contain your telemetry; keep them private.

## Migration from v1

The table chooses one primary public redirect target for every retired name. Experiment/prompt work formerly bundled in core workflow B now has separate operators; debug/migration/privacy work also uses the data-boundary contract. Setup, access, runtime compatibility and lifecycle diagnostics are supporting material in [runtime diagnostics](skills/langfuse-trace-ingestion-medic/references/runtime-diagnostics.md), not extra standalone filler slots. Useful retention, masking and access boundaries live with the [data review contract](skills/langfuse-data-boundary-auditor/references/receipt-contract.md).

| Retired skill                     | Primary successor                                                                      |
| --------------------------------- | -------------------------------------------------------------------------------------- |
| `langfuse-ci-integration`         | [`langfuse-experiment-guardian`](skills/langfuse-experiment-guardian/SKILL.md)         |
| `langfuse-common-errors`          | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-core-workflow-a`        | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-core-workflow-b`        | [`langfuse-experiment-guardian`](skills/langfuse-experiment-guardian/SKILL.md)         |
| `langfuse-cost-tuning`            | [`langfuse-cost-forensics`](skills/langfuse-cost-forensics/SKILL.md)                   |
| `langfuse-data-handling`          | [`langfuse-data-boundary-auditor`](skills/langfuse-data-boundary-auditor/SKILL.md)     |
| `langfuse-debug-bundle`           | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-deploy-integration`     | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-enterprise-rbac`        | [`langfuse-data-boundary-auditor`](skills/langfuse-data-boundary-auditor/SKILL.md)     |
| `langfuse-hello-world`            | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-incident-runbook`       | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-install-auth`           | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-local-dev-loop`         | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-migration-deep-dive`    | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-multi-env-setup`        | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-observability`          | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-performance-tuning`     | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-prod-checklist`         | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-rate-limits`            | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-reference-architecture` | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-sdk-patterns`           | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-security-basics`        | [`langfuse-data-boundary-auditor`](skills/langfuse-data-boundary-auditor/SKILL.md)     |
| `langfuse-upgrade-migration`      | [`langfuse-trace-ingestion-medic`](skills/langfuse-trace-ingestion-medic/SKILL.md)     |
| `langfuse-webhooks-events`        | [`langfuse-prompt-release-guardian`](skills/langfuse-prompt-release-guardian/SKILL.md) |

The obsolete passive scaffolds and CSV under `plugins/saas-packs/skill-databases/langfuse/` are also retired. Their 19 files remain recoverable at the baseline Git commit; the shared scaffold generator now refuses Langfuse so it cannot recreate the tutorial taxonomy. They were not executable operator definitions or a frozen Freshie grade export.

All 24 retired public skill names have 301 mappings in the canonical redirect registry. Generated ingress configuration must follow normal reviewed deployment; source configuration alone does not prove production activation. Existing unrelated redirect entries remain intact.

Why the pack is shaped this way, how to restore the pre-v2 source, and how it measures against the
operator skill standard: [design records](000-docs/000-INDEX.md).
