# Worked example

Synthetic files from `fixtures/`, checked on 2026-12-25. The planted answers are in
[`ground-truth.json`](../fixtures/ground-truth.json).

```bash
python3 scripts/audit_contract.py fixtures/
```

Exit code 1. Output:

```markdown
# Exa contract audit

**Verdict:** findings. 12 findings in 9 Exa calls across 4 files.
**Rules:** 34, from Exa's spec retrieved 2026-12-25 (0 days ago).

| Status | Where | Uses | Do instead | Read by |
| --- | --- | --- | --- | --- |
| removed | fixtures/client.js:12 | /research | /agent/runs, or /search with type deep | pattern |
| removed | fixtures/search_service.py:23 | category = "tweet" | remove it; the request returns HTTP 400 | parsed |
| conflict | fixtures/client.js:8 | livecrawl with maxAgeHours | keep maxAgeHours only | pattern |
| ignored | fixtures/client.js:16 | contents.highlights.highlightsPerUrl | remove it | pattern |
| ignored | fixtures/search_service.py:14 | startCrawlDate | remove it | parsed |
| ignored | fixtures/search_service.py:23 | useAutoprompt | remove it | parsed |
| misplaced | fixtures/search_service.py:18 | contents.subpages | send it to /contents with the result URLs | parsed |
| deprecated | fixtures/client.js:8 | livecrawl | maxAgeHours | pattern |
| deprecated | fixtures/search_service.py:14 | includeText | remove it | parsed |
| deprecated | fixtures/search_service.py:18 | contents.highlights.numSentences | maxCharacters | parsed |
| deprecated | fixtures/search_service.py:19 | response.resolvedSearchType | do not branch on it | parsed |
| legacy | fixtures/search_service.py:14 | type = "instant" | lite (it accepts fewer parameters, so check the rest of the request) | parsed |

## Not checked

- fixtures/search_service.py:29: part of this request is built at run time
```

**How to read it.** Fix the two removed items first: those requests fail. The three ignored fields change
nothing when removed, because they already have no effect. Line 29 passes options as a variable, so check
that caller by hand. `x-api-key` on line 24 is current and is not listed.
