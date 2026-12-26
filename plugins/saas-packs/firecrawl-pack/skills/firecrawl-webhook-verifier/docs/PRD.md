# PRD: firecrawl-webhook-verifier

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-26
**Status:** Active
**Pack PRD:** `000-docs/003-PR-PRDC-firecrawl-v2-operator-prd.md` § 5.3

## Problem

Firecrawl's documentation says there is no `crawl.failed` event: a failed crawl still sends `completed` with `success: true`. Its old v1 docs taught people to handle `crawl.failed`, so receivers wait for something that never comes. A signature check over rewritten JSON, or one that runs only when a secret is set, looks right in review and fails in use.

## Pain evidence

Few people complain, because the fault is silent. It shows in code instead.

| Source | What it shows |
| --- | --- |
| 18 public repositories, read by this script | At least 10 of 15 receivers wait for `crawl.failed`. The sample is biased: one search used that phrase |
| [n8n community](https://community.n8n.io/t/webhook-not-triggered-from-firecrawl-n8n-self-hosted-pm2-reverse-proxy/195931) | A crawl started with `events: ["completed", "failed"]`, and a webhook that never arrived |
| [evidara #558](https://github.com/philipplukas/evidara/issues/558) | The duplicate-check key was saved before the work succeeded, so retries were dropped |
| [releases #1287](https://github.com/buildinternet/releases/issues/1287) | The same fault in another project |
| [lumina-studio #477](https://github.com/amo-tech-ai/lumina-studio/pull/477) | A fix for the same class of fault |
| [firecrawl #3614](https://github.com/firecrawl/firecrawl/issues/3614) | Against us: one report that v1 sent `crawl.failed` after a cancel |

**What this evidence does not show:** wide demand. 15 of 1,144 Firecrawl issue titles mention webhooks.

## Target users

| User | Context | Primary need |
| --- | --- | --- |
| Engineer with a receiver | Failed jobs go unnoticed | The line that waits for an event that is never sent |
| Reviewer | A handler is about to ship | Proof that forgeries are refused |

## What the user keeps

`test_firecrawl_webhook.py`, adapted to the project and kept in its test suite: a signed event, a raw-body case, four forgeries and a repeated delivery. The probe report records what was checked and when.

## Success criteria

1. The planted faults are found, and the correct receiver has none.
2. The probe and the bundled test both pass a correct receiver and fail each faulty one.
3. No delivery ever leaves this computer.

## Functional requirements

- **FR-1:** Find events that are never sent, in receivers, in event filters and in workflow exports.
- **FR-2:** Separate what is certain from what needs the code to be read.
- **FR-3:** Send five valid and four forged deliveries and compare the answers.
- **FR-4:** Name the likely cause when all valid deliveries fail the same way.
- **FR-5:** Leave a regression test in the project.

## Out of scope

- Probing any other computer, or opening a tunnel.
- Building a receiver from nothing.
- Seeing whether work ran twice: only the project's own records show that.
