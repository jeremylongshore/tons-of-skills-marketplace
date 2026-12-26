# Output contract

Labels: **docs** is documented by Firecrawl; **ours** is defined by this skill. Nothing here has been seen in a live
response.

## Input

| Input | Notes |
| --- | --- |
| `GET /v2/crawl/{id}` or `/v2/batch/scrape/{id}` response | docs. Add the `/errors` response with `--errors`, or under `errors_response` |
| The same, saved from the Python SDK | snake_case names are read as the API's names |
| A `/v2/scrape` response, or a list of page objects | a list has no job status or counters, so it is never fully clean |
| A receipt from `capture_job.py` | sizes and hashes instead of text |

`--expected` takes a sitemap, a saved map response, or a text file with one full URL per line. A sitemap index, or an entry
that is not a full URL, is refused. Paths are compared with their upper and lower case.

## States and actions (ours)

| State | Rule | Action |
| --- | --- | --- |
| `usable` | none of the rules below | keep |
| `duplicate` | same content hash as an earlier page | drop |
| `error-page`, `blocked` | the site answered 400 or above; 401 or 403 | drop |
| `robots`, `skipped` | listed in `robotsBlocked`; code `EXTERNAL_LINK` | drop |
| `temporary` | the site answered 408, 429 or 500 and above | retry |
| `failed` | in the error list | retry |
| `missing` | on the `--expected` list and nowhere in the result | retry |
| `empty` | no content, empty Markdown, or JSON without any value | check |
| `truncated` | `totalPages` is above `numPages` | check |
| `suspect` | under 200 characters of Markdown, a PDF of 3 or more pages with under 200 characters each, no status code, or marked partial or in error | check |
| `repeated` | the same text, or a redirect to the same address, on at least 3 URLs and more than 10% of the pages; for jobs without text, the same JSON or summary on more than half | check |

The 200-character and 10% limits are our choice, not Firecrawl's.

## Files

| File | Holds |
| --- | --- |
| `pages.csv` | `url`, `action`, `state`, `detail`, `chars`. URLs keep their query and lose credentials and fragment |
| `audit.md` | the printed report. A URL query is shown as `?...` |
| `retry-request.json` | `urls` plus the original scrape settings, for `POST /v2/batch/scrape`. Webhooks are left out |

All are created for the owner only, in a folder that must not already hold them.

## Report fields (`--json`)

| Field | Meaning |
| --- | --- |
| `verdict` | `usable`, `attention` or `nothing-to-audit` |
| `input`, `input_sha256`, `checked_at` | what was checked, and when |
| `job` | Firecrawl's own figures; null means not reported |
| `pages`, `states`, `actions` | URLs seen, and how many have each state and action |
| `credits_on_unusable_pages` | from each page's `creditsUsed`; duplicates are not counted |
| `from_cache` | pages served from Firecrawl's cache, and the oldest date |
| `warnings` | reasons that pages may be missing from the file |
