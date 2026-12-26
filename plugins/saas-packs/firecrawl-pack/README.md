# Firecrawl pack

Four skills for the parts of Firecrawl that go wrong quietly: junk pages in a finished crawl, code that broke when API
v1 shut down, webhooks that miss failures, and jobs that cost more than expected. Each leaves a file you can use.

**Install:** `/plugin install firecrawl-pack@claude-code-plugins-plus`

**Status (2.0.0):** every skill is offline-tested. None is proven live: no call has been made with a real Firecrawl
account. No behavioural evaluation has been recorded.

| Skill | Question it answers | What you keep | Needs a key |
| --- | --- | --- | --- |
| [Crawl Auditor](skills/firecrawl-crawl-auditor/SKILL.md) | Which of these pages can I use? | `pages.csv`: keep, drop, retry or check for every URL | Only to fetch by job ID |
| [Migration Auditor](skills/firecrawl-migration-auditor/SKILL.md) | What broke when v1 and `/extract` shut down? | The approved fixes, and a before-and-after report | No |
| [Webhook Verifier](skills/firecrawl-webhook-verifier/SKILL.md) | Does our receiver notice failures and refuse forgeries? | A regression test in your project | No |
| [Cost Estimator](skills/firecrawl-cost-estimator/SKILL.md) | What can this job cost, and which limit fits? | `estimate.md`, with the limit for your budget | No |

Scripts produce every count and amount, with the time and the file they checked, so the result does not depend on
which model you use. Claude explains them. To learn how to call Firecrawl, use
[Firecrawl's own documentation](https://docs.firecrawl.dev) and skills. This pack does not repeat them.

## Getting started

The scripts need Python 3.10+ and nothing else. To fetch a crawl by job ID, set a key in your own shell:

```sh
export FIRECRAWL_API_KEY=...
```

Without a key, every skill works on saved files.

## What the pack never does

- Start, repeat or cancel a Firecrawl job, or spend credits.
- Save page text. Receipts hold sizes and hashes. `pages.csv` holds full URLs, so keep it out of Git.
- Send test webhooks to any other computer.
- Edit your code without approval.
- Say that a page is true. It says what came back and whether it looks usable.

## Self-hosted servers

The migration, webhook and saved-file parts work for self-hosted Firecrawl. Fetching by job ID is for Firecrawl Cloud
only. As of December 2026, some self-hosted versions answer 400 to fields that Firecrawl's own SDK, CLI and MCP server
send, such as `maxAge`. See [issue 6133](https://github.com/firecrawl/firecrawl/issues/6133).

## Migration from version 1

The 30 version 1 skills are retired. Each has a permanent redirect. 17 had no direct successor (setup, deployment,
architecture, limits, roles, security and data handling); they redirect to the closest skill, and Firecrawl's
documentation covers their topics.

| Retired skill | Successor |
| --- | --- |
| `firecrawl-advanced-troubleshooting` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-architecture-variants` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-ci-integration` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-common-errors` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-core-workflow-a` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-core-workflow-b` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-cost-tuning` | [`firecrawl-cost-estimator`](skills/firecrawl-cost-estimator/SKILL.md) |
| `firecrawl-data-handling` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-debug-bundle` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-deploy-integration` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-enterprise-rbac` | [`firecrawl-cost-estimator`](skills/firecrawl-cost-estimator/SKILL.md) |
| `firecrawl-hello-world` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-incident-runbook` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-install-auth` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-known-pitfalls` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-load-scale` | [`firecrawl-cost-estimator`](skills/firecrawl-cost-estimator/SKILL.md) |
| `firecrawl-local-dev-loop` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-migration-deep-dive` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-multi-env-setup` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-observability` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-performance-tuning` | [`firecrawl-cost-estimator`](skills/firecrawl-cost-estimator/SKILL.md) |
| `firecrawl-policy-guardrails` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-prod-checklist` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-rate-limits` | [`firecrawl-cost-estimator`](skills/firecrawl-cost-estimator/SKILL.md) |
| `firecrawl-reference-architecture` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-reliability-patterns` | [`firecrawl-crawl-auditor`](skills/firecrawl-crawl-auditor/SKILL.md) |
| `firecrawl-sdk-patterns` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-security-basics` | [`firecrawl-webhook-verifier`](skills/firecrawl-webhook-verifier/SKILL.md) |
| `firecrawl-upgrade-migration` | [`firecrawl-migration-auditor`](skills/firecrawl-migration-auditor/SKILL.md) |
| `firecrawl-webhooks-events` | [`firecrawl-webhook-verifier`](skills/firecrawl-webhook-verifier/SKILL.md) |

## Design records

Research, requirements and test-data sources are in
[`000-docs/`](https://github.com/jeremylongshore/tons-of-skills-marketplace/tree/main/plugins/saas-packs/firecrawl-pack/000-docs).
This pack is independent and is not endorsed by Firecrawl.
