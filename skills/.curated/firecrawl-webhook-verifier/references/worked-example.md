# Worked example

Synthetic files from `fixtures/`, not real Firecrawl data. The expected answers are in
`fixtures/ground-truth.json`.

```bash
python3 scripts/verify_webhook.py scan fixtures/unsafe_receiver.py
```

Output:

```markdown
# Firecrawl webhook scan

**Result:** 4 findings. Files read: 1.
**Checked:** 2026-12-26T12:00:00Z.

| Where | Finding | Sure? | Detail |
| --- | --- | --- | --- |
| fixtures/unsafe_receiver.py:7 | never-sent | yes | crawl.failed: the webhook events page says it is never sent: a failed job sends completed, so read the job's status and /errors |
| fixtures/unsafe_receiver.py:9 | retired | yes | extract.completed: /extract was shut down on 2026-12-17 |
| fixtures/unsafe_receiver.py:5 | no-signature | read the code | this file handles events and never checks X-Firecrawl-Signature |
| fixtures/unsafe_receiver.py:5 | trusts-completed | read the code | no job lookup in this file: completed always says success, so check that status and errors are read |
```

## Reading it

- `crawl.failed` is never sent, so `mark_failed` never runs.
- Every crawl that ends is marked done, including failed and cancelled ones.
- No signature is read in this file. Before calling that a fault, check that no other file does it.

## A probe

This is the probe's report for a test receiver that parses the JSON and writes it out again before checking the
signature. It refuses real deliveries whose spacing differs.

```text
# Firecrawl webhook probe

**Result:** 8 of 9 deliveries handled correctly.
**Checked:** 2026-12-26T12:00:00Z.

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

## The test that stays

`assets/firecrawl_webhook_template.py`, connected to the same receiver before the fix:

```text
test_the_raw_body_is_checked_not_rewritten_json ... FAIL
test_a_repeated_delivery_does_the_work_once ... skipped 'fill in work_done() ...'
```

After the receiver checks the raw body, the first passes. The second stays skipped until `work_done()` is filled in.
