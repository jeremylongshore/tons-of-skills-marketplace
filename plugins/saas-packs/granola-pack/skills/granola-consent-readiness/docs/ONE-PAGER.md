# Granola Consent Readiness

**Lists the recording-consent facts about your Granola use, with sources and gaps, as evidence for
your counsel. It gives no verdict.**

## Problem

Granola records without a bot and puts consent on the user. Notice pages are Enterprise-only, training
use depends on each user's opt-out on Basic and Business, and recording consent is being litigated.
Teams cannot see which external meetings had no notice step on record.

## Solution

A probe → capture → analyse → report pipeline. A read-only capture lists captured meetings for a
closed window (notes list on Business, audit events on Enterprise) and joins the user's profile,
attendee data, notice log and settings. Offline scripts count external meetings, those with no
recorded notice step, phone calls and missing opt-outs, and render a report for counsel.

## W5

| | |
| --- | --- |
| **Who** | Team leads, RevOps, compliance and workspace admins using Granola |
| **What** | A sourced fact sheet on notice tools, external meetings and training opt-outs |
| **When** | Before a rollout, or when a consent question reaches counsel |
| **Where** | Claude Code, against `public-api.granola.ai`, the hosted MCP, or a user export |
| **Why** | Counsel gets facts and gaps; no one gets a verdict from a script |

## Stack

| Layer | Choice |
| --- | --- |
| Capture | `scripts/capture_consent.py` with the pack's shared read-only client |
| Analysis | `scripts/analyse_consent.py`, offline |
| Output | `scripts/render_report.py` |
| Runtime | Python 3.10+ standard library |

## Differentiators

1. **No verdict, no ranking**: fixed wording, enforced by a test.
2. **Plan-honest**: audit events and Heads Up are reported as unavailable below Enterprise.
3. **Phone calls counted** as external captures when listed; otherwise reported as not identifiable.
4. **Status:** offline-tested on synthetic fixtures; not yet proven against a live account.
