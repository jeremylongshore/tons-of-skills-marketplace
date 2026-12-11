# Production error triage

Preserve the endpoint, operation, sanitized code, release revision and correlation
identifier. Do not print raw errors, query details, payloads, session tokens or
credentials. A status code is a starting point, not proof of a single cause.

| Signal | Interpretation and next action |
| --- | --- |
| SQLSTATE `42501` | Insufficient privilege: inspect identity, grants and policies; never add admin credentials or `security definer` to bypass the denial |
| `PGRST301` | JWT cannot be decoded or is invalid: verify project/session configuration through the appropriate Auth workflow |
| `PGRST116` / HTTP 406 | Singular response had zero or multiple rows; neither is successful readiness evidence |
| `23505` | Unique constraint conflict: inspect intended idempotency/conflict semantics before considering an upsert |
| `23503` | Foreign key conflict: review referenced identity and ordering; do not insert an unapproved parent just to silence it |
| `57014` | Query canceled, potentially by a timeout or operator: inspect the actual cause before retrying |
| HTTP 429 | Endpoint-specific throttling or capacity pressure: inspect documented retry signals and workload budgets |
| Connection timeout | Inspect host, network/TLS, selected pool mode and saturation; a port substitution is not a diagnosis |
| Auth email delivery failure | Check the actual provider, delivery logs and configured Auth limits; do not infer a quota from plan name |
| Storage denial | Check identity, object path, bucket exposure, operation-specific policies and configured file constraints |
| Migration drift | Compare recorded history, reviewed files and actual schema; do not automatically repair history or apply generated SQL |
| Readiness unavailable | Preserve the failed signal; inspect the approved sentinel/identity without creating a table or changing privileges |

## Alerts and retries

Choose alert thresholds from the application's SLOs, traffic and recovery targets.
Record the owner, window, denominator, severity, action and tested notification
route. A fixed error count per minute has different meaning at different traffic
levels. Monitor both saturation and impact, and avoid alerting on secret/raw data.

Retries need bounded attempts, total deadlines and idempotency rules. Do not retry
authentication/authorization errors blindly. A monthly allowance is not a request
rate limit; upgrading a plan is a separate cost decision, not error handling.

## Primary references

Check the installed version and current project configuration when applying these:

- [PostgREST error meanings](https://docs.postgrest.org/en/stable/references/errors.html)
- [PostgreSQL SQLSTATE codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
- [Auth rate limits](https://supabase.com/docs/guides/auth/rate-limits)
- [Realtime limits](https://supabase.com/docs/guides/realtime/limits)
- [Edge Function limits](https://supabase.com/docs/guides/functions/limits)
- [Project usage and billing](https://supabase.com/docs/guides/platform/manage-your-usage)

Keep the date and selected limits in the project's readiness record. Do not copy a
plan-wide numeric matrix into this skill and treat it as permanent service policy.
