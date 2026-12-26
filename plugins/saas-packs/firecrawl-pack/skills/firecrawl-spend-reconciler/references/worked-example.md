# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/reconcile_spend.py estimate fixtures/plan.json --rate hobby
```

Output:

```markdown
# Firecrawl credit estimate

**Most it can cost:** 92516 credits ($154.50 at the hobby top-up rate).
**Expected:** unknown: an agent run has no fixed price.

| Request | Runs | Expected | At most | Made of |
| --- | --- | --- | --- | --- |
| docs crawl | 1 | 90000 | 90000 | page 1, json +4, redactPII +4 |
| weekly search | 4 | 16 | 16 | search 4 |
| research | 1 | unknown | 2500 | - |

## Notes

- docs crawl: limit is not set: this crawl can take 10000 pages.
- docs crawl: PDFs cost extra for every PDF page, and no pdf_pages figure was given.
- research: agent runs have no fixed price: only the cap is known.
- research: maxCredits is not set, so the cap is 2500.

Prices read 2026-12-26, 0 days ago.
```

## Reading it

- The crawl is nearly the whole cost: no limit, and 9 credits a page.
- Eleven search results cost 4 credits, not 3: searches are charged for each 10 results, rounded up.
- The agent run has no expected cost, so the total has none either. Its cap still counts towards the most.
- Setting `limit: 500` on the crawl would bring its most down to 4,500 credits.
