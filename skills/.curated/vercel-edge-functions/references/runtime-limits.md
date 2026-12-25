# Runtime limits

Read from Vercel's documentation on 2026-12-25. Check the linked page before relying on a number.

| Limit | Edge runtime | Node.js runtime |
|-------|--------------|-----------------|
| Bundle size | 1 MB Hobby, 2 MB Pro, 4 MB Enterprise, after gzip | 250 MB uncompressed |
| Duration | Must start responding within 25 seconds; can stream for up to 300 seconds | 300 seconds by default; Pro can raise it to 800 |
| APIs | A subset of Web and Node.js APIs | All Node.js APIs |
| Dynamic code | Blocked: `eval`, `new Function`, compiling WebAssembly from a buffer | Allowed |
| Default region | Closest to the request | The project's function region |

Both runtimes run on Fluid compute and are priced on active CPU time.

Routing Middleware also has request limits: a 14 KB URL, a 4 MB body, 64 headers and 32 KB for
each header.

Sources:

- [Edge runtime](https://vercel.com/docs/functions/runtimes/edge)
- [Function limits](https://vercel.com/docs/functions/limitations)
- [Function duration](https://vercel.com/docs/functions/configuring-functions/duration)
- [Routing Middleware](https://vercel.com/docs/routing-middleware)
