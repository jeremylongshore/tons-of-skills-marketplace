# Readiness implementation and evidence

## Configuration inventory

Record names, purpose, source and runtime exposure of configuration, never secret
values. For example:

| Configuration | Boundary |
| --- | --- |
| Public project URL and publishable/anon key | Browser configuration; authorization still depends on grants, RLS and user session |
| Request session | Verified per request with the reviewed framework/SSR integration; never a global cross-user client |
| Admin credential | Server secret store, isolated to explicitly authorized administrative operations |
| SQL connection secret | Only SQL-driver workloads that require it; actual host/mode/TLS reviewed separately |
| Provider webhook credential | Verified against the provider's documented raw-payload/signature contract |

A service-role credential is not required merely because code runs on the server.
Do not invent per-endpoint scopes for a legacy project key. Choose actual roles,
operations and identity checks appropriate to the boundary.

Keep credential-bearing `.env` files outside version control, artifacts and support
bundles. Use a redacting scanner over source and built output. Filename-only
searches help locate candidates without printing matching values; a negative grep
is not proof that minified or renamed secrets are absent.

## Local and staging checks

Inspect the project's scripts before running the existing test, typecheck and lint
commands. Confirm that test configuration points to fixtures or an approved staging
target. Migration replay/reset requires an explicitly identified disposable database;
never inherit a production target through an environment variable or CLI link.

Exercise permitted and rejected user journeys, including forged owner/tenant
identifiers, failed migrations, empty readiness results, timeouts and failed webhook
persistence. Use the helper in [examples.md](examples.md) for a bounded sentinel
check, and keep its limited scope visible in the release evidence.

## Release record

For each of the 14 checklist sections, record:

1. Target/environment and immutable source or deployed revision.
2. Requirement and expected result; optional features need a reasoned applicability decision.
3. Evidence location, observation time and identity/permission boundary, without credentials.
4. Status: verified, blocked, or not applicable; never substitute unknown for passed.
5. Owner, next action and expiry/recheck condition.

For each proposed mutation, additionally record the exact resources, reviewed diff,
expected cost and duration, explicit approval, verification and rollback/teardown
procedure. A successful CLI exit alone does not demonstrate application correctness.
No deployment or billable feature is implied by completing this document.

## Post-deployment verification

After an authorized deployment, compare the actual revision to the approved one.
Check scoped readiness, Auth and application journeys, Storage and Realtime where
used, error/latency budgets, alert delivery and recovery readiness. Choose the
observation duration from expected traffic and risk; there is no universal latency
threshold or soak duration that certifies every project.

Do not change permissions to force a test to pass. On failure, stop further rollout,
record sanitized partial results, and invoke the approved rollback or forward-repair
plan. Reconcile external side effects separately from database restoration.
