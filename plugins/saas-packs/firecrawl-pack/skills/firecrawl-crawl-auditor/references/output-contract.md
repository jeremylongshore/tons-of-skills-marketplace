# Output contract

Labels: **docs** is documented by Firecrawl; **ours** is defined by this skill. Nothing here has been seen in a live
response.

## Input

A saved `GET /v2/crawl/{id}` or `/v2/batch/scrape/{id}` response (docs), with the `/errors` response added under
`errors_response` (ours), or a receipt.

## Receipt (ours)

| Field | Meaning |
| --- | --- |
| `receipt_kind`, `captured_at`, `requests_sent` | what was captured, when, and how many reads it took |
| `complete`, `note` | false with a reason if any results page was not read |
| `job` | status, counters, credits and dates |
| `data` | per page: size and hash of each format, plus a short list of metadata fields |
| `errors`, `robotsBlocked` | from the error list |

URLs lose their credentials and fragment, and the query becomes a hash. Error messages are dropped; error codes are
kept.

## Report

| Field | Meaning |
| --- | --- |
| `verdict` | `usable`, `attention` or `nothing-to-audit` |
| `job` | Firecrawl's own figures |
| `pages`, `states` | URLs seen, and how many are in each state |
| `warnings` | reasons that pages may be missing from the file |
| `rows` | URL, state and detail for every page |

`suspect` for a PDF means under 200 characters per page, in a file of 3 pages or more. That limit is our choice, not
Firecrawl's.
