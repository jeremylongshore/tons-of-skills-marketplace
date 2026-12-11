---
name: supabase-prod-checklist
description: |
  Execute a Supabase production deployment checklist covering RLS, key hygiene,
  connection pooling, backups, monitoring, Edge Functions, and Storage policies.
  Use when deploying to production, preparing for launch, or auditing a live
  Supabase project for security and performance gaps. Trigger with "supabase
  production", "supabase go-live", "supabase launch checklist", "supabase prod
  ready", "deploy supabase", "supabase production readiness".
allowed-tools: Read, Grep, Glob, Write, Edit
version: 1.56.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- supabase
- deployment
- production
- security
- rls
compatibility: Designed for Claude Code
---
# Supabase Production Deployment Checklist

## Overview

Review a Supabase release through 14 checks covering authorization, credentials,
connections, recovery, deployment and operations. Produce a project-specific
readiness record with evidence and unresolved blockers. Review and local drafts
come first; checking a box is not authorization to change a production account.

## Prerequisites

- Named project reference, environment, release revision and accountable owner
- Project access appropriate to the inspection; production changes approved separately
- Installed, pinned Supabase CLI and SDK versions with their matching documentation
- Required application journeys, data classification, recovery targets and traffic budget
- A disposable local/staging environment for migration and authorization tests

## Authentication and change boundary

Ordinary application requests use a publishable/anon project key plus the verified
user session, including on the server. A server location does not justify an admin
client. Reserve secret/service-role credentials for separately authorized server
operations with explicit caller, target and eligibility checks; never put them in
browser bundles, shell arguments, reports or logs.

Before a remote write, deployment, reset, permission change or paid feature:
record the exact project and resources, proposed diff, expected effect, cost basis
and duration, verification plan, and rollback or teardown limits. Obtain explicit
approval for that plan. Unknown prices or targets block execution. Local destructive
tests also need an identified disposable database; never infer it from CLI linkage.

Use Glob to locate migration and configuration files, Read to inspect approved
non-secret inputs, and Grep to trace policy/client usage without printing secret
values. Write the readiness record and proposed migration files; Edit only the
reviewed local files. Remote commands use normal session permissions after the
change boundary is satisfied. No broad shell command family is preapproved here.

## Instructions

### Step 1: Review Data API access and RLS

Inventory every exposed schema, table, view and function, its grants, and intended
roles. RLS is necessary for client-accessible tables but does not replace grants,
view/function review or tests. Start with the catalog queries in
[step-commands.md](references/step-commands.md).

- [ ] Exposed surfaces and grants match the application access matrix
- [ ] Applicable tables have RLS; each permitted operation has a reviewed policy
- [ ] Anonymous, own-user, other-user and cross-tenant negative tests pass
- [ ] Insert/update tests reject forged owner and tenant identifiers

Do not add all CRUD policies merely to silence a denial, or change a function to
`security definer` as an error workaround. Explain any intentional public access.

### Step 2: Verify client identity and secrets

- [ ] Browser code contains only public project configuration
- [ ] Server request clients preserve verified user identity and RLS
- [ ] Admin credentials are isolated to reviewed administrative workflows
- [ ] A redacting secret scan covers source and built artifacts; findings are reviewed
- [ ] Secret rotation and incident ownership are documented

A grep for the text `service_role` cannot prove a bundle contains no secret.
Configuration and client boundaries are in [implementation.md](references/implementation.md).

### Step 3: Select connection modes by workload

The JavaScript Data API client uses an HTTPS project URL, not a PostgreSQL pooler
URI. SQL drivers need a separately selected direct, session or transaction
connection. Copy the actual host/mode from the project's connection settings.

- [ ] Long-lived services, migrations and serverless SQL clients have justified modes
- [ ] Transaction-pooler clients avoid unsupported session assumptions
- [ ] TLS verification and pool/concurrency budgets are explicit
- [ ] No claim that every application must use the same pooler port

See the [connection reference](references/step-commands.md).

### Step 4: Verify recovery capability

- [ ] Current backup coverage, retention and recovery limits are recorded
- [ ] Required RPO/RTO are supported by a tested restore into an isolated target
- [ ] Storage objects, external systems and writes after the restore point are accounted for
- [ ] PITR, if required, has an approved entitlement, cost and restore procedure

Do not equate a plan name or successful backup job with a tested recovery.

### Step 5: Review network access

- [ ] Database allowlists and TLS controls match the selected connection surfaces
- [ ] Application access is tested from the actual runtime network
- [ ] Data API authorization is reviewed separately; a database allowlist is not universal API protection
- [ ] Proposed restriction changes include a rollback path that avoids locking out operators

### Step 6: Verify domain configuration

- [ ] Default or custom domain choice is recorded; a paid custom domain is optional
- [ ] DNS, TLS, callback URLs and cookie behavior match that choice
- [ ] Custom-domain changes, if selected, have explicit cost and deployment approval

### Step 7: Verify Auth delivery and redirects

- [ ] Allowed redirect URLs, enabled providers and account-recovery flows are reviewed
- [ ] Production email delivery uses an approved provider and tested configuration
- [ ] Confirmation, invitation and recovery templates disclose no sensitive values
- [ ] Auth limits are checked against the actual endpoint and email configuration

