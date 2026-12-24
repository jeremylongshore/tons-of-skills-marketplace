# Integration Pitfalls

## Pitfall 5: Release Version Mismatch Between SDK and Source Maps

Sentry matches error stack frames to source maps using the `release` field. If SDK and CLI use different release strings, source maps never apply and you get minified traces.

```typescript
// WRONG — version mismatch
// SDK:  Sentry.init({ release: "1.2.3" })
// CLI:  sentry-cli releases new "v1.2.3"   (note the "v" prefix)

// RIGHT — single source of truth
const SENTRY_RELEASE = `myapp@${process.env.GIT_SHA}`;
Sentry.init({ release: SENTRY_RELEASE });
```

```bash
# CI — same variable for SDK and CLI
export SENTRY_RELEASE="myapp@$(git rev-parse --short HEAD)"
npx sentry-cli releases new "$SENTRY_RELEASE"
npx sentry-cli sourcemaps upload --release="$SENTRY_RELEASE" --url-prefix="~/static/js" ./dist/
npx sentry-cli releases finalize "$SENTRY_RELEASE"
```

## Pitfall 9: Ignoring `429 Too Many Requests`

When quota is exceeded, Sentry returns 429 and the SDK silently drops events. Without monitoring, you lose data during peak traffic.

Inspect applicable cooldown/category headers and the installed SDK's native
handling. A `beforeSend` flag without an actual transport failure signal is not
an outage circuit breaker, and a locally returned event ID does not prove remote
health. Do not add an immediate retry loop or use a hook to recover an earlier
sampling/filter drop. Review any additional breaker against version-specific
signals, bounded concurrency/deadlines and inert failure fixtures before use.

---
*[Tons of Skills](https://tonsofskills.com) by [Intent Solutions](https://intentsolutions.io) | [jeremylongshore.com](https://jeremylongshore.com)*
