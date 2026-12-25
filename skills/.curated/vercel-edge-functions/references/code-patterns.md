# Code patterns

Checked against Vercel's and Next.js's documentation on 2026-12-25.

## Middleware in Next.js 16 and later

```typescript
// proxy.ts, beside app/ or pages/
import { geolocation } from '@vercel/functions';
import { NextRequest, NextResponse } from 'next/server';

export function proxy(request: NextRequest) {
  const { country } = geolocation(request);
  if (country === 'DE' && request.nextUrl.pathname === '/') {
    return NextResponse.redirect(new URL('/de', request.url));
  }

  const response = NextResponse.next();
  if (!request.cookies.has('ab-bucket')) {
    response.cookies.set('ab-bucket', Math.random() < 0.5 ? 'a' : 'b');
  }
  response.headers.set('X-Content-Type-Options', 'nosniff');
  return response;
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|favicon.ico).*)'],
};
```

In Next.js 15 and earlier, name the file `middleware.ts` and the function `middleware`.
A redirect that depends only on the country needs no code: use a configuration redirect.

## Middleware without a framework

```typescript
// proxy.ts, set as proxy.entrypoint in vercel.json
import { geolocation, next } from '@vercel/functions';

export default function proxy(request: Request) {
  const url = new URL(request.url);
  const { country } = geolocation(request);
  if (url.pathname === '/about' && country === 'SE') {
    return Response.redirect(new URL('/se/about', request.url), 302);
  }
  return next();
}
```

```json
{
  "proxy": { "entrypoint": "proxy.ts", "matcher": ["/about/:path*"] }
}
```

## Streaming from a function

```typescript
// api/stream.ts
export function GET(): Response {
  const encoder = new TextEncoder();
  const stream = new ReadableStream({
    async start(controller) {
      for (let i = 0; i < 5; i++) {
        controller.enqueue(encoder.encode(`data: chunk ${i}\n\n`));
        await new Promise((resolve) => setTimeout(resolve, 500));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' },
  });
}
```

## Feature flags from Global Config

```typescript
// api/flags.ts
import { get } from '@vercel/global-config';

export async function GET(): Promise<Response> {
  if (await get<boolean>('maintenance_mode')) {
    return Response.json({ status: 'maintenance' }, { status: 503 });
  }
  return Response.json({ features: await get('feature_flags') });
}
```

Global Config was called Edge Config. Existing stores, the `@vercel/edge-config` package and the
`EDGE_CONFIG` variable still work. The new package reads `GLOBAL_CONFIG`. Use it for data that is
read often and changed rarely.

## An existing Edge Function, no framework

```typescript
// api/legacy.ts
export const config = { runtime: 'edge' };

export default function handler(request: Request): Response {
  const city = request.headers.get('x-vercel-ip-city');
  return Response.json({ city: city ? decodeURIComponent(city) : null });
}
```

To move it, delete the `config` export and rename `handler` to an exported `GET`.