### Step 8: Record limits and workload budgets

Read current project usage and the linked official limits, recording the date,
endpoint, configuration and workload assumptions. Request throttling, concurrent
connections and monthly billable allowances are different measurements.

- [ ] Separate budgets cover Auth, database connections, Realtime, Storage and Functions
- [ ] Retries are bounded, deadline-aware and limited to safe/idempotent operations
- [ ] Capacity tests use approved staging traffic and cannot trigger uncontrolled spend
- [ ] No invented universal requests-per-minute table or automatic plan upgrade

See [limits and errors](references/errors.md); keep current values in the release
record rather than freezing them into a reusable checklist.

### Step 9: Verify monitoring and scoped readiness

- [ ] Logs redact credentials, personal data and raw query/error payloads
- [ ] Error, latency, saturation and cost signals have owners and tested alerts
- [ ] A bounded readiness probe checks a known expected result under its approved identity
- [ ] Empty results, authorization errors and timeouts do not report readiness

The [executable probe](references/examples.md)
checks one synthetic database sentinel. It does not certify Auth, Storage,
Realtime, tenant isolation or the entire application; verify those separately.

### Step 10: Review and deploy named Edge Functions

- [ ] Each handler verifies its caller or provider signature before business writes
- [ ] Replay handling, event identity and failure responses match the provider contract
- [ ] Browser-facing function CORS rules are reviewed; CORS does not authenticate callers
- [ ] Secrets are supplied through an approved secret store or private env file
- [ ] Local tests include rejected, malformed, duplicate and failed-delivery cases
- [ ] The approved plan names exact functions, project, cost exposure and rollback

Use [deployment guidance](references/step-commands.md).
A generic parsed JSON payload is not an authenticated webhook. Reuse the reviewed
`supabase-webhooks-events` contract instead of inventing a universal receiver.

### Step 11: Review Storage policy and delivery

- [ ] Public/private bucket intent and object-download behavior are verified
- [ ] Upload/update/delete rights are limited to the required identities and paths
- [ ] Another user's path, oversized files and forbidden types are rejected
- [ ] Signed-URL lifetime, overwrite behavior and object retention are reviewed

Public bucket downloads and object mutation policies are different controls.
Examples in [examples.md](references/examples.md) are scoped starting points.

### Step 12: Review query performance

- [ ] Representative staging queries meet explicit latency/concurrency targets
- [ ] Index choices follow query plans and write/storage costs, not a universal rule
- [ ] Timeouts and extension changes are reviewed for their exact scope
- [ ] Vacuum/bloat evidence distinguishes dead tuples from actual reclaimable space

`EXPLAIN ANALYZE` executes the statement; do not use it on an unapproved write.
Do not terminate sessions or change role-wide settings during a read-only review.

### Step 13: Review and apply migrations

- [ ] Migration files and intended SQL are reviewed at an immutable release revision
- [ ] Replay and rollback/forward-repair tests use an identified disposable database
- [ ] Linked-project identity, history and proposed remote changes are verified
- [ ] Production apply has explicit approval and a recovery owner

An empty rollback file does not reverse a deployment. CLI status shows the local
stack, not proof of the production target. See
[migration guidance](references/step-commands.md).

### Step 14: Make the release decision

Record each section as verified, blocked, or not applicable with a reason and
owner. Exercise application journeys with ordinary identities, check alerts and
recovery receipts, and compare deployed artifacts to the approved revision.
A public provider status page is context, not evidence that this project works.

Only the release owner can accept the remaining documented risks and approve
launch. Missing evidence stays blocked; optional features may be not applicable.

## Output

- Fourteen-section readiness record with evidence, revision, target and owner
- Explicit blockers, conditional feature decisions and approved change plans
- Offline/staging results distinguished from live production verification
- Deployment/rollback receipts only for actions actually approved and performed

## Error Handling

Use [errors.md](references/errors.md) to distinguish insufficient privilege,
invalid JWTs, singular-response errors, quota exhaustion and transport failures.
Do not elevate privileges, widen policies or retry writes blindly to make a probe
look healthy. Stop and preserve a sanitized partial receipt when a step fails.

## Examples

- [examples.md](references/examples.md): bounded readiness probe, policy patterns and rejection cases
- [step-commands.md](references/step-commands.md): scoped inspection and approved deployment sequence
- [implementation.md](references/implementation.md): configuration inventory and release record

## Resources

- [Production guide](https://supabase.com/docs/guides/deployment/going-into-prod)
- [Connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres)
- [Database functions and privileges](https://supabase.com/docs/guides/database/functions)
- [Auth limits](https://supabase.com/docs/guides/auth/rate-limits)
- [Function secrets](https://supabase.com/docs/guides/functions/secrets)
- [RLS](https://supabase.com/docs/guides/database/postgres/row-level-security)

## Next Steps

Use `supabase-observability` for ongoing monitoring, `supabase-load-scale` for
approved capacity tests, `supabase-webhooks-events` for provider-specific delivery,
and `supabase-upgrade-migration` for dependency upgrades.
