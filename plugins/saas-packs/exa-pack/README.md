# Exa pack

Four skills that check Exa work after the call is made: whether the pages came back, whether the code
still matches the API, what it cost, and whether an Agent run is ready to use.

**Install:** `/plugin install exa-pack@claude-code-plugins-plus`

**Status (2.0.0):** every skill is offline-tested on synthetic fixtures. None is proven live: no successful
call has been made with a real Exa account. No behavioural evaluation has been recorded.

| Skill | Question it answers | What you get | Needs a key |
| --- | --- | --- | --- |
| [Response Auditor](skills/exa-response-auditor/SKILL.md) | Which of these pages really came back, and are they current? | A state and freshness for every URL, and which failures to retry | Only to capture new calls |
| [Contract Auditor](skills/exa-contract-auditor/SKILL.md) | Which fields in our code are removed, ignored or outdated? | Findings by file and line, each with its replacement | No |
| [Spend Reconciler](skills/exa-spend-reconciler/SKILL.md) | Where does the money go, and what would more volume cost? | Cost by endpoint and type, in three separate figures, and a forecast | Only for billed usage |
| [Agent Run Verifier](skills/exa-agent-run-verifier/SKILL.md) | Which fields of this Agent run can I use? | Accept, review or reject for every field | Only to fetch by ID |

Scripts produce every count and amount; Claude explains them. To learn how to call Exa, use
[Exa's own documentation](https://exa.ai/docs) and skills. This pack does not repeat them.

## Getting started

The scripts need Python 3.10+ and nothing else. Every skill works on saved files without a key. For the
parts that call Exa, set keys in your own shell:

```sh
export EXA_API_KEY=...      # paid capture, and reading an Agent run
export EXA_SERVICE_KEY=...  # billed usage; Exa support must enable it for your team
```

## What it costs

Only one script spends money: `capture_calls.py` in the Response Auditor. It prints the highest possible
price first, and sends nothing until you add `--max-usd`. It never retries, and refuses a request whose
price it cannot work out.

## What the pack never does

- Start, stop or cancel an Agent run, or change keys, budgets or monitors.
- Save page text or search terms. Receipts hold lengths and hashes, in files only you can read.
- Follow a redirect, so a key is not sent to another address.
- Say that a page or a cited claim is true. It says what came back and what is cited.

A saved response from Exa's usage endpoint contains your live key in the field `api_key_id`. The Spend
Reconciler can read usage without saving it. Delete any copies you have.

## Migration from version 1

The 30 version 1 skills are retired. Each has a permanent redirect. Eleven had no direct successor (setup,
local development, deployment, architecture, security, data handling, roles and webhooks); they redirect to
the closest skill, and Exa's documentation covers their topics.

| Retired skill | Successor |
| --- | --- |
| `exa-advanced-troubleshooting` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-architecture-variants` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-ci-integration` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-common-errors` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-core-workflow-a` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-core-workflow-b` | [`exa-agent-run-verifier`](skills/exa-agent-run-verifier/SKILL.md) |
| `exa-cost-tuning` | [`exa-spend-reconciler`](skills/exa-spend-reconciler/SKILL.md) |
| `exa-data-handling` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-debug-bundle` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-deploy-integration` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-enterprise-rbac` | [`exa-spend-reconciler`](skills/exa-spend-reconciler/SKILL.md) |
| `exa-hello-world` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-incident-runbook` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-install-auth` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-known-pitfalls` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-load-scale` | [`exa-spend-reconciler`](skills/exa-spend-reconciler/SKILL.md) |
| `exa-local-dev-loop` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-migration-deep-dive` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-multi-env-setup` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-observability` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-performance-tuning` | [`exa-spend-reconciler`](skills/exa-spend-reconciler/SKILL.md) |
| `exa-policy-guardrails` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-prod-checklist` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-rate-limits` | [`exa-spend-reconciler`](skills/exa-spend-reconciler/SKILL.md) |
| `exa-reference-architecture` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-reliability-patterns` | [`exa-response-auditor`](skills/exa-response-auditor/SKILL.md) |
| `exa-sdk-patterns` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-security-basics` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-upgrade-migration` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |
| `exa-webhooks-events` | [`exa-contract-auditor`](skills/exa-contract-auditor/SKILL.md) |

## Design records

Research, requirements and test-data sources are in
[`000-docs/`](https://github.com/jeremylongshore/tons-of-skills-marketplace/tree/main/plugins/saas-packs/exa-pack/000-docs).
This pack is independent and is not endorsed by Exa.
