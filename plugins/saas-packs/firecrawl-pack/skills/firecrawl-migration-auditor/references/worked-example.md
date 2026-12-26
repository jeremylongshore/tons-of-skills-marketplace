# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/audit_migration.py fixtures/project
```

Output:

```markdown
# Firecrawl migration audit

**Verdict:** findings. 5 dead, 5 breaking, 3 to review, in 6 files that mention Firecrawl.
**Rules:** 36, retrieved 2026-12-26 (0 days ago).

| Status | Where | Found | Do instead |
| --- | --- | --- | --- |
| dead | fixtures/project/ingest.py:9 | app.extract( | scrape or batch scrape with a json format, or agent |
| dead | fixtures/project/package.json:4 | @mendable/firecrawl-js 1.29.0 | upgrade to the latest release: this one calls v1 |
| dead | fixtures/project/requirements.txt:2 | firecrawl-py 2.16.1 | upgrade to the latest release: this one calls v1 |
| dead | fixtures/project/search.mjs:2 | api.firecrawl.dev/v1/search | POST /v2/search; results move from data to data.web |
| dead | fixtures/project/search.mjs:6 | api.firecrawl.dev/v1/team/credit-usage | the /v2 path; fields become camelCase |
| breaks | fixtures/project/ingest.py:7 | parsePDF | parsers: [] for false; drop it for true |
| breaks | fixtures/project/ingest.py:7 | .scrape_url( | scrape, crawl, start_crawl, get_crawl_status, get_crawl_errors, batch_scrape, start_batch_scrape or watcher; options become keyword arguments |
| breaks | fixtures/project/ingest.py:8 | ignoreSitemap | sitemap: 'skip' |
| breaks | fixtures/project/ingest.py:8 | maxDepth | no v2 option: use the includePaths patterns in the guide. maxDiscoveryDepth counts link hops, not path segments |
| breaks | fixtures/project/ingest.py:8 | .crawl_url( | scrape, crawl, start_crawl, get_crawl_status, get_crawl_errors, batch_scrape, start_batch_scrape or watcher; options become keyword arguments |
| review | fixtures/project/ingest.py:3 | FirecrawlApp | the Firecrawl class |
| review | fixtures/project/ingest.py:6 | FirecrawlApp | the Firecrawl class |
| review | fixtures/project/mcp.json:3 | firecrawl-mcp 3.10.0 | upgrade to 3.23.7 or later: firecrawl_extract in this release still calls /extract |

## Changes that raise no error

- Search: the default limit is now 10, was 5. Pass limit: 5 where the code relied on it. More results also cost more.
- Extract read whole pages; scrape defaults to onlyMainContent: true. Send onlyMainContent: false where the old call had no scrapeOptions.
- With location.country set, proxy now defaults to auto, was basic.
- SDK results have no success field. A test such as `if (result.success)` is now always false.
```

## Reading it

- Five calls are dead. Two are SDK versions: upgrading them also needs the renamed methods in `ingest.py`.
- A comment in `ingest.py` mentions `scrape_url(`, and one in `search.mjs` mentions a v1 URL. Neither is reported.
- `unrelated.py` uses `maxDepth` and `.extract(` from another library and never appears.
- The four silent changes need a person: no error will point to them.
