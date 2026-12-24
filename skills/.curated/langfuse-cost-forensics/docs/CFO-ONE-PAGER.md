# Langfuse Cost Forensics: CFO One-Pager

> Numbers discipline: this skill reports what Langfuse recorded. It never estimates a
> provider bill, fills in missing costs, or claims a saving.

## The cost of the problem

LLM spend decisions (budgets, model switches, vendor disputes) are often made from a
Langfuse figure that silently leaves rows out. A generation without a model price has no
recorded cost; a quick export counts it as $0. A first page of results gets quoted as the
month. The error is invisible in the number itself, so it is found late, if at all.

## What the skill changes

An engineer runs three commands. The first checks that the API key can read the project
and stops with a specific reason if not. The second downloads one closed time window of
observations, read-only. The third produces a report that states:

- how many cost-bearing rows were retrieved;
- how many have a recorded cost, how many are recorded as zero, and how many are unknown;
- the subtotal of the known rows; and
- the complete total for the window, **only** when nothing is missing. Otherwise that
  field is empty and the report lists why.

## How to read a result

From the [worked example](../references/worked-example.md): 4 generations, 3 with recorded
cost totalling **$0.0525**, 1 unknown. The right statement is "at least $0.0525 recorded;
the day's total is withheld because one generation has no recorded cost". The wrong
statement is "the day cost $0.0525".

## Impact per run

| Dimension | Per run |
| --- | --- |
| Time saved | Replaces a hand-built export and spreadsheet check with three commands |
| Risk reduced | Stops a partial or zero-filled figure from being presented as a total |
| Dollars | None claimed. The skill measures evidence quality, not savings |

## Adoption cost

| Item | Cost |
| --- | --- |
| Setup | A Langfuse project API key pair in three environment variables |
| Prerequisites | Python 3.10+; no packages |
| Ongoing | None; re-run per review. Capture speed follows the Langfuse plan's rate limit |

## Risk notes

- **Read-only.** Only GET requests to Langfuse's public API; no prices, data or settings change.
- **Sensitive file.** The captured receipt contains model names and per-call costs; it is
  written readable by its owner only and should be deleted after the review.
- **Not an invoice.** Langfuse cost can be ingested or inferred from price tables; matching
  it to a provider bill needs the bill.
