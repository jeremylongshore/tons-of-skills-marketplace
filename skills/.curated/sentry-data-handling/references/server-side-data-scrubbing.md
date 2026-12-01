# Server-side defense and retention evidence

Primary reference checked 2026-12-01:
[Sentry server-side scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/server-side-scrubbing/).

Review the owner's recorded organization and project settings, their effective
precedence and the relevant data types. Organization rules can override project
settings. Preserve protective defaults and have the owner review any exception;
do not disable an organization policy merely to make a project edit effective.

Default scrubbing covers selected fields and patterns. Safe Fields introduce
exceptions and can broaden retained content, so review their exact paths and
nested effects. Treat a proposed allowlist exception as a data-flow decision,
not a debugging shortcut. The earlier `applications.scrubData` JSON example was
not a verified settings API schema; do not submit it as a configuration payload.

## Verification boundary

Maintain two separate records:

1. What the intercepted application transport emits for synthetic fixtures.
2. What the effective server-side policy stores for a separately authorized,
   non-sensitive staging verification.

The second cannot establish that restricted content never left the app. Neither
record certifies legal compliance. A new rule is not evidence that historical
content was rewritten; use the [erasure review](gdpr-compliance.md) for existing data.

## Retention and downstream handling

Use actual product/plan/deployment evidence, not a universal plan table. Record
source/date, active retention settings, relevant backup information, exports,
forwarding and application-side copies. Keep an unknown category or unavailable
policy explicit. Do not promise immediate removal, reset retention to hide an
incident, or create an extra copy without an approved data-handling purpose.

If a forwarding destination has different controls, record that gap and its
owner. Changes, live verification and incident escalation require their actual
operational authority; this reference performs no account action.
