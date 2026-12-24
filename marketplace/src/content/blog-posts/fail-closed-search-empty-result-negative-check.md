---
title: "Fail-Closed Multi-Tenant Search Makes Negative Checks Pass"
description: "An indexed:false field separates 'not searchable here' from 'nothing matched' in fail-closed multi-tenant search, so a canary grades negative checks unproven."
date: "2026-12-18"
tags: ["testing", "architecture", "typescript", "ai-agents", "debugging"]
featured: false
canonical: "https://startaitools.com/posts/fail-closed-search-empty-result-negative-check/"
---
A multi-tenant search API that returns an empty success for a tenant it does not serve makes every "this must not appear" check pass vacuously. The check cannot fail, because that empty answer looks exactly like a real "no matches."

This post covers one search backend, the live canary (a scheduled check run against the deployed service) that tests it, and the change that made its negative checks honest. You will end with a way to tell "nothing matched" apart from "not searchable here" in any search or retrieval API, including the memory layer of an agent.

## How do you tell "nothing matched" from "not searchable here"?

Search returns an empty result both when nothing matched and when the server does not index the tenant. The fix is an explicit `indexed: false` field on the response, absent on a normal search. A negative check should count as a pass only when the backend confirms it searched the tenant. Otherwise it is graded unproven, not passed.

## Why an empty search result was ambiguous

Search here is fail-closed for tenant isolation, meaning it refuses to serve data it is not bound to. The search index is bound to one tenant (one isolated customer or team workspace). For every other tenant it returns an empty success, on purpose, so it never serves another tenant's index.

That part is correct. The problem was the response. The API passed the empty result through as an ordinary zero-result page with no hits and a total count of zero. Nothing marked it as different. A client gets the same JSON for "no documents matched" and for "this server does not search your tenant."

The canary is a live check that runs against the deployed API and reports a verdict for each check. Its search checks were wrong in two opposite directions:

- Checks that an ungoverned proposal (never promoted) stays out of curated search could never fail. Searches for the probe tenant always came back empty.
- Promoted probe memories could never be found, so checks that looked for them could never succeed even when promotion worked.

Both failures had one cause. An empty result stopped meaning "nothing matched," so neither kind of check said anything about the system while the probe tenant was not indexed. The same shape, a guard with no reachable red path, is the subject of [Make the Guard Prove It Can Fail](https://startaitools.com/posts/the-gate-that-could-not-fail/).

## The fix is an indexed:false field, not an error status

The search service now asks the backend which tenant it is bound to. The real adapter already exposed that value, so the change adds it to the port interface as optional. Fakes and the SQLite fallback do not have to implement it.

```ts
export interface QmdQueryPort {
  /** The one tenant this index serves. Search for any other tenant is answered as not indexed. */
  readonly boundTenantId?: string;
  // query() is unchanged
}
```

The guard runs before the backend is queried. Ports with no bound tenant skip the branch entirely, which is why fakes and the fallback behave as before.

```ts
const indexedTenant = this.qmd!.boundTenantId;
if (indexedTenant !== undefined && query.tenantId !== indexedTenant) {
  return { hits: [], totalCount: 0, hasMore: false, indexed: false /* query, scope, page, pageSize echoed */ };
}
```

The schema field is optional, and the status stays 200. The result is a valid answer: there is nothing to return.

```ts
export const SearchResult = z.object({
  // ...existing fields
  hasMore: z.boolean(),
  /** false when this server keeps no index for the tenant. Absent when searched normally. */
  indexed: z.boolean().optional(),
});
```

The change uses a field instead of an error status, for two reasons. The empty page is a true answer, because there is nothing to return. And clients that read hits and totalCount keep working unchanged.

The first of two new tests queries a tenant the index is not bound to. The second confirms the bound tenant is searched normally, with no flag. The trimmed version below keeps the assertion that matters:

```ts
const qmd = Object.assign(new FakeQmd([row.hit]), { boundTenantId: 'team-alpha' });
const res = await app.inject({ method: 'POST', url: '/api/search', payload: { query: 'caddy', tenantId: 'team-beta' } });
expect(res.json()).toMatchObject({ hits: [], totalCount: 0, indexed: false });
expect(qmd.tenantIdSeen).toBe(false);
```

The last line matters most. The backend is never asked for a tenant it does not serve, and the empty page now says so. That test fails against the old service. After the change, the four affected suites pass: 59 tests.

## The brain_search MCP tool dropped the indexed flag

The search service change was not the end of it. The brain_search tool, exposed over the Model Context Protocol (MCP), built its own result from hits, and it dropped the new field. MCP users kept seeing a plain count of zero. The server was correct, but the fix never reached the output people actually read.

The plugin fix passes indexed:false through and adds a note naming the tenant. A normally searched tenant's result is unchanged. The change returns a non-error result, not ok:false. The caller's token did authenticate and the answer is true, and an error would break callers that treat any error as an outage. The remote-server suite passes, 56 of 56.

Every layer that rebuilds a response is a place the flag can disappear, so check each one.

## Grading canary negative checks as unproven

The canary's search checks now sit in an unproven list inside its receipt (a machine-written record proving a step really ran), not under pass. A live run against the deployed API produced 23 passing checks, 3 listed unproven (the canary's search assertions), and an overall PASS.

