# Output contract

Labels: **spec** is documented by Exa; **doc-only** has not been seen in a live response; **ours** is defined
by this skill.

## Input: saved calls

JSON files or JSON Lines with `endpoint`, `http_status`, `request` and `response`. Cost is read from
`response.costDollars.total` (spec, described there as an estimate). Its breakdown by type is doc-only and
not used. A `capture.json` file is skipped.

## Input: billed usage

Only `total_cost_usd`, `period` and `cost_breakdown` are used (spec, doc-only). `api_key_id` holds the live
key and is never read.

## Report

| Field | Meaning |
| --- | --- |
| `calls`, `groups` | call count, and totals per endpoint and type or effort |
| `list` | total at list price, for calls the table covers |
| `estimate` | total of Exa's estimates, for calls that carry one |
| `usage` | billed total, period and lines, or null |
| `forecast` | volume, average estimate and total, or null |
| `failed`, `invalid`, `unpriced`, `unestimated` | the calls behind every gap |
| `prices` | date read, age in days, and `stale` |

Amounts use exact decimal arithmetic. In the Markdown report a dash means not known, never zero.
