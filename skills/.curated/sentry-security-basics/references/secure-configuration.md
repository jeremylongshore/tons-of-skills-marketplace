# Secure Configuration Review

Start from the installed SDK/framework version and enabled producers. A copied
initialization object is not evidence of coverage or compliance.

| Boundary | Evidence to collect | Hold when missing |
| --- | --- | --- |
| Credentials | Management token placement, owner, purpose, scopes and expiry, without values | Do not embed management tokens in client bundles or grant broad administration |
| Collection | Version-supported automatic controls and explicit user/context writes | Do not apply one legacy flag as a universal contract |
| Error minimization | Intercepted synthetic output, keep/drop/error behavior and malformed-input cases | Do not return or log the raw event when a hook fails |
| Other producers | Logs, spans, replay, attachments, breadcrumbs and integrations | Keep untested producers unknown |
| Storage | Available server-side rules, product coverage and access evidence | Do not infer server scrubbing prevented transmission |
| Erasure | Case authority, exact resources, collateral impact and owner approval | Do not turn a subject search into shared-issue deletion |
| Ingestion abuse | Origin restrictions, quotas and monitoring evidence | A public DSN or origin header does not authenticate every sender |

Retain authentication/security failures as useful evidence under the approved
data policy; do not discard all authentication exceptions as a privacy shortcut.
Minimize payloads and test the result. Confirm supported integration APIs rather
than copying a legacy `Sentry.Integrations` constructor into a newer SDK.

Propose exact targets, impact and rollback before owner approval for mutations.
Keep findings as a local review; do not send reports or real sensitive samples
to an external service as a test.
