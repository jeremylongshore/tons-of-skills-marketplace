# Collection and pre-transmission review

## Choose the actual SDK contract

Read the package lock and enabled integrations before choosing options. Primary
references checked 2026-12-01:

- [Node options](https://docs.sentry.io/platforms/javascript/guides/node/configuration/options/):
  `dataCollection` is documented from 10.57.0. Its use in v10 and its defaults in
  v11 differ from the legacy `sendDefaultPii` path. Do not mix them blindly.
- [Python collection](https://docs.sentry.io/platforms/python/data-management/data-collected/):
  the current page describes v3; select the corresponding version for a v2 app.
- [JavaScript collection](https://docs.sentry.io/platforms/javascript/data-management/data-collected/):
  explicit `setUser` values are separate from automatic identity collection.
- [SDK scrubbing](https://docs.sentry.io/platforms/javascript/data-management/sensitive-data/):
  error/message, span, log, metric and transaction hooks have separate coverage.

Keep automatic PII collection disabled using the supported controls for the
installed version, but do not treat one flag as a complete policy. Explicit
fields, URL paths, integrations and other payloads need their own review. A
hash or internal ID can still link records; do not label it anonymous by default.
If versions or primary guidance are unavailable, return a configuration gap.

## Inventory before filtering

For every enabled producer, record the approved fields, actual hook/control,
synthetic input, captured outbound payload and observed result. Remove collection
at its source when it is unnecessary. Regex substitution and a denylist of a few
headers do not prove completeness. Do not leave an unparseable body unchanged
under a claim that it was scrubbed; drop/restrict it or hold the proposal.

Keep authentication material, cookies, query strings, request/response bodies,
user/context/extra values, messages, nested arrays, stack-local/source context,
breadcrumbs and additional integrations in the review. Test what the running
application enables rather than assuming the default configuration matches it.

## Synthetic verification matrix

Use unique synthetic canaries, never real PII, credentials or patient records.
Intercept or disable the transport and prevent background submissions. The
selected project's test runner should exercise its own proposed controls:

| Input / scenario                                                   | Expected evidence                                                                                         |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------- |
| Case-varied sensitive header keys and nested arrays                | Disallowed canaries absent from the captured outbound data.                                               |
| Non-JSON body, embedded query/path value and explicit user context | Each path has a defined outcome; unsupported handling is not silently called scrubbed.                    |
| Breadcrumb, log, span, replay, attachment and enabled AI/MCP path  | A result for that producer or an explicit untested/disabled status; an error-hook test does not cover it. |
| Withheld required consent and an earlier client instance           | No disallowed submission through any tested path; lifecycle gaps remain unknown.                          |
| Filter exception, malformed input or unsupported payload           | The proposed failure behavior preserves the policy boundary; no raw debug dump.                           |

Compare allowed functionality separately so an overbroad filter is visible.
Record the exact SDK/configuration revision and test environment. A local
transformation pass establishes only that fixture's behavior; it does not prove
a deployed SDK, server-side settings or a universal zero-PII property.
