# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/audit_migration.py fixtures/project
```

Output:

```markdown
# Firecrawl migration audit

**Verdict:** findings. 5 dead, 3 breaking, 3 to review, in 6 files that mention Firecrawl.
**Checked:** 2026-12-26T12:00:00Z.
**Rules:** 38, retrieved 2026-12-26 (0 days ago).

| Status | Where | Found | Do instead |
| --- | --- | --- | --- |
| dead | fixtures/project/ingest.py:9 | app.extract( | scrape or batch scrape with a json format, or agent |
| dead | fixtures/project/package.json.example:4 | @mendable/firecrawl-js 1.29.0 | upgrade to the latest release: this one calls v1 |
| dead | fixtures/project/requirements.txt:2 | firecrawl-py 2.16.1 | upgrade to the latest release: this one calls v1 |
| dead | fixtures/project/search.mjs:2 | api.firecrawl.dev/v1/search | POST /v2/search; results move from data to data.web |
| dead | fixtures/project/search.mjs:6 | api.firecrawl.dev/v1/team/credit-usage | the /v2 path; fields become camelCase |
| breaks | fixtures/project/ingest.py:7 | parsePDF | parsers: [] for false; drop it for true |
| breaks | fixtures/project/ingest.py:8 | ignoreSitemap | sitemap: 'skip' |
| breaks | fixtures/project/ingest.py:8 | "maxDepth": | no v2 option: use the includePaths patterns in the guide. maxDiscoveryDepth counts link hops, not path segments |
| review | fixtures/project/ingest.py:7 | .scrape_url( | Depends on your SDK. SDK 1.x or 2.x: dead. Python 3.0 to 4.27: the method is missing. Python 4.28 or later: a deprecated alias that calls v2. Upgrade, then use scrape, crawl, start_crawl, get_crawl_status, get_crawl_errors, batch_scrape, start_batch_scrape or watcher |
| review | fixtures/project/ingest.py:8 | .crawl_url( | Depends on your SDK. SDK 1.x or 2.x: dead. Python 3.0 to 4.27: the method is missing. Python 4.28 or later: a deprecated alias that calls v2. Upgrade, then use scrape, crawl, start_crawl, get_crawl_status, get_crawl_errors, batch_scrape, start_batch_scrape or watcher |
| review | fixtures/project/mcp.json:3 | firecrawl-mcp 3.10.0 | upgrade to 3.23.7 or later: firecrawl_extract in this release still calls /extract |

## Changes that raise no error

- Search: the default limit is now 10, was 5. Pass limit: 5 where the code relied on it. More results also cost more.
- Extract read whole pages; scrape defaults to onlyMainContent: true. Send onlyMainContent: false where the old call had no scrapeOptions.
- With location.country set, proxy now defaults to auto, was basic.
- Methods with the new names return no success field, so `if (result.success)` is always false. The deprecated aliases still set it.
- Search results moved: data is now data.web in REST, and .web on SDK results. Code that reads the old field finds nothing.
- On a current SDK, crawl_url and crawlUrl turn maxDepth into maxDiscoveryDepth. That counts link hops, not path depth, so different pages are crawled.
- Cache: v1 always fetched a fresh page; v2 may return a copy up to 2 days old. On Firecrawl Cloud, send maxAge: 0 where freshness matters. Some self-hosted servers reject maxAge.
- A fallback from v2 to v1 now always fails. Remove it, or it hides the real error.
```

## Reading it

- Five calls are dead. Two are SDK versions: upgrading them also needs the renamed methods in `ingest.py`.
- `scrape_url` and `crawl_url` are "review" because the answer depends on the SDK. This project pins 2.16.1, so here
  they are dead too.
- A comment in `ingest.py` mentions `scrape_url(`, and one in `search.mjs` mentions a v1 URL. Neither is reported.
- `unrelated.py` uses `maxDepth` and `.extract(` from another library and never appears.
- The silent changes need a person: no error will point to them.

## After fixing one file

The two URLs in `search.mjs` were changed to v2, then the audit ran again with `--before`:

```markdown
| | Dead | Breaking | To review |
| --- | --- | --- | --- |
| Before (2026-12-26T12:00:00Z) | 5 | 3 | 3 |
| Now | 3 | 3 | 3 |

2 findings are gone and 0 are new.
```

Changing the URL is not the whole fix. The search results moved from `data` to `data.web`, so the line that reads
them must change too. That is in the silent changes, not in the findings.
