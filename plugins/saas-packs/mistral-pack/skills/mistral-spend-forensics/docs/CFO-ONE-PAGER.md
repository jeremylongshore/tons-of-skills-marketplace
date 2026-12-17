# Mistral Spend Forensics: CFO One-Pager

> Numbers discipline: this skill prices your own usage logs and measures the gap to the bill. It
> never states a confirmed total, never fills in a missing price, and labels every saving as a
> hypothesis.

## The cost of the problem

Below Enterprise, Mistral shows spend only in its Admin Panel. Teams answer "why is the bill
higher?" by adding up their own logs at a price someone remembers. That figure leaves out whatever
the logs never recorded (a Workspace without logging, audio, Vibe Code) and can be off by about 29% on Mistral Large
alone, because Mistral's docs and marketing pages list different Large
prices. The shortfall is invisible in the number itself.

## What the skill changes

An engineer runs two or three commands. The first checks which evidence the account can provide and
stops with a specific reason if it cannot. The last produces a report that states:

- the **estimate**: the month's logs priced at Mistral's published price table, with its date, and
  the range Large's two prices produce;
- each **provider-side figure** by its source: the invoice total you supplied or, on Enterprise, the
  Admin API usage (tested on synthetic data, not proven live);
- the **gap** between them, and on Enterprise the Workspace and category it sits in;
- the **drivers** (which models and Workspaces account for the estimate) and **hypotheses**
  (batch pricing, prompt caching, a smaller model), each marked as a hypothesis.

## How to read a result

From the [worked example](../references/worked-example.md), synthetic data: invoice $512.65; logs
priced at docs prices explain **$467.90**; **$44.75 is unexplained** ($90.15 if Large is billed at the
marketing price). On the Enterprise path the chat part of that gap, $40.40, sits entirely in one
Workspace that has no application logs; the rest is audio ($3.15) and Vibe Code ($1.20), which the
application never sees.

The right statement is "our logs explain $467.90 of the $512.65 invoice; $44.75 is unexplained". The
wrong statement is "November confirmed at $467.90".

## Impact per run

| Dimension | Per run |
| --- | --- |
| Time saved | Replaces a hand-built spreadsheet reconciliation with two or three commands |
| Risk reduced | Stops a log total from being presented as the bill; finds spend the logs do not record |
| Dollars | None claimed. Savings figures are hypotheses (the example's batch hypothesis is $37.76, valid only if the application's "deferrable" labels are right) |

## Adoption cost

| Item | Cost |
| --- | --- |
| Setup | An application usage log in the documented JSON Lines shape; the invoice total. Enterprise: an admin key in one environment variable |
| Prerequisites | Python 3.10+; no packages |
| Ongoing | Refresh the dated price table when it is more than 30 days old (the report says so) |
| API cost | None for the analysis; the Enterprise capture makes a handful of read-only GET requests |

## Risk notes

- **Read-only.** No spending limit, overage cap, plan, credit or key is changed.
- **Not an invoice.** The estimate uses list prices; discounts, taxes and committed-use terms are not modelled.
- **Unproven paths are labelled.** The Admin API response shape and the Admin Panel export format
  are not yet confirmed against a live account; the report says so wherever they are used.
- **Sensitive files.** Receipts and reports hold Workspace names and amounts; they are written
  readable by their owner only and should be deleted after the review.
