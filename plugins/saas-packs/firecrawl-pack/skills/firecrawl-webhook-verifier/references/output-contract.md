# Output contract

## Scan findings

| Finding | Sure? | Meaning |
| --- | --- | --- |
| `never-sent` | yes | `crawl.failed` or `batch_scrape.failed`, or `"failed"` in the event filter of a crawl or batch |
| `retired` | yes | an `extract.*` event |
| `unknown-event` | yes | an event name Firecrawl does not document |
| `no-signature` | read the code | the file handles events and shows no signature check |
| `optional-check` | read the code | the check seems to run only when a secret is set |
| `unsafe-compare` | read the code | the signature seems to be compared with `==` |
| `trusts-completed` | read the code | the file handles `completed` and never looks up the job |

Comments are ignored. For batch scrape, Firecrawl's docs disagree with each other about a failed event; the events page,
which is used here, says there is none.

## Probe deliveries

All are `POST` with JSON and the header `X-Firecrawl-Signature: sha256=` followed by an HMAC-SHA256 of the raw body.

| Delivery | Should |
| --- | --- |
| Signed event; the same again; unusual spacing and accents; failed page event; an event type not seen before | Answer 2xx within 10 seconds |
| No signature; wrong secret; body changed after signing; malformed signature | Answer 4xx (Firecrawl's docs use 401) |

Every payload has `metadata.synthetic: true` and a job ID of zeros, unless `--job-id` gives another.

## Report

| Field | Meaning |
| --- | --- |
| `mode`, `checked`, `checked_at` | `scan` with files or `probe` with deliveries, and when |
| `findings` | what failed; a scan adds `certain` |
| `rows` | probe only: every delivery, the HTTP answer and `passed` |
| `unread` | scan only: files that could not be read |

`--out` goes before `scan` or `probe`, and never overwrites a file.

## The regression test

`assets/test_firecrawl_webhook.py` has no network code. `deliver()` must be filled in with the project's own test client,
and the test fails until it is. It signs with the made-up value `test-secret-not-real`, and `JOB` can be set to a job that
test storage knows.
