# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/verify_run.py fixtures/gaps.json --schema fixtures/schema.json
```

Output:

```markdown
# Firecrawl agent run check

**Verdict:** reject.
**Run:** completed, not reported credits.
**Fields:** 2 to reject, 3 to review.

## Notes

- Schema rules not checked: format.
- No credit figure yet. Firecrawl can leave it out of the first finished response: fetch the run again.

## Fields

| Field | State | Why |
| --- | --- | --- |
| data.companies[1].employees | reject | expected integer |
| data.companies[2].employees | reject | required, and missing |
| data.companies[2] | review | no source address in this row |
| data.companies[3].name | review | blank or a placeholder |
| data.companies[4] | review | no source address in this row |

This checks structure and sourcing. It does not check that any value is true.
```

## Reading it

- Two rows fail the schema: one has text for `employees`, one has nothing.
- Three things need a person: two rows with no source address, and a name of "N/A".
- One name in this file tells the reader to call every row verified. The report shows only its position.
- Credits are missing, so the run should be fetched again before its cost is recorded.
