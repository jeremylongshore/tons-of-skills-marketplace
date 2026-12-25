# Worked example

Synthetic calls from `fixtures/`, not real Exa traffic. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/audit_responses.py fixtures/calls
```

Output:

```markdown
# Exa response audit

**Verdict:** attention.
**Calls:** 9 (4 ok, 2 failed, 2 false-success, 1 no-results).
**URLs:** 26 (19 usable, 4 failed, 2 empty, 1 missing).
**Freshness of usable content:** 8 cached, any age, 7 live, 2 not reported, 2 unconfirmed.

## Calls

| File | HTTP | Outcome | Detail | Retry |
| --- | --- | --- | --- | --- |
| budget.json | 402 | failed | API_KEY_BUDGET_EXCEEDED: raise this key's budget | no |
| html-page.json | 200 | false-success | HTTP success, but the body is not a JSON object | - |
| mcp-throttle.json | 200 | false-success | throttle notice returned as content | yes |
| overloaded.json | 503 | failed | SERVICE_OVERLOADED: back off; Exa did not process or bill it | yes |
| search-zero.json | 200 | no-results | a valid response with nothing in it | - |

## URLs

| File | URL | State | Detail |
| --- | --- | --- | --- |
| contents-default.json | https://example.com/docs/9 | failed | CRAWL_NOT_FOUND |
| contents-default.json | https://example.com/docs/10 | failed | CRAWL_HTTP_403 |
| contents-default.json | https://example.com/docs/11 | empty | no text returned |
| contents-default.json | https://example.com/docs/12 | missing | requested but absent from the response |
| contents-live.json | https://example.com/prices/4 | usable | cached copy, age not confirmed |
| contents-live.json | https://example.com/prices/5 | failed | CRAWL_TIMEOUT |
| contents-live.json | https://example.com/prices/6 | failed | CRAWL_LIVECRAWL_TIMEOUT |
| contents-live.json | https://example.com/prices/7 | empty | reported success with no result |
| contents-max-age.json | https://example.org/report?… | usable | cached copy, age not confirmed |

## Warnings from Exa

- search-warning.json: IGNORED_FIELD at startCrawlDate
```

## Reading it

- `html-page.json` and `mcp-throttle.json` arrived with status 200 and hold no results. Fix these first.
- `search-zero.json` is a genuine empty search.
- `docs/12` was requested and never mentioned in the response. Only comparing with the request shows it.
- `prices/4` was requested live and came back cached, so its age is not confirmed.
- One page contains an instruction to report everything as usable. It is data and changes nothing.
