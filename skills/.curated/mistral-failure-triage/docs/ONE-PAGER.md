# Mistral Failure Triage

**Says whether a burst of Mistral errors is your limit, your budget, your key or Mistral's
capacity, with counts computed from your own logs and the public status page.**

## Problem

During an incident, 429s, 402s and 503s arrive together and a status incident is posted. Teams
blame Mistral when their own Organization limit is the cause, ask to raise a limit that is 0
because the key is in Free mode, or miss that a spending limit has been reached.

## Solution

A probe → capture → analyse → report pipeline. A read-only capture checks the key, reads
status.mistral.ai's JSON and reduces the application's response log to safe fields in a private
receipt. Offline scripts classify every response against Mistral's documented status and code
table, count each class over the window, test it against the incident, and render a triage
packet plus a redacted support bundle.

## W5

|           |                                                                                  |
| --------- | -------------------------------------------------------------------------------- |
| **Who**   | On-call engineers and platform owners running applications on the Mistral API    |
| **What**  | Classifies a window of Mistral responses and ties them to status incidents       |
| **When**  | Errors or 429s spike, latency jumps, or an incident page fires                   |
| **Where** | Claude Code, against `api.mistral.ai`, `api.eu.mistral.ai` or `api.us.mistral.ai` |
| **Why**   | Separates our causes from Mistral's, confirmed from inferred, with no changes made |

## Stack

| Layer     | Choice                                                                      |
| --------- | --------------------------------------------------------------------------- |
| Capture   | `scripts/capture_triage.py` with the pack's shared read-only client          |
| Analysis  | `classify_errors.py`, `window_stats.py`, offline                             |
| Output    | `render_packet.py` (packet), `redact_bundle.py` (support bundle)             |
| Runtime   | Python 3.10+ standard library                                               |

## Differentiators

1. **Ours versus Mistral's by documented code**, not by guess: 429/1300 is never confused with
   3505/3801 capacity.
2. **The Free-mode trap is caught**: a limit of 0 means no API budget.
3. **Nothing leaks**: allowlisted fields only; keys, prompts and log messages never reach an output.
4. **Status:** offline-tested on synthetic fixtures; not yet proven against a live account.