Each check gets one of three verdicts:

- Fail: the check ran and the system is wrong.
- Pass: the check ran and the system is right.
- Unproven: the check depends on a scope the system does not serve, so it claims nothing either way.

## Why not an error, a fail, or a pass?

Three obvious alternatives lost. An error status breaks any caller that treats errors as outages, which is why the MCP tool also kept a non-error shape. Failing the search checks would make the canary fail by design, and a canary that fails by design gets ignored. Passing them would write a receipt that says a check was proven when it could never have failed. Unproven says what the check cannot show. An earlier version of the same rule is in [What a Skipped Check Is Worth in CI](https://startaitools.com/posts/the-skip-that-counted-as-a-pass/), where a skipped check folded into pass.

| Option | What it would record | Why it lost |
|---|---|---|
| Error status | The request failed | Breaks any caller that treats errors as outages |
| Fail the search checks | The system is wrong | A canary that fails by design gets ignored |
| Pass the search checks | The system is right | The check could never have failed |
| Unproven (chosen) | The check cannot show either way | States exactly what the check cannot prove |

## What code review caught in the canary change

The review of the canary change found three issues, fixed in a follow-up commit. Each one is a way the canary could be wrong about what it tested or what it left behind.

1. The admin-write guard did not pin the tenant to the synthetic-probe tenant.
2. A throw after promotion left an active synthetic memory behind. A finally block now cleans it up, and a check named for cleanup after failure covers that path.
3. The on-deploy proof read the tier from the login shell, not from the service's own environment.

## What is still unproven

The API still indexes one tenant. Search checks against any other tenant stay unproven until that changes. The fix changes what a negative check can claim. It does not make search work for more tenants. The canary's documentation now says what it proves and what it does not.

No cost or duration was recorded for this work, so none appears here. What exists is three pull requests across three repositories, with the test counts and live run described above. The server change is at https://github.com/jeremylongshore/bobs-big-brain-registrar/pull/518.

## Use this

- Before a "not in results" assertion counts as a pass, assert that the backend reports it searched the tenant.
- Add an optional not-searched flag to your search response, and check every layer that rebuilds the result still passes it through.
- Give your canary an unproven verdict between pass and fail, and list every check that depends on a scope the system does not serve.

## Frequently asked questions

### Should a search API return an error for a tenant it does not index?

No, not in this case. The answer is valid because there is nothing to return, so the server keeps the 200 status and returns an empty page with an explicit `indexed: false` field. Clients that read hits and totalCount keep working unchanged, and the MCP tool keeps the same non-error shape because an error would break callers that treat any error as an outage.

### Why can a negative search check pass without finding anything?

An empty result looks the same whether nothing matched or the tenant is not served, so a check that a result must not appear passes by construction. The canary now grades those checks unproven instead of pass. Passing them would record a proof for a check that could never have failed.

<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "FAQPage",
  "mainEntity": [
    {
      "@type": "Question",
      "name": "Should a search API return an error for a tenant it does not index?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "No, not in this case. The answer is valid because there is nothing to return, so the server keeps the 200 status and returns an empty page with an explicit indexed: false field. Clients that read hits and totalCount keep working unchanged, and the MCP tool keeps the same non-error shape because an error would break callers that treat any error as an outage."
      }
    },
    {
      "@type": "Question",
      "name": "Why can a negative search check pass without finding anything?",
      "acceptedAnswer": {
        "@type": "Answer",
        "text": "An empty result looks the same whether nothing matched or the tenant is not served, so a check that a result must not appear passes by construction. The canary now grades those checks unproven instead of pass. Passing them would record a proof for a check that could never have failed."
      }
    }
  ]
}
</script>

## Related Posts

- [Five fail-open bugs in an AI agent where 'nothing to check' passed](https://startaitools.com/posts/empty-is-not-clean/)
- [Every verdict carries the scope it ran, with four same-day cases](https://startaitools.com/posts/a-green-result-only-covers-what-it-ran/)
- [A CI check that passes without reading anything](https://startaitools.com/posts/ci-check-passes-without-reading-anything/)
