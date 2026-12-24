# Granola Commitment Ledger

**Lists what your meetings decided and who owes what, with the note and transcript span behind each row,
and says which follow-ups are overdue.**

## Problem

Commitments made in meetings scatter across dozens of Granola summaries. Some are said aloud and never
summarised, some are done in a later call but still look open, and a note without a summary is invisible
to the API list. Follow-ups get dropped without anyone noticing.

## Solution

A probe → capture → analyse → report pipeline. A read-only capture pulls a closed window of notes and
transcripts into a private receipt. Fixed, tested rules extract decisions and commitments, tie each to its
evidence, mark owners stated or inferred, and decide which items a later meeting closed. The ledger comes
out as Markdown, CSV and JSON; the next run reports what changed.

## W5

|           |                                                                                |
| --------- | ------------------------------------------------------------------------------ |
| **Who**   | Founders, sellers, PMs and team leads who run their meetings through Granola   |
| **What**  | A cited ledger of decisions and commitments with open, closed and overdue status |
| **When**  | Weekly reviews, before a customer call, or when asking "what did I drop?"      |
| **Where** | Claude Code, against `public-api.granola.ai` (Business, Enterprise) or the MCP (Basic) |
| **Why**   | Every row is checkable; nothing is closed or assigned on a guess              |

## Stack

| Layer    | Choice                                                         |
| -------- | -------------------------------------------------------------- |
| Capture  | `scripts/capture_ledger.py` with the pack's shared read-only client |
| Analysis | `ledger_rules.py`, `build_ledger.py`, offline                   |
| Output   | Markdown, CSV and JSON ledgers; a diff against the last run      |
| Runtime  | Python 3.10+ standard library                                  |

## Differentiators

1. **Evidence on every row:** note, date and the summary passage or transcript span with speaker labels.
2. **Honest owners:** a named person is `stated`; everything else is `inferred`, never a guessed name.
3. **Gaps stated:** unsummarised and private notes, the Basic 30-day cap and missing transcripts are listed.
4. **Status:** offline-tested on synthetic fixtures; not yet proven against a live account.
