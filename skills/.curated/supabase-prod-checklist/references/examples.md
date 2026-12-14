# Production examples and their boundaries

## Bounded database readiness probe

Use a synthetic `_health_check` table with one expected `id = 'readiness-v1'`
row and a reviewed read policy for the monitoring identity. Creating that table
or policy is a separate approved migration. The probe never creates it, broadens
permissions or retries using an admin key. A filtered/empty result is unavailable.

Pass an already configured client for that identity. For user requests, build a
request-scoped client from the verified session using the project's reviewed SSR
integration; do not reuse a privileged global client. Protect or rate-limit the
route at the application boundary. This helper does not authenticate callers or
prove the rest of the application is ready.

```javascript
export async function databaseReadiness(client, timeoutMs = 1500) {
  // Local probe budget, not a Supabase service limit; cap operator configuration.
  if (!Number.isInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 10000) {
    throw new RangeError('Readiness timeout must be an integer from 1 to 10000 ms');
  }
  const controller = new AbortController();
  let timer;
  let ready = false;
  try {
    const deadline = new Promise((resolve) => {
      timer = setTimeout(() => {
        controller.abort();
        resolve({ data: null, error: true });
      }, timeoutMs);
    });
    const request = client
      .from('_health_check')
      .select('id')
      .eq('id', 'readiness-v1')
      .limit(1)
      .abortSignal(controller.signal);
    const result = await Promise.race([request, deadline]);
    ready = result?.error === null && Array.isArray(result?.data) &&
      result.data.length === 1 && result.data[0]?.id === 'readiness-v1';
  } catch {
    // Do not disclose exception messages, query details, tokens or response bodies.
    ready = false;
  } finally {
    clearTimeout(timer);
  }
  return Response.json(
    { check: 'database-readiness', status: ready ? 'ready' : 'unavailable' },
    { status: ready ? 200 : 503, headers: { 'Cache-Control': 'no-store' } },
  );
}
```

The explicit deadline returns even if a transport ignores cancellation; the SDK
abort signal also requests cancellation of the underlying request. It does not
prove a server-side query was canceled. Check support against the locked SDK's
[abort-signal reference](https://supabase.com/docs/reference/javascript/db-abortsignal).
The runtime must provide `Response`, `AbortController` and timers.

Verify an expected row succeeds; empty/wrong/malformed rows, returned errors,
rejections and stalled requests must fail. Check that private error text never
appears in the response and that responses cannot be cached. An error-free empty
query must not pass merely because RLS silently filtered every row.

## Scoped RLS policy example

For an application whose intended contract is public published posts, author-owned
writes and deletion of own drafts only, review this migration against existing
policies and grants. PostgreSQL combines permissive policies; adding these does
not neutralize an older broad policy. Apply only after the change boundary.

```sql
ALTER TABLE public.posts ENABLE ROW LEVEL SECURITY;
CREATE POLICY "Public read published" ON public.posts
  FOR SELECT TO anon, authenticated USING (status = 'published');
CREATE POLICY "Authors read own" ON public.posts
  FOR SELECT TO authenticated USING (auth.uid() = author_id);
CREATE POLICY "Authors create own" ON public.posts
  FOR INSERT TO authenticated WITH CHECK (auth.uid() = author_id);
CREATE POLICY "Authors update own" ON public.posts
  FOR UPDATE TO authenticated USING (auth.uid() = author_id)
  WITH CHECK (auth.uid() = author_id);
CREATE POLICY "Authors delete own drafts" ON public.posts
  FOR DELETE TO authenticated USING (auth.uid() = author_id AND status = 'draft');
```

These policies assume the named table, columns and roles exist and have only the
necessary grants. Test anonymous reads/writes, own and other-user drafts, forged
ownership on insert/update, and deletion of published posts. Adapt publication
permissions to the actual product; this example allows authors to publish their
own rows and does not establish multi-tenant isolation by itself.

## Storage upload example

For a private `avatars` bucket and a reviewed `user-id/object-name` path contract:

```sql
CREATE POLICY "Users upload own avatars" ON storage.objects
  FOR INSERT TO authenticated
  WITH CHECK (
    bucket_id = 'avatars'
    AND auth.uid()::text = (storage.foldername(name))[1]
  );
```

An INSERT policy does not grant overwrite, download or deletion rights. Review
those separately. Test another user's path, missing identity, wrong bucket and
oversized/forbidden-type objects. Public bucket downloads need a separate exposure
decision; a SELECT policy alone does not describe all public URL behavior.

## Webhooks and rollback

Use the provider-specific contract in `supabase-webhooks-events`: authenticate
raw input before writes, bound payloads, validate replay/event identity, and return
success only after the contract's required durable receipt. The production checklist
does not supply an unauthenticated admin-write receiver.

Rollback requires the previous reviewed application artifact and tested SQL/data
recovery steps. Creating an empty migration file is preparation, not rollback.
PITR is a separately approved restore with its own target, downtime, external-system
reconciliation and possible loss of later writes.
