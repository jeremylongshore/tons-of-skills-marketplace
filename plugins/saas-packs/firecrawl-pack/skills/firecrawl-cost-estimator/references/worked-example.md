# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/estimate_cost.py fixtures/budget.json --budget 2000 --rate hobby
```

Output:

```markdown
# Firecrawl credit estimate

**Most it can cost:** 10000 credits ($16.70 at the hobby top-up rate).
**Expected:** 10000 credits.
**Checked:** 2026-12-26T12:00:00Z.
**Budget:** 2000 credits; this plan does not fit. Within budget: limit: 400.

| Request | Runs | Expected | At most | Made of |
| --- | --- | --- | --- | --- |
| docs crawl | 1 | 10000 | 10000 | page 1, json +4 |

Prices read 2026-12-26, 0 days ago.
```

## Reading it

- Each page costs 5 credits: 1 for the page and 4 for JSON. At `limit: 2000` that is 10,000.
- `limit: 400` keeps it inside 2,000 credits. Estimating again with that limit exits 0.
- The PDF parser is capped at one page, so no PDF can cost more than another page.

## A plan with missing caps

```text
# Firecrawl credit estimate

**Most it can cost:** 92516 credits ($154.50 at the hobby top-up rate), plus every PDF page after the first.
**Expected:** unknown: an agent run has no fixed price.
**Checked:** 2026-12-26T12:00:00Z.

| Request | Runs | Expected | At most | Made of |
| --- | --- | --- | --- | --- |
| docs crawl | 1 | 90000 | 90000 | page 1, json +4, redactPII +4 |
| weekly search | 4 | 16 | 16 | search 4 |
| research | 1 | unknown | 2500 | - |

## Notes

- docs crawl: limit is not set: this crawl can take 10000 pages.
- docs crawl: each PDF page after the first costs 5 more, and nothing caps them: set maxPages on the pdf parser.
- research: an agent run has no fixed price: only its cap is known.
- research: maxCredits is not set, so the cap is 2500.

Prices read 2026-12-26, 0 days ago.
```

- The crawl is nearly the whole cost: no limit, and 9 credits a page.
- Eleven search results cost 4 credits, not 3: searches are charged for each 10 results, rounded up.
- The agent run has no expected cost, so the total has none either. Its cap still counts towards the most.
