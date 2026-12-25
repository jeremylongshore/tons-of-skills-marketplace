# Worked example

Synthetic calls from `fixtures/`, not real Exa traffic. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/reconcile_spend.py fixtures/calls --usage fixtures/usage.json --forecast-calls 50000
```

Output:

```markdown
# Exa spend report

**Successful calls:** 9.
**List price:** $0.1080 for the 7 calls the price table covers (prices read 2026-12-25, 0 days ago).
**Exa's estimate:** $1.5040 from the 8 calls that carried a cost. Exa says this is not an invoice record.
**Billed usage:** $1.6200 for one key, 2026-12-01T00:00:00Z to 2026-12-24T23:59:59Z. It covers every call that key made in the period, not only the calls above.

| Endpoint and type | Calls | List price | Exa's estimate | No list price | No estimate |
| --- | --- | --- | --- | --- | --- |
| /agent/runs auto (default) | 1 | - | $1.4000 | 1 | 0 |
| /search auto (default) | 1 | $0.0470 | $0.0450 | 0 | 0 |
| /agent/runs low | 1 | $0.0250 | $0.0250 | 0 | 0 |
| /search synthetic-new | 1 | - | $0.0100 | 1 | 0 |
| /contents | 1 | $0.0080 | $0.0080 | 0 | 0 |
| /search auto | 1 | $0.0070 | $0.0070 | 0 | 0 |
| /answer | 1 | $0.0050 | $0.0050 | 0 | 0 |
| /search lite | 1 | $0.0040 | $0.0040 | 0 | 0 |
| /search deep | 1 | $0.0120 | - | 0 | 1 |

| Billed line | Amount |
| --- | --- |
| Search | $0.1200 |
| Agent | $1.5000 |

**Forecast:** 50000 calls would cost about $9400.0000, at the sample's average estimate of $0.1880 a call. This assumes the same mix of types, results and content.

**Failed calls, not priced (whether Exa bills them is not confirmed):** search-503.json

**No list price:** agent-auto.json, search-new-type.json

**No estimate in the response:** search-deep.json
```

## Reading it

- One Agent run on the default `auto` effort is $1.40 of the $1.50 estimate. It has no list price because
  it is metered.
- List price and estimate cover different calls (7 and 8 of 9), so their totals are not comparable. Compare
  the rows instead.
- Billed usage is higher than the estimate. That is expected: it covers everything the key did.
- The forecast is dominated by the Agent run. For a search forecast, pass only search calls.
- `usage.json` holds a planted key secret. It does not appear in the report.
