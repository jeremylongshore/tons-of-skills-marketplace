# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/verify_webhook.py scan fixtures/unsafe_receiver.py
```

Output:

```markdown
# Firecrawl webhook scan

**Result:** 4 findings. Receiver files read: 1.

| Where | Finding | Detail |
| --- | --- | --- |
| fixtures/unsafe_receiver.py:7 | never-sent | crawl.failed does not exist: a failed job sends the completed event |
| fixtures/unsafe_receiver.py:9 | retired | extract.completed: /extract was shut down on 2026-12-17 |
| fixtures/unsafe_receiver.py:5 | no-signature | this file handles events and never reads X-Firecrawl-Signature |
| fixtures/unsafe_receiver.py:5 | trusts-completed | completed always says success: read the job status and its errors |
```

## Reading it

- `crawl.failed` is never sent, so `mark_failed` never runs.
- Every crawl that ends is marked done, including failed and cancelled ones.
- No signature is read, so anyone who finds the address can post events.

## A probe

This is the probe's report for a test receiver that parses the JSON and writes it out again before checking the
signature. It refuses real deliveries whose spacing differs.

```text
# Firecrawl webhook probe

**Result:** 8 of 9 deliveries handled correctly.

| Delivery | Should | HTTP | Result | Meaning |
| --- | --- | --- | --- | --- |
| signed event | accept | 200 | pass | - |
| same delivery again | accept | 200 | pass | - |
| unusual spacing and accents | accept | 401 | FAIL | the signature is checked on re-written JSON, not on the raw body |
| failed page event | accept | 200 | pass | - |
| event type not seen before | accept | 200 | pass | - |
| no signature | refuse | 401 | pass | - |
| wrong secret | refuse | 401 | pass | - |
| body changed after signing | refuse | 401 | pass | - |
| malformed signature | refuse | 401 | pass | - |

Accepting the same delivery twice is correct. Whether the work ran twice cannot be seen from outside: check the receiver's records.
```
