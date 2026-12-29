# TwinMind pack

Two skills for people who use TwinMind's meeting notes with Claude: one checks its task list against what was said, and
one helps you build on the notes safely.

**Install:** `/plugin install twinmind-pack@claude-code-plugins-plus`

**Status (2.0.0):** both skills are offline-tested. Neither is proven live: no real TwinMind account has been read. No
behavioural evaluation has been recorded.

| Skill | Question it answers | What you keep |
| --- | --- | --- |
| [Task Checker](skills/twinmind-task-checker/SKILL.md) | Did we really agree to this, and who said they would do it? | `tasks.csv`: keep, confirm, check or add for every task, with the words |
| [Local Dev Loop](skills/twinmind-local-dev-loop/SKILL.md) | How do I build on TwinMind notes without live calls? | An invented fixture, one adapter and its tests |

## Getting started

Connect TwinMind, then sign in with `/mcp`:

```bash
claude mcp add --transport http twinmind https://api.twinmind.com/mcp
```

TwinMind allows 5 tool calls a day on Free, 10 on Pro and any number on Max (read on 2026-12-29). The task checker needs
Python 3.10+. The local development example needs Node.js 22.

## If you used version 1

**Version 1 was wrong.** 23 of its 24 skills described a REST API, API keys, webhooks and hosting options that TwinMind
does not document. If you have code that calls `api.twinmind.com/v1`, it cannot work. Use the MCP server instead;
[Local Dev Loop](skills/twinmind-local-dev-loop/SKILL.md) shows how. TwinMind's
[speech API](https://twinmind.com/transcribe) has a waitlist.

## What the pack never does

- Change anything in TwinMind. The connection is read-only.
- Send messages, or create tasks in other tools.
- Accept a quote that is not in the transcript.
- Say that something was not agreed. It says when it found no supporting words.

The task checker saves TwinMind's answers in `~/.local/state/twinmind-task-checker/`, readable by you only. Delete that
folder when you are finished.

## Retired skills

Each old name has a permanent redirect. Most topics had no real successor and go to the closest skill.

| Retired skill | Successor |
| --- | --- |
| `twinmind-ci-integration` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-common-errors` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-core-workflow-a` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-core-workflow-b` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-cost-tuning` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-data-handling` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-debug-bundle` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-deploy-integration` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-enterprise-rbac` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-hello-world` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-incident-runbook` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-install-auth` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-migration-deep-dive` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-multi-env-setup` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-observability` | [`twinmind-task-checker`](skills/twinmind-task-checker/SKILL.md) |
| `twinmind-performance-tuning` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-prod-checklist` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-rate-limits` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-reference-architecture` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-sdk-patterns` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-security-basics` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-upgrade-migration` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |
| `twinmind-webhooks-events` | [`twinmind-local-dev-loop`](skills/twinmind-local-dev-loop/SKILL.md) |

## Design records

Research, requirements and test-data sources are in
[`000-docs/`](https://github.com/jeremylongshore/tons-of-skills-marketplace/tree/main/plugins/saas-packs/twinmind-pack/000-docs).
This pack is independent and is not endorsed by TwinMind.
