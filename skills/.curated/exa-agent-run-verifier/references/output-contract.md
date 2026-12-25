# Output contract

Labels: **spec** is documented by Exa; **doc-only** has not been seen in a live response; **ours** is defined
by this skill.

## Input: one Agent run

The response of `GET /agent/runs/{id}`, with `object` equal to `agent_run` (spec). The values of
`stopReason` and the format of `grounding[].field` are doc-only.

## Report (`--json`)

| Field | Meaning |
| --- | --- |
| `verdict`, `reason` | `accept`, `partial` or `reject`, and why |
| `status`, `stop_reason`, `effort` | from the run |
| `cost`, `cap` | the run's cost, and its cap or Exa's default for that effort |
| `fields[]` | `field`, `state` (`accept`, `review`, `reject`), `reason`, `citations` |
| `states` | count of fields in each state |
| `counts[]` | records `wanted` and `returned`, for each `--expect` |
| `schema_given`, `schema_problems[]` | whether a schema was sent, and where the output breaks it |
| `schema_not_checked` | schema rules this script does not test |

Field values never appear in the report.
