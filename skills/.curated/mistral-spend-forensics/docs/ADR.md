# ADR: mistral-spend-forensics: log-priced estimates, labelled provider figures, no confirmed total

**Author:** Jeremy Longshore (Intent Solutions)
**Date:** 2026-12-16
**Status:** Accepted

## Context

Mistral's only usage API is the Enterprise Admin API (`GET /v1/admin/usage`), in Preview, with a
response shape documented only in prose: cost by category (`chat`, `completion`, `ocr`, `audio`,
`audio_characters`, `audio_agents`, `connectors`, `libraries_api`, `vibe_code`), period and
currency, not by model. Below Enterprise, spend is visible in the Admin Panel UI; the export format
is Unknown (research question 11) and the beta billing reads are unconfirmed (question 2). The docs
pricing page and the marketing page disagree on Mistral Large (question 9). No live key existed
during the build. The owner chose option b2 (PRD 003 § 11): ship spend forensics as log-priced
estimates plus the gap to a supplied invoice total, never claiming a confirmed total, with the
Enterprise path fixture-tested and labelled "not proven live".

## Decision

1. **Probe, capture, analyse, report as separate scripts.** `capture_spend.py` probes through the
   pack's shared GET-only client and writes a 0600 receipt; the analysis runs offline.
2. **Every figure carries its source label.** Estimate, user-supplied invoice total, export with
   unverified format, Admin API not proven live. `confirmed_total` is hard-wired to `null`.
3. **Dated price table in the skill.** `references/price-table.json` cites the docs pricing page
   and its retrieval date; the report flags it stale after 30 days, and flags it again
   (`price_table_after_period`) when it was retrieved more than 30 days after the month under review
   ended, because list prices then may not be the prices billed for that month.
4. **Large is priced twice.** Docs and marketing prices both run; the range is reported rather than
   picking one.
5. **Unknown stays unknown.** Unpriced models and retired IDs are counted and excluded; cached
   tokens without a listed rate are priced at the full input rate and flagged.
6. **Export shape is strict.** Only `month,category,amount,currency` is accepted; anything else is
   refused by name, because guessing a column's meaning would invent a figure.
7. **Logs are untrusted.** Labels and model IDs must match a narrow pattern and must not look like a
   key; free text is never copied into output. A label that fits the pattern (a hyphenated phrase,
   say) is printed as written and treated as data; no word list tries to detect instructions.
8. **Three savings hypotheses, as PRD section 5.3 lists them.** Batch eligibility (deferrable-labelled
   chat), cache (a ceiling over uncached input on models with a listed cached rate) and smaller model
   (spend only, no saving computed). None is a forecast.

## Alternatives considered

| Alternative | Why rejected |
| --- | --- |
| Use the beta billing reads as the non-Enterprise total | Unconfirmed on non-Enterprise keys (question 2); cost and role requirements Unknown |
| Parse whatever Admin Panel export the user has | Format Unknown (question 11); a mis-read column becomes an invented number |
| Pick one Large price | The two pages disagree; either choice could be wrong by about 29% |
| Fill unpriced models with a nearby model's price | Invents spend; unknown is not zero |
| Wrap the `mistralai` SDK | Adds a dependency with a supply-chain history (MAI-2026-002) and hides the exact request |
| Drop the skill until Enterprise access exists (option b1) | The non-Enterprise question "how much of the bill do our logs explain" is answerable today |

## Consequences

**Positive:** every number traces to a script and a hashed input; a partial or guessed figure cannot
pass as confirmed; no Mistral state can change.

**Accepted trade-offs:** the non-Enterprise answer is an estimate plus a gap, not an attribution;
the Enterprise path rests on a doc-only response shape until a live capture confirms it; the price
table needs a monthly refresh; the batch hypothesis depends on the application's own `deferrable` labels.

## Tool-permission scope

| Tool | Why |
| --- | --- |
| `Read` | Load the references, the price table and the Markdown report. |
| `Bash(python3:*)` | Run `capture_spend.py` (GET-only reads) and `render_report.py` (offline). |

No `Write` or `Edit`: the scripts write their own 0600 files and refuse to overwrite them.
