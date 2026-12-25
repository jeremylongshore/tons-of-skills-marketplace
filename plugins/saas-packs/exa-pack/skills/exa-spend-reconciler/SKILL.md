---
name: exa-spend-reconciler
description: |
  Add up what Exa calls cost by endpoint and search type, and forecast a larger volume. Keeps three
  figures apart: published list price, the estimate in each response, and billed usage. Reads saved calls;
  billed usage needs a service key and is free to read. Use when an Exa bill is higher than expected,
  when setting a budget, or before scaling up. Trigger with "why is the Exa bill high", "what will this
  cost at 50,000 searches" or "break down our Exa spend".
allowed-tools: Read, Glob, Bash(python3:*)
version: 2.0.0
author: Jeremy Longshore <jeremy@intentsolutions.io>
license: MIT
compatibility: Designed for Claude Code
tags: [exa, cost, billing, usage, forecasting]
argument-hint: '[saved calls or folder ...]'
---


# Exa Spend Reconciler

Shows where Exa money goes. Every amount comes from a script; Claude explains the report and suggests
what to change.

## Overview

`reconcile_spend.py` reads saved calls and prints three figures that are never merged:

| Figure | Source | What it is |
| --- | --- | --- |
| List price | `references/prices.json`, dated | What the published price table says |
| Exa's estimate | `costDollars` in each response | Exa says this is not an invoice record |
| Billed usage | Exa's usage endpoint | What Exa recorded for one key over a period |

It covers `/search`, `/contents`, `/answer` and Agent runs. It sends nothing that costs money.

## Prerequisites

- Python 3.10+. Nothing to install.
- Saved calls: JSON files, a folder, or JSON Lines, each with `endpoint`, `http_status`, `request` and
  `response`. The response-auditor skill's receipts work as they are.
- Authentication: none for saved calls. Billed usage needs `EXA_SERVICE_KEY`, which works only for teams
  that Exa support has enabled. Never ask the user to paste a key into the chat.

## Instructions

### Step 1: Collect calls

Use Glob to find logged calls. Ask what period and share of traffic they cover: a total from a sample is
not the total spend.

### Step 2: Run the report

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/reconcile_spend.py" calls/ --forecast-calls 50000
```

| Exit | Meaning |
| --- | --- |
| 0 | Every call was priced and carried an estimate |
| 1 | The report is usable, and lists calls with no price, no estimate or an unreadable row |
| 2 | Nothing to add up, or a file could not be read |

### Step 3: Add billed usage, if the user has access

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/reconcile_spend.py" calls/ --fetch-usage key_abc123 --start 2026-12-01
```

`key_abc123` stands for the key's public ID. Never use the key itself. A saved response also works, with
`--usage`. A saved usage response contains the live key in `api_key_id`, so prefer `--fetch-usage`, which
keeps it in memory, and tell the user to delete any saved copy.

### Step 4: Explain

1. Name the largest line first. Use Read to open its calls and say why it is large: type, results above 10, page summaries, or Agent
   effort left on `auto`.
2. Compare figures only when they cover the same calls. Billed usage covers everything that key did.
3. State the forecast's assumption: the same mix of types, results and content as the sample.
4. If the report says prices are STALE (over 90 days old), say so before quoting list prices.

Without billed usage, say the spend is not reconciled to billing. Propose changes; do not make them.

## Output

A Markdown report: the three figures with their coverage, one row per endpoint and type, billed lines when
present, the forecast, then every call left out and why. See the
[worked example](references/worked-example.md).

## Examples

- **"Why is it high?"** One Agent run on `auto` cost $1.40 of a $1.50 estimate; eight other calls cost the rest.
- **"What will 50,000 searches cost?"** The forecast multiplies the sample's average. Run it on search
  calls only, or Agent runs will distort it.
- **Budget check.** With no service key, the report says it is not reconciled to billing.

## Error Handling

| Error | Cause | Solution |
| --- | --- | --- |
| `cannot run: EXA_SERVICE_KEY is not set` | Billed usage was requested without a service key | The user sets it, or the report runs without it |
| `use the key's publicId` | A key was given in place of its ID | Copy the ID that starts with `key_` from the API keys page |
| `Exa answered HTTP 401` or `403` | The key is not a service key, or the team is not enabled | Ask Exa support to enable team management |
| No list price | Metered Agent run, contact lookups, or an unknown type | Use the estimate; do not guess a price |
| No estimate | The response had no `costDollars` | Log the whole response from now on |

## Tests and evidence

- **Offline tests:** [`test_exa_spend_reconciler.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_exa_spend_reconciler.py) (9 tests) and [`test_exa_shared_client.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_exa_shared_client.py) (17 tests) cover exact totals, missing costs, stale prices, the forecast and the key secret. Expected answers: [`ground-truth.json`](fixtures/ground-truth.json).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), 8 cases (6 should trigger, 2 should not). No recorded run.
- **Live proof:** not proven live. No real cost or usage response has been read. On 2026-12-25 a made-up key confirmed the usage address answers `401`.
- **Behavioural evals:** none recorded.

## Resources

- [`${CLAUDE_SKILL_DIR}/references/prices.json`](references/prices.json): list prices, with source and date.
- [`${CLAUDE_SKILL_DIR}/references/output-contract.md`](references/output-contract.md): input and report fields.
- [`${CLAUDE_SKILL_DIR}/references/worked-example.md`](references/worked-example.md): a run on the synthetic fixtures.
- [Exa pricing](https://exa.ai/docs/admin/pricing.md) and [OpenAPI spec](https://exa.ai/docs/exa-spec.yaml).
