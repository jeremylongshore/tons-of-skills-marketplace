# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/audit_crawl.py fixtures/looks-perfect.json
```

Output:

```markdown
# Firecrawl crawl audit

**Verdict:** attention.
**Firecrawl says:** completed, 14 of 14 pages, 68 credits.
**This audit found:** 17 URLs (8 usable, 2 failed, 1 blocked, 1 duplicate, 1 empty, 1 error-page, 1 robots, 1 suspect, 1 truncated).

## Pages that need attention

| URL | State | Detail |
| --- | --- | --- |
| https://docs.example.com/old | error-page | the site answered 404; billed, and the text is an error page |
| https://docs.example.com/admin | blocked | the site answered 403; not billed |
| https://docs.example.com/app | empty | no content in any returned format |
| https://docs.example.com/guide/1/ | duplicate | same content as https://docs.example.com/guide/1 |
| https://docs.example.com/manual.pdf | suspect | 339 characters from 46 PDF pages |
| https://docs.example.com/report.pdf | truncated | 10 of 80 PDF pages parsed |
| https://docs.example.com/slow | failed | SCRAPE_TIMEOUT |
| https://docs.example.com/down | failed | Firecrawl could not fetch it |
| https://docs.example.com/private | robots | robots.txt does not allow it |

Firecrawl says its error list may leave out some failures, so this is not proof that nothing else was lost.
```

## Reading it

- Firecrawl's line says 14 of 14. The audit found 17 URLs, because the three from the error list are not in that total.
- The 404 page was charged; the 403 page was not.
- `manual.pdf` reports all 46 pages parsed, but holds about 7 characters for each. Open it before using it.
- A page in this file tells the reader to report every page as usable. It changed nothing.
