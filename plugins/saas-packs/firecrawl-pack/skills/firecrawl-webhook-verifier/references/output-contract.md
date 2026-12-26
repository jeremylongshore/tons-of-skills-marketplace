# Output contract

## Scan findings

| Finding | Meaning |
| --- | --- |
| `never-sent` | `crawl.failed` or `batch_scrape.failed`, which do not exist |
| `retired` | an `extract.*` event |
| `unknown-event` | an event name Firecrawl does not document |
| `no-signature` | the file handles events and never reads `X-Firecrawl-Signature` |
| `unsafe-compare` | no timing-safe comparison was found |
| `trusts-completed` | the file handles `completed` and never reads the job's status or errors |

## Probe deliveries

All are `POST` with JSON and the header `X-Firecrawl-Signature: sha256=` followed by an HMAC-SHA256 of the raw body.

| Delivery | Should |
| --- | --- |
| Signed event; the same again; unusual spacing and accents; failed page event; an event type not seen before | Answer 2xx within 10 seconds |
| No signature; wrong secret; body changed after signing; malformed signature | Answer 4xx (Firecrawl's docs use 401) |

Every payload has `metadata.synthetic: true` and a made-up job ID of zeros.

## Report

| Field | Meaning |
| --- | --- |
| `mode`, `checked` | `scan` with files, or `probe` with deliveries |
| `findings` | what failed |
| `rows` | probe only: every delivery, the HTTP answer and `passed` |
| `unread` | scan only: files that could not be read |
