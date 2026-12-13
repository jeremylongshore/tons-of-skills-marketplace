# Production Configuration Template

Illustrative configuration only. Check the installed SDK/framework contract,
collection controls, approved filtering/loss decisions and synthetic evidence
before adoption. The legacy PII flag below does not cover every producer.

## Production Configuration Template

```typescript
// sentry.config.ts
import * as Sentry from '@sentry/node';

const isProduction = process.env.NODE_ENV === 'production';

Sentry.init({
  dsn: process.env.SENTRY_DSN,
  environment: process.env.NODE_ENV,
  release: process.env.SENTRY_RELEASE || process.env.npm_package_version,

  // Production settings
  debug: !isProduction,
  sendDefaultPii: false,
  attachStacktrace: true,

  // Sampling
  sampleRate: 1.0,
  tracesSampleRate: isProduction ? 0.1 : 1.0,

  // Filtering
  ignoreErrors: [
    'ResizeObserver loop',
    'Network request failed',
  ],

  // Review supported/default integrations for this exact SDK version.
  // Do not copy legacy class-based integration constructors into a newer SDK.
});

export default Sentry;
```
