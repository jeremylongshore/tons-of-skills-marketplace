# Scoped inspection and change commands

Use the target, cost and approval boundary in SKILL.md. The examples below are
operator guidance, not authorization to contact an account. Keep secrets in the
approved credential store; do not paste connection passwords or tokens into
commands, reports or screenshots. Use the installed, pinned CLI rather than
allowing `npx` to download an unreviewed version.

## Step 1: Catalog inspection

In an explicitly approved read-only SQL session, inventory the selected schema:

```sql
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'public'
ORDER BY tablename;

SELECT schemaname, tablename, policyname, roles, cmd, qual, with_check
FROM pg_policies
WHERE schemaname = 'public'
ORDER BY tablename, policyname;
```

This covers public tables and policies, not every exposed schema, view, function,
grant or effective role. Expand the approved inventory to the project's actual
Data API schemas. Review catalog output privately; policy expressions may contain
sensitive literals. Test authorization as ordinary identities, not the SQL owner.

## Step 2: Identity boundaries

Use a public project key for browser initialization. A server request client must
preserve the verified user's session, including request-scoped cookie handling.
Admin clients are separate dependencies of explicitly authorized administrative
operations; no automatic fallback from a denied user query is permitted.

Inspect built artifacts with a redacting secret scanner. Filename-only searches
can locate suspected configuration, but neither a clean grep nor a server-only
filename establishes an authorization boundary.

## Step 3: Connection selection

| Workload | Connection decision |
| --- | --- |
| Supabase JS Data API | HTTPS project URL and intended user identity; no PostgreSQL URI |
| Long-lived SQL service | Direct or session mode according to network support and session needs |
| Transient/serverless SQL driver | Consider transaction mode with compatible driver settings |
| Migration/administration | Approved direct or documented compatible session connection |

The host and mode matter together. Direct and shared-session connections commonly
use port 5432; transaction poolers use port 6543. Do not invent the host from a
region or substitute a SQL URI into `createClient`. Check prepared-statement,
LISTEN/NOTIFY and other session requirements for the selected pooler/driver.

Source: [current connection-mode documentation](https://supabase.com/docs/guides/database/connecting-to-postgres).

## Steps 4–8: Recovery, network, domains, Auth and limits

Collect dated project evidence for the checklist. A backup restore is a change,
not an inspection: use an isolated approved target and a separately reviewed plan.
PITR, custom domains and capacity changes are conditional features with their own
cost decisions. Do not change plan tiers to make a checklist pass.

Use project-specific settings and official endpoint limits. Network restrictions
on SQL connections do not replace Data API authentication, RLS or application
controls. Verify Auth redirects and delivery without exposing tokens or user data.

## Step 9: Readiness and monitoring

Use the bounded helper in [examples.md](examples.md). The expected sentinel,
identity and route-access policy must already be approved. Record readiness for
that one query separately from Auth, Storage, Realtime and application journeys.
A public service-status page or successful CLI version command proves none of them.

## Step 10: Function deployment

Prepare a named function and tested handler at the approved source revision.
Confirm the exact project and handler configuration before execution. If the
operator has explicitly approved this deployment, the CLI v3 form is:

```bash
: "${APPROVED_PROJECT_REF:?Set the reviewed project reference}"
./node_modules/.bin/supabase functions deploy process-webhook --remote="$APPROVED_PROJECT_REF"
```

`APPROVED_PROJECT_REF` must be supplied from the reviewed plan; it is not a secret
or an invitation to infer a target. Deployment is a remote mutation and can incur
usage costs. Do not run this as a readiness probe or deploy every function blindly.

Set secrets through the provider dashboard or an approved temporary env file
outside the repository, with owner-only permissions and cleanup on success/failure.
The CLI supports `secrets set --env-file` with the named project. Never place
`NAME=secret-value` arguments in a command or enable shell tracing around secrets.
Do not display the env file or add it to an archive. See the
[secrets guide](https://supabase.com/docs/guides/functions/secrets).

## Step 11: Storage inspection

In the approved read-only SQL session:

```sql
SELECT id, name, public, file_size_limit, allowed_mime_types
FROM storage.buckets ORDER BY id;
SELECT policyname, roles, cmd, qual, with_check
FROM pg_policies WHERE schemaname = 'storage' AND tablename = 'objects'
ORDER BY policyname;
```

Review effective grants and object access through the application as well. These
queries do not prove signed-URL, public-download or overwrite behavior.

## Step 12: Performance evidence

Use representative staging query plans and measured latency. Catalog index-name
substring matching cannot prove an index covers a query. Dead-tuple counts alone
cannot establish physical bloat or justify a universal vacuum threshold.
`EXPLAIN ANALYZE` actually executes the query; obtain separate approval where it
can write, invoke side effects or consume significant resources. Do not enable
extensions, terminate backends or change role-wide settings during inspection.

## Step 13: Migrations

Create/review local migrations and verify the installed CLI's documented flags.
For an already linked, explicitly verified target, a remote `db push --dry-run` previews
pending migrations; it still contacts that target and is not an offline SQL
validator. Test migration replay only in an approved disposable local/staging DB.

```bash
# Remote read-only planning, only after target/contact approval:
./node_modules/.bin/supabase migration list --remote
./node_modules/.bin/supabase db push --remote --dry-run
```

These planning commands use the CLI v3 `--remote` form; inspect the locked CLI
version and its help rather than mixing flags across releases. Review the output
privately and compare it to the intended release. Stop if the
linked project cannot be independently confirmed. Apply without `--dry-run` only
after the exact migration plan receives production-change approval. A reset is
destructive; it is never a prerequisite to inspecting production readiness.

Use `supabase-upgrade-migration` for atomic generation of local TypeScript types;
direct shell redirection can truncate a good file when generation fails.

## Step 14: Final evidence

Check deployed revision, actual application journeys, identity boundaries, alerts,
restore receipts and approved residual risks. `supabase status` describes the local
stack and can expose local credentials. `inspect db table-sizes` reports sizes,
not RLS enforcement. Neither establishes production readiness or target identity.
Use documented project-specific connection checks rather than an invented
`supabase db ping --linked` command.
