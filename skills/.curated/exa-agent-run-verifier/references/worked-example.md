# Worked example

Synthetic calls from `fixtures/`, not real Exa traffic. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/verify_run.py fixtures/gaps.json --expect companies=5
```

Output:

```markdown
# Exa Agent run check

**Verdict:** partial: the run finished, but some of it needs work.
**Run:** status completed, stop reason schema_satisfied, effort low, cost $0.025 (cap none).
**Fields:** 6 (1 accept, 2 review, 3 reject).

A citation shows that the run named a source. It does not show that the source supports the claim.

| Field | State | Why |
| --- | --- | --- |
| companies.0.employees | review | the run reports low confidence |
| companies.1.name | review | cited only at a higher level |
| companies.1.employees | reject | no value returned |
| companies.2.name | reject | no usable citation |
| companies.2.employees | reject | does not fit the schema |

**companies:** 3 returned, 5 wanted.

**Schema problems:**

- companies.2.employees is not integer or null
```

## Reading it

- Exa marked this run completed with `schema_satisfied`. It is still partial.
- Only one of six fields is ready to use.
- `companies.1.name` is cited at company level, so check that the source covers the name.
- `companies.2.name` has a citation that is not a web address, which counts as none.
- The run returned 3 of the 5 companies wanted.
