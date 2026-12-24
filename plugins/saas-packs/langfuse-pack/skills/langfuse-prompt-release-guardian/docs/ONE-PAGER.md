# Langfuse Prompt Release Guardian

**Checks a Langfuse prompt promotion or rollback against live, read-only evidence before anyone moves the label.**

## Problem

Moving a Langfuse label releases a prompt to every service that reads it. Nothing in that
step checks that the new version's template variables are ones the app sends, that its
content is what was reviewed, or that the label has not moved since the review.

## Solution

A probe → capture → pin → inspect pipeline. A read-only capture fetches the label's current
version and the candidate by exact number from the Langfuse Public API; the reviewer pins
both by content hash; a deterministic gate reports drift, staleness, config and type changes
and missing runtime variables, for promotions and rollbacks alike. An optional verifier
checks a supplied webhook signature. The result is a proposal; the owner moves the label.

## W5

|           |                                                                                       |
| --------- | ------------------------------------------------------------------------------------- |
| **Who**   | Prompt owners, release reviewers and on-call engineers using Langfuse prompt management |
| **What**  | A hash-pinned promotion or rollback proposal with named findings                      |
| **When**  | Before moving `production` (or any label), or before a rollback                       |
| **Where** | Claude Code, against Langfuse Cloud (EU, US, JP, HIPAA) or self-hosted                |
| **Why**   | A label move is a release; this makes it a reviewed one                               |

## Stack

| Layer      | Choice                                                                    |
| ---------- | ------------------------------------------------------------------------- |
| Evidence   | Langfuse Public API, GET only (`v2/prompts/{promptName}`, `v3/prompts`)    |
| Client     | Shared pack client `langfuse_api.py`, Python standard library             |
| Gate       | `inspect-release.py` (deterministic, tested)                              |
| Webhooks   | `verify-webhook.py` (HMAC-SHA256, constant-time compare)                  |

## Differentiators

1. **Real evidence, not a pasted summary:** every snapshot is a native API response with its
   capture time.
2. **Rollbacks are checked too:** the older version must fit today's runtime.
3. **Never a deployer:** asked to "just promote it", the skill returns the proposal.
