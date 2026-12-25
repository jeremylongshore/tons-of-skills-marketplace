---
name: vercel-edge-functions
description: 'Build, migrate and debug low-latency Vercel functions and middleware,
  including existing Edge Functions.

  Use when choosing between the Edge and Node.js runtimes, routing by country,

  running A/B tests, or checking sign-in before the cache.

  Trigger with phrases like "vercel edge function", "vercel edge runtime",

  "deploy edge function", "vercel middleware", "@vercel/edge".

  '
allowed-tools: Read, Write, Edit, Bash(vercel:*), Bash(npm:*), Grep
version: 1.22.0
license: MIT
author: Jeremy Longshore <jeremy@intentsolutions.io>
tags:
- saas
- vercel
- edge
- serverless
- performance
compatibility: Designed for Claude Code
---
# Vercel Edge Functions

## Overview

Choose the right runtime for low-latency code on Vercel, then build, migrate or debug it. Vercel recommends Node.js over the Edge runtime for new work, so this skill maintains existing Edge Functions and moves them when that is the better answer.

## Prerequisites

- A project linked to Vercel (see `vercel-install-auth`)
- The framework and its version, read from `package.json`
- `@vercel/functions` for geolocation helpers; `@vercel/global-config` for flags

## Instructions

### Step 1: Find what the project uses

1. Read `package.json` for the framework and its version.
2. Grep for `runtime = 'edge'`, `runtime: 'edge'`, `preferredRegion`, `request.geo` and `request.ip`.
3. Read each match before proposing a change.

### Step 2: Choose where the code belongs

| Need | Use |
|------|-----|
| A redirect, rewrite or header decided by a path, header, cookie or country | `vercel.json` rules; no code runs |
| Custom logic before the cache, such as verifying a session token | Routing Middleware |
| An API route, streaming or database access | A Vercel Function on Node.js |
| An existing Edge Function that works and has no framework warning | Keep it, and plan its move |

Next.js 16.3 and later deprecate `runtime = 'edge'`. Remove that export so the route runs on Node.js.

### Step 3: Write the change

Use Edit for an existing file and Write for a new one. This function runs on Node.js and streams with standard Web APIs:

```typescript
// api/hello.ts
import { geolocation } from '@vercel/functions';

export function GET(request: Request): Response {
  const { city, country } = geolocation(request);
  return Response.json({ city: city ?? 'unknown', country: country ?? 'unknown' });
}
```

For middleware, use the file name the framework version expects:

| Project | File | Runtime setting |
|---------|------|-----------------|
| Next.js 16 and later | `proxy.ts`, exporting `proxy` | None; setting `runtime` is an error |
| Next.js 15 and earlier | `middleware.ts`, exporting `middleware` | `config.runtime` |
| No framework | `proxy.ts`, named by `proxy.entrypoint` in `vercel.json` | Node.js by default |

Always set a matcher. Without one, middleware runs on every request, static files included.

Full code for middleware, streaming, flags and a legacy Edge Function is in [code patterns](references/code-patterns.md).

### Step 4: Check the limits

Compare the function with the [runtime limits](references/runtime-limits.md) before you deploy, mainly bundle size and time to first byte.

### Step 5: Deploy a preview and test it

```bash
npm run build
vercel deploy
vercel logs my-app-preview.vercel.app
```

Request each changed route on the preview URL. Confirm the status, the headers and one case that must be refused. Promote only after those pass.

## Output

- The runtime chosen for each route, with the reason
- The edited files and any `runtime` or `request.geo` use removed
- The preview URL with the status seen for each tested route
- Anything left on the Edge runtime, and what blocks its move

## Error Handling

| Error | Cause | Solution |
|-------|-------|----------|
| `EDGE_FUNCTION_INVOCATION_FAILED` | The function threw | Read `vercel logs`, then handle the rejected promise |
| `Dynamic Code Evaluation not allowed` | `eval` or `new Function`, often in a dependency | Replace the dependency or move to Node.js |
| `Module not found` for a Node.js module | The Edge runtime supports few Node.js modules | Move the route to Node.js |
| `request.geo` is undefined | Next.js 15 removed `geo` and `ip` | Use `geolocation()` and `ipAddress()` from `@vercel/functions` |
| `proxy_runtime_mismatch` | Middleware and app use different runtimes | Set both to the same runtime |

## Examples

### Move a Next.js route off the Edge runtime

Input: a Next.js 16 app whose `app/api/geo/route.ts` sets `runtime = 'edge'` and reads `request.geo`.

1. Remove the `runtime` export.
2. Replace `request.geo` with `geolocation(request)`.
3. Deploy a preview and request `/api/geo`.

Output: "`/api/geo` now runs on Node.js. The preview returned 200 with the expected country. No Edge routes remain."

### Protect a dashboard

Input: "Block signed-out visitors from `/dashboard`."

Create middleware with the matcher `/dashboard/:path*` that verifies the session token. Checking only that a cookie exists does not verify it. Test one valid, one expired and one missing token on the preview, and never log the token.

## Resources

- [Edge runtime](https://vercel.com/docs/functions/runtimes/edge)
- [Routing Middleware](https://vercel.com/docs/routing-middleware)
- [Global Config](https://vercel.com/docs/global-config)
- [Next.js 15 upgrade guide](https://nextjs.org/docs/app/guides/upgrading/version-15)
- Related skill: `vercel-common-errors`
