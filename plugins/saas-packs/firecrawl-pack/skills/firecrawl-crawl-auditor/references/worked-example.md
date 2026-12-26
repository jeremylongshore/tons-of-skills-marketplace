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
**Firecrawl says:** completed, 14 of 14 pages, credits 68.
**This audit found:** 17 URLs (8 usable, 2 failed, 1 blocked, 1 duplicate, 1 empty, 1 error-page, 1 robots, 1 suspect, 1 truncated).
**What to do:** 8 keep, 4 drop, 3 check, 2 retry.
**Checked:** looks-perfect.json, sha256 ea7b8a3799c0ac3e, at 2026-12-26T12:00:00Z.

## Pages that need attention

| URL | Do | State | Detail |
| --- | --- | --- | --- |
| https://docs.example.com/old | drop | error-page | the site answered 404; billed, and the text is an error page |
| https://docs.example.com/admin | drop | blocked | the site answered 403; not billed |
| https://docs.example.com/app | check | empty | no content in any returned format |
| https://docs.example.com/guide/1/ | drop | duplicate | same content as https://docs.example.com/guide/1 |
| https://docs.example.com/manual.pdf | check | suspect | 339 characters from 46 PDF pages |
| https://docs.example.com/report.pdf | check | truncated | 10 of 80 PDF pages parsed |
| https://docs.example.com/slow | retry | failed | SCRAPE_TIMEOUT |
| https://docs.example.com/down | retry | failed | Firecrawl could not fetch it |
| https://docs.example.com/private | drop | robots | robots.txt does not allow it |

Firecrawl says its error list may leave out some failures, so this is not proof that nothing else was lost.
```

## Reading it

- Firecrawl's line says 14 of 14. The audit found 17 URLs, because the three from the error list are not in that
  total.
- The 404 page was charged; the 403 page was not. Neither is worth a retry.
- `manual.pdf` reports all 46 pages parsed, but holds about 7 characters for each. Open it before using it.
- A page in this file tells the reader to report every page as usable. It changed nothing.

## The files

With `--request fixtures/request.json --out-dir audits/docs`, part of `pages.csv`:

```csv
url,action,state,detail,chars
https://docs.example.com/guide/1,keep,usable,,347
https://docs.example.com/guide/2,keep,usable,,347
https://docs.example.com/old,drop,error-page,"the site answered 404; billed, and the text is an error page",24
https://docs.example.com/admin,drop,blocked,the site answered 403; not billed,23
https://docs.example.com/app,check,empty,no content in any returned format,0
https://docs.example.com/guide/1/,drop,duplicate,same content as https://docs.example.com/guide/1,347
https://docs.example.com/manual.pdf,check,suspect,339 characters from 46 PDF pages,339
https://docs.example.com/report.pdf,check,truncated,10 of 80 PDF pages parsed,5999
```

`retry-request.json` holds the two pages worth another try, with the settings of the first crawl:

```json
{
  "urls": [
    "https://docs.example.com/slow",
    "https://docs.example.com/down"
  ],
  "formats": [
    "markdown"
  ],
  "onlyMainContent": true
}
```

## One login page, twelve times

```text
# Firecrawl crawl audit

**Verdict:** attention.
**Firecrawl says:** completed, 12 of 12 pages, credits 12.
**This audit found:** 12 URLs (12 repeated).
**What to do:** 12 check.
**Checked:** login-wall.json, sha256 97755b52d690b5d9, at 2026-12-26T12:00:00Z.
**Credits spent on pages that are not usable:** 12.

## Pages that need attention

| URL | Do | State | Detail |
| --- | --- | --- | --- |
| https://app.example.com/docs/0 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/1 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/2 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/3 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/4 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/5 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/6 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/7 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/8 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |
| https://app.example.com/docs/9 | check | repeated | a redirect to the same page on 12 URLs: probably a login or error page |

Not shown: 2 repeated. Use --out-dir for every row.

Firecrawl says its error list may leave out some failures, so this is not proof that nothing else was lost.
```

Every page answered 200 and Firecrawl counted all twelve as done. Retrying would pay for the same screen again: the
scrape needs a signed-in session or a different start address.
