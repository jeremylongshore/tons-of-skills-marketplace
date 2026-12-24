# Failure handling

| Observation                                                          | Bounded next step                                                                                                               |
| -------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| An intercepted synthetic envelope still contains a prohibited canary | Locate the producer and propose/test the missing control; do not upload the sample for debugging.                               |
| Only an error hook has been tested                                   | Keep logs, spans, replay, attachments and other enabled producers unverified.                                                   |
| A collection option does not match the installed SDK                 | Read the lockfile and version-specific reference; do not claim a legacy flag overrides newer controls.                          |
| Body parsing or filtering fails                                      | Use the approved drop/restrict/hold behavior; never label unchanged content scrubbed.                                           |
| A 401 or 403 is observed                                             | Check authentication, intended resource access and the documented scope; do not grant org/project administration automatically. |
| A deletion worker returns 202                                        | Record accepted/queued status and obtain completion evidence for the exact approved operation.                                  |
| A 404 or empty result is observed                                    | Verify scope, access and resource identity; do not infer subject-specific erasure.                                              |
| One issue contains multiple subjects                                 | Hold destructive action until collateral impact and authority are explicit.                                                     |
| Retention, backups or downstream copies are unknown                  | Preserve the case gap and request evidence from its accountable owner.                                                          |
| A support bundle would include raw telemetry or credentials          | Keep it restricted; produce a minimal redacted description instead.                                                             |

See [erasure review](gdpr-compliance.md) for operation semantics and authority,
[local coverage](pii-scrubbing.md) for synthetic verification, and
[server-side review](server-side-data-scrubbing.md) for separate storage evidence.
