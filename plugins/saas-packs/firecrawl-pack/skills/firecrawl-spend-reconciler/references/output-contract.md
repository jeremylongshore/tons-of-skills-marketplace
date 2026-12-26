# Output contract

## Input: a plan

A request or a list of requests. `endpoint` is required.

| Field | Used by | If left out |
| --- | --- | --- |
| `runs` | all | 1 |
| `limit` | crawl, search | 10,000 pages; 10 results |
| `pages` | scrape, batch | 1 for scrape; required for batch |
| `expected_pages` | scrape, batch, crawl | same as the most |
| `pdf_pages` | scrape, batch, crawl, search | 0, with a note |
| `maxCredits` | agent | 2,500, with a note |
| `minutes`, `prompt` | interact | `minutes` is required |
| `formats`, `redactPII`, `zeroDataRetention`, `checkPromptInjection`, `lockdown` | pages, or inside `scrapeOptions` | plain Markdown |

## Input: jobs and usage

A saved crawl or batch response, or a crawl-auditor receipt. A saved historical usage response has `periods`, each with
`startDate`, `apiKey` (the key's name) and `totalCredits`.

## Report

| Mode | Fields |
| --- | --- |
| `estimate` | per request: `expected`, `ceiling`, `why`, `notes`; and totals |
| `jobs` | `expected_low`, `expected_high`, `reported`, `result`, `on_error_pages`, `unpriced_pages` |
| `usage` | one row per key and month, `total`, and the balance when read from the account |

A PDF makes the expected figure a range. The billing page adds one credit per PDF page; some reported charges leave
out the first page.
