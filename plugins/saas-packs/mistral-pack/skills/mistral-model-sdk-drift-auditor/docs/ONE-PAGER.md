# Mistral Model and SDK Drift Auditor

**Lists every Mistral model ID, SDK pin and SDK call in an app that a retirement, SDK major or advisory affects, with dates computed by scripts.**

## Problem

Codestral 25.08 retires on 2026-12-31 with no listed replacement, three Python SDK majors shipped
in two years, the Agents API is on its way out, and ten SDK versions were compromised in May 2026.
Retirement emails do not tell a team which of its files are affected or how many days it has.

## Solution

A probe → capture → scan → classify → report pipeline. A GET-only capture reads the key's live
model list; a read-only scan finds model IDs, pins and drift-prone calls, including OpenAI clients
pointed at Mistral; a deterministic classifier joins them to the live list and a dated reference
table and computes status, retirement date, days left and certainty; the report separates
confirmed facts from table-only facts and at-risk aliases. Nothing is edited.

## W5

|           |                                                                                   |
| --------- | --------------------------------------------------------------------------------- |
| **Who**   | Engineers and platform owners of apps that call Mistral directly or via OpenAI clients |
| **What**  | A drift report: file and line, status, date, days left, replacement, source        |
| **When**  | A retirement notice, an SDK major, a supply-chain advisory, or before an upgrade   |
| **Where** | Claude Code, against any repository; live list from `api.mistral.ai` (or EU, US)  |
| **Why**   | Turns a vendor notice into a dated, per-file work list without touching the code   |

## Stack

| Layer    | Choice                                                                  |
| -------- | ----------------------------------------------------------------------- |
| Evidence | `GET /v1/models` (GET only), repository files, dated reference table    |
| Client   | Shared pack client `mistral_api.py`, Python standard library            |
| Analysis | `scan_repo.py`, `classify_drift.py` (deterministic, tested)             |
| Output   | `render_report.py` (Markdown, no computation)                           |

## Differentiators

1. **Works with no key:** the code scan and dated table still produce a report, labelled as such.
2. **Confirmed versus at risk:** live and lockfile facts never mix with alias guesses.
3. **Supply-chain aware:** every MAI-2026-002 version in any lock or manifest is flagged.
