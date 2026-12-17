# Lifecycle, deprecations, SDK changes and advisories

Facts behind `drift-reference.json`, retrieved 2026-12-16. Mistral's prose is not copied; each
fact links to its source. Re-read the sources when `classify_drift.py` warns the table is stale
(more than 30 days old) and update the JSON and its `retrieved` date together.

## Model lifecycle policy

Source: [model lifecycle](https://docs.mistral.ai/inference/model-lifecycle).

- Notice: 6 months for GA models; 1 month for Labs, Public Preview and third-party models. OCR 4.0
  was deprecated 2026-09-29 and retired 2026-09-30.
- After retirement an ID either fails with HTTP 400 (`type` `invalid_model`, `code` `"1500"`) or is
  routed to its replacement and billed at the replacement's price, failing with 403 if the tier
  lacks the replacement. Which outcome applies to a given ID is research question 5.
- `-latest` and major aliases can change behaviour and price without notice.

## Deprecation table (as of 2026-12-16)

Source: [models](https://docs.mistral.ai/models).

| Model | IDs | Status | Date | Replacement |
| ----- | --- | ------ | ---- | ----------- |
| Codestral 25.08 | `codestral-2508`, `codestral-latest` | retiring | 2026-12-31 | none listed |
| Mistral Medium 3.5 | `mistral-medium-latest` | retiring | 2027-04-30 | not recorded here |
| Mistral Large 3, Voxtral v2 | not itemised here | retiring | 2027-04-30 | not recorded here |
| Pixtral Large, NeMo, Small 3.2, Moderation 2411 and others | `pixtral-large-latest`, `open-mistral-nemo`, `mistral-small-2506`, `mistral-moderation-2411` | retired in 2026 | exact dates not recorded | Moderation: `mistral-moderation-2603` |

About 55 models are listed as deprecated or retired; the table carries only those an application
is likely to still reference. A model the table does not know is listed as "model-like, not
classified" rather than guessed. Mistral Large 4 (`mistral-large-latest`) is Public Preview since
2026-10-06; whether it is GA is Unknown (research question 8), so the report treats it as Public
Preview (1-month notice).

## SDK breaking changes

Sources: [PyPI](https://pypi.org/project/mistralai/),
[npm](https://www.npmjs.com/package/@mistralai/mistralai),
[v2.0.0 release](https://github.com/mistralai/client-python/releases/tag/v2.0.0).

| Package | Version | Date | Change the scan detects |
| ------- | ------- | ---- | ----------------------- |
| `mistralai` | 1.0.0 | 2024-08-07 | `MistralClient` removed |
| `mistralai` | 2.0.0 | 2026-03-10 | Imports moved: `from mistralai import Mistral` → `from mistralai.client import Mistral` |
| `mistralai` | 3.0.0 | 2026-09-28 | httpx2; `code_interpreter`, `web_search`, `web_search_premium` removed as chat and agents completion tools |
| `@mistralai/mistralai` | 3.0.0, 4.0.0 | 2026-10-20, 2026-11-30 | Majors; breaking details not itemised (npm latest 4.1.0) |

The Python `MIGRATION.md` the release notes point to returned 404 on `main` (research question 14).

## Deprecated features

- **Agents and Conversations API** (`client.beta.agents`, `client.beta.conversations`): announced
  as about to be deprecated, no date
  ([agent tools](https://docs.mistral.ai/studio/agents/agent-tools)). Documented replacement: the
  Agents SDK, `mistralai-agents>=1.2.0,<1.3`, public preview since 2026-11-05
  ([migration page](https://docs.mistral.ai/studio/agents/getting-started/from-agents-api)).
  Reported as `pending-deprecation`, not deprecated.
- **`safe_prompt` and `mistral-moderation-2411`:** deprecated in favour of
  `mistral-moderation-2603` and Custom Guardrails (`moderation_llm_v2`)
  ([guardrailing](https://docs.mistral.ai/resources/deprecated/guardrailing)).
- **Fine-tuning and Classifier Factory:** deprecated, no replacement documented; Python SDK 3.12.0
  has no fine-tuning jobs resource
  ([deprecated fine-tuning](https://docs.mistral.ai/resources/deprecated/finetuning)).

## Advisories

Source: [release notes](https://docs.mistral.ai/resources/release-notes) and
[MAI-2026-002](https://docs.mistral.ai/resources/release-notes/mai-2026-002-tanstack-supply-chain-attack-mistral-sdk)
(published 2026-05-12, updated 2026-05-14).

| Package | Compromised versions |
| ------- | -------------------- |
| `mistralai` (PyPI) | 2.4.6 |
| `@mistralai/mistralai` (npm) | 2.2.2, 2.2.3, 2.2.4 |
| `@mistralai/mistralai-azure` (npm) | 1.7.1, 1.7.2, 1.7.3 |
| `@mistralai/mistralai-gcp` (npm) | 1.7.1, 1.7.2, 1.7.3 |

The advisory counts a version as affecting you if it was installed during the exposure window or
is present in a lockfile, build artifact, container image, package cache or deployment image. PyPI
2.4.6 ran a credential harvester on import. Other advisories (MAI-2026-001 Files API,
MAI-2026-003 Vibe shell) do not concern SDK versions.

## Equivalent `rg` patterns

For a manual cross-check of `scan_repo.py` (read-only):

```bash
rg -n --glob '!node_modules' --glob '!.env*' \
  "[\"'\`](open-)?(mistral|codestral|pixtral|ministral|magistral|devstral|mixtral|voxtral)-[a-z0-9.-]+[\"'\`]"
rg -n '^\s*from mistralai import|MistralClient|\.beta\.(agents|conversations)\b|safe_?[pP]rompt'
rg -n "type[\"']?\s*[:=]\s*[\"'](web_search_premium|web_search|code_interpreter)[\"']"
rg -n 'mistralai' -g 'requirements*.txt' -g 'pyproject.toml' -g 'uv.lock' -g 'poetry.lock' \
  -g 'package.json' -g 'package-lock.json' -g 'pnpm-lock.yaml' -g 'yarn.lock'
rg -n 'api(\.eu|\.us)?\.mistral\.ai' --glob '!.env*'
```
