# Output contract

## Input

A request body as sent to Firecrawl, or a list of them, each with `endpoint`. Python names are accepted, and a batch may
keep its settings under `options`.

| Field | Used by | If left out |
| --- | --- | --- |
| `runs` | all | 1 |
| `limit` | crawl, search | 10,000 pages, with a note; 10 results |
| `urls` or `pages` | batch | required |
| `expected_pages` | scrape, batch, crawl | same as the most |
| `pdf_pages`, `pdf_files` | scrape, batch, crawl, search | the estimate says PDF pages are open; 1 file |
| `parsers` with `maxPages` | pages | PDF pages are not capped |
| `sources` | search | 1; two sources double the results |
| `maxCredits` | agent | 2,500, with a note |
| `minutes`, `prompt` | interact | `minutes` is required |
| `formats`, `redactPII`, `zeroDataRetention`, `checkPromptInjection`, `lockdown` | pages, or inside `scrapeOptions` | plain Markdown |

A field in neither the free nor the priced list is reported as NOT PRICED, and the exit code is 1.

## Report

| Field | Meaning |
| --- | --- |
| `ceiling`, `expected` | the most it can cost, and the expected cost; null when an agent run is included |
| `pdf_pages_uncapped`, `pdf_note` | whether PDF pages can add to the most, and which ones |
| `budget`, `rows[].fits_budget` | the budget, and the limit that fits it |
| `rows` | per request: `runs`, `expected`, `ceiling`, `why`, `notes` |
| `checked_at`, `prices_age_days`, `prices_stale` | when it was made, and how old the prices are |

## PDFs

A PDF is priced at one credit for each of its pages. Firecrawl's billing page can be read as one more than that. Two
public reports, 46 pages for 46 credits and 194 for 194, match the lower figure.
