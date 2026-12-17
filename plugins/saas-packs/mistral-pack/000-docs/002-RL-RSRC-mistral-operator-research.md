# Mistral Operator Research

**Status:** draft research input for the v2 rebuild (not yet reviewed by the owner)
**Date:** 2026-12-16. Every source below was retrieved on this date unless another date is given.
**Feeds:** [`003-PR-PRDC-mistral-v2-operator-prd.md`](003-PR-PRDC-mistral-v2-operator-prd.md)
**Seed:** [`004-DR-STND-mistral-seed-sources.md`](004-DR-STND-mistral-seed-sources.md)
**Method step:** 1, Frame: research (`000-docs/844-DR-buildplan/846-DR-STND-frame-research.md`)

Labels: **Existing** means the source says it is true today. **Proposed** means it is our plan and
not built. **Unknown** means no primary source settled it.

## Method

- **Primary sources read:** the Mistral docs through their markdown mirror
  (`https://docs.mistral.ai/llms.txt` and `https://docs.mistral.ai/llms/<path>/llms.txt`): models,
  model lifecycle, deprecations, pricing, error glossary, known limitations, usage limits, billing,
  subscriptions, API keys, Admin API, zero data retention, batch, deployment, priority tier and
  release notes. Also the PyPI and npm registry entries for both SDKs, the SDK repositories'
  READMEs and RELEASES files, and the public status JSON.
- **Pain discovery only:** the full issue lists of `mistralai/client-python` (174 issues) and
  `mistralai/client-ts` (74 issues), tallied by keyword in issue titles. These counts are
  approximate and clusters overlap. Issues show where operators struggle; they never establish how
  the product behaves.
- **Out of scope:** `mistralai/mistral-inference` (10,821 stars, 1 open issue). Its issues concern
  self-hosting open weights (torch, GPU, model files), not the hosted API.
- **Came back empty (rule 7):** searches for Reddit and Hacker News threads on Mistral API
  reliability and 429s found no usable primary threads. Third-party "Mistral 429" blogs and
  copies of this pack's own skills on aggregator sites were not used as evidence.
- **Stale sources set aside:** Help Center articles 455206 and 450104 describe a phone-verified free
  "Experiment" plan. Current docs contradict them, so they are treated as stale.
- **Live account:** none. No Mistral API key was available, so nothing was checked against a live
  account. Every behaviour below comes from documentation; § 7 lists what only a live account can
  settle.

## 1. Access paths

| Path | Official? | Auth | Plan needed | Limits |
| ---- | --------- | ---- | ----------- | ------ |
| REST API `https://api.mistral.ai/v1` (also `api.eu.mistral.ai`, `api.us.mistral.ai`) | Official | `Authorization: Bearer <key>`; Studio key scoped to one Workspace | Pay-as-you-go credits, Pro or Team. Free mode can create keys but calls fail with 402 code 2314 ([billing](https://docs.mistral.ai/admin/billing-usage/usage-limits)) | Per Organization and per model: tokens per minute plus requests per second; audio seconds per minute and per month; OCR pages per minute ([usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits)) and OCR requests per minute ([known limitations](https://docs.mistral.ai/resources/known-limitations)) |
| Admin API `https://api.mistral.ai/v1/admin` | Official, Preview | `x-api-key` admin key; a standard key never works | Enterprise only, not self-serve ([Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics)) | Not documented |
| Beta billing reads `/v1/billing/subscription`, `/v1/billing/budget`, `/v1/billing/spending-limits/me`; `beta.users.whoami` | Official (SDK 3.12.0, beta) | Standard key | Unknown which plans and roles succeed ([SDK billing docs](https://github.com/mistralai/client-python/blob/main/docs/sdks/billing/README.md)) | Unknown |
| Python SDK `mistralai` 3.12.0 | Official (Speakeasy-generated) | API key, or service account via `MISTRAL_SA_TOKEN_PATH` since 3.0.0 | Same as REST | Same as REST ([PyPI](https://pypi.org/project/mistralai/)) |
| TypeScript SDK `@mistralai/mistralai` 4.1.0 (npm latest) | Official | API key | Same as REST | Same as REST ([npm](https://www.npmjs.com/package/@mistralai/mistralai)) |
| Agents SDK `mistralai-agents` 1.2 and `mistral` CLI (`agents serve`, `agents deploy`) | Official, public preview since 2026-11-05 | API key | Same as REST | Not documented ([migration page](https://docs.mistral.ai/studio/agents/getting-started/from-agents-api)) |
| Studio console (console.mistral.ai) and Admin Panel (admin.mistral.ai) | Official, UI only | Account login | Rate-limit, key and usage views are UI-only below Enterprise | n/a |
| Status JSON `https://status.mistral.ai/api/v2/summary.json` and `/api/v2/incidents.json` | Official, public | None | None | The HTML page answers 403 to scripts (Cloudflare challenge); the JSON answers 200 ([status JSON](https://status.mistral.ai/api/v2/summary.json)) |
| Docs markdown mirror `docs.mistral.ai/llms.txt` | Official | None | None | n/a ([llms.txt](https://docs.mistral.ai/llms.txt)) |
| Managed clouds: Bedrock, Azure AI, Vertex AI, Snowflake Cortex, watsonx, Outscale; self-deployment with vLLM, TGI, TensorRT-LLM | Official partner paths | Each cloud's own auth | Each cloud's own plan | Each cloud's own limits ([deployment](https://docs.mistral.ai/inference/deployment)) |
| Official MCP server for platform operations | **Unknown**: none found | n/a | n/a | n/a |
| Free-tier trackers, "Experiment plan" articles | Community or stale | n/a | n/a | Not used |

Webhooks and triggers (launched 2026-11-05) push events to the user's own tools; they are not a
read path into Mistral ([release notes](https://docs.mistral.ai/resources/release-notes)).

## 2. API or product surface

**Read endpoints a skill can use without side effects (Existing):**

- `GET /v1/models`, `GET /v1/models/{id}`: which models a key can see, with `deprecation`,
  `deprecation_replacement_model` and `capabilities` per model
  ([models endpoint](https://docs.mistral.ai/api/endpoint/models)). Unknown whether a Free-mode key
  gets 200 or 402 here.
- `GET /v1/batch/jobs`, `GET /v1/batch/jobs/{id}` ([batch](https://docs.mistral.ai/api/endpoint/batch)).
- `GET /v1/files`, `GET /v1/files/{id}` (list, retrieve)
  ([files API reference](https://docs.mistral.ai/api/endpoint/files)).
- `beta.agents.list_pages`, `get`, `list_versions`, `list_version_aliases`; `beta.conversations.list`,
  `get`, `get_history`, `get_messages`; `beta.libraries.list`, `get`, `accesses.list`,
  `documents.list`, `get`, `status`
  ([Python SDK README](https://github.com/mistralai/client-python/blob/main/README.md)).
- Beta billing reads and `whoami` (see § 1).
- Admin API (Enterprise): `GET /v1/admin/users`, `/roles`, `/usage?month=&year=&workspace_id=`,
  `/spend-limit`, `/rate-limit`, workspaces and audit logs
  ([Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics)).
- Status JSON (see § 1).

**Calls that cost money or change state (Existing), which no operator in this pack may make:**
`POST /v1/chat/completions`, `/v1/responses`, `/v1/fim/completions`, `/v1/embeddings`, `/v1/ocr`,
`/v1/moderations`, `/v1/classifications`, audio; `POST /v1/batch/jobs` and cancel or delete; file
upload and delete; `models.update`, `archive`, `unarchive`, `delete`; and
`POST /v1/api-keys/self-revoke`, which permanently revokes the calling key
([SDK API keys docs](https://github.com/mistralai/client-python/blob/main/docs/sdks/apikeys/README.md)).

**Surface changes since the current pack was written (Existing):**

1. **Agents.** The Agents and Conversations API is announced as **about to be deprecated**, with no
   date published: "The Agents API v1 is about to be deprecated"
   ([agent tools](https://docs.mistral.ai/studio/agents/agent-tools)) and "The Agents API and
   durable agents in Workflows are about to be deprecated"
   ([choose what to build](https://docs.mistral.ai/studio/choose-what-to-build)). Its guides have
   moved to the docs' Deprecated section, but the
   [deprecated features table](https://docs.mistral.ai/resources/deprecated) does not list it. The
   documented replacement is the Agents SDK ("The Agents SDK replaces the Agents and Conversations
   API"), `mistralai-agents>=1.2.0,<1.3`, in public preview since 2026-11-05
   ([migration page](https://docs.mistral.ai/studio/agents/getting-started/from-agents-api)). Status
   for drift purposes: **pending deprecation**, not deprecated.
2. **Fine-tuning and Classifier Factory** are deprecated, "no longer actively supported", with "No
   replacement documented". Python SDK 3.12.0 has no fine-tuning jobs resource. The status page
   still lists a Fine-Tuning API component
   ([deprecated fine-tuning](https://docs.mistral.ai/resources/deprecated/finetuning)).
3. **Moderation.** `mistral-moderation-2411` and `safe_prompt` are deprecated in favour of
   `mistral-moderation-2603` and Custom Guardrails (`moderation_llm_v2`)
   ([guardrailing](https://docs.mistral.ai/resources/deprecated/guardrailing)).
4. **SDK majors.** Python 2.0.0 (2026-03-10) moved imports to `from mistralai.client import Mistral`;
   3.0.0 (2026-09-28) moved to httpx2 and removed `code_interpreter`, `web_search` and
   `web_search_premium` as tools on chat and agents completions. TypeScript 3.0.0 shipped
   2026-10-20 and 4.0.0 on 2026-11-30; npm latest is 4.1.0 while the repository's `package.json`
   shows 4.2.0 ([PyPI](https://pypi.org/project/mistralai/),
   [npm](https://www.npmjs.com/package/@mistralai/mistralai)). The `MIGRATION.md` that the Python
   RELEASES file points to returns 404 on `main`.
5. **Stateless conversation APIs** now include `/v1/responses` (for porting OpenAI integrations)
   and `/v1/responses/input_tokens` alongside `/v1/chat/completions`
   ([conversations](https://docs.mistral.ai/inference/conversations)).

## 3. Data model

| Object | Fields the docs say are returned | Source |
| ------ | -------------------------------- | ------ |
| Model | `id`, `capabilities`, `deprecation`, `deprecation_replacement_model`; TS 4.0.0 added `embedding` | [models endpoint](https://docs.mistral.ai/api/endpoint/models) |
| Batch job | `status` in QUEUED, RUNNING, SUCCESS, FAILED, TIMEOUT_EXCEEDED, CANCELLATION_REQUESTED, CANCELLED ([batch processing](https://docs.mistral.ai/inference/batch-processing)); `timeout_hours` set at creation, default 24, below 7 days, after which an unfinished job expires ([batch processing](https://docs.mistral.ai/inference/batch-processing)); `total_requests`, `succeeded_requests`, `failed_requests`, `completed_requests`; `output_file`, `error_file`; one model per job | [batch endpoint](https://docs.mistral.ai/api/endpoint/batch) |
| File | id, purpose, size (max 512 MB), `expiry` (1–336 hours, else kept until deleted), `visibility` (Workspace by default, `user` to restrict) | [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| Error body | HTTP status plus a `type` (for example `rate_limited`, `invalid_model`) and a four-digit `code` sent as a string (for example `"1300"`); Agents and Conversations errors use a numeric `code` instead; 401 returns `{"detail": "Invalid API Key"}` with no code; the OpenAI-compatible endpoint wraps errors in an `error` object | [error glossary](https://docs.mistral.ai/resources/error-glossary) |
| Rate-limit headers | `Retry-After`, `x-ratelimit-limit-*`, `x-ratelimit-remaining-*`; Free mode shows `x-ratelimit-limit-req-minute: 0` on main chat models | [error glossary](https://docs.mistral.ai/resources/error-glossary) |
| Completion usage | `usage` token counts; streaming needs `stream_options.include_usage`; an idle stream times out after 10 minutes | [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| OCR usage | `usage_info.pages_processed` (billing unit) | [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| Admin usage (Enterprise) | Cost by category (`chat`, `completion`, `ocr`, `audio`, `audio_characters`, `audio_agents`, `connectors`, `libraries_api`, `vibe_code`), period (`start_date`, `end_date`) and `currency`, not by model. Completion, OCR, connector, transcription and speech usage made with a Vibe API key is reported under `vibe_code`. Compatibility-only fields: `fine_tuning` is always empty and `vibe_usage` is always `0` | [Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics) |
| Status summary | Components (16 at retrieval, exact names: "Completion API", "Embedding API", "OCR API", "Agents API", "Conversations API", "Fine-Tuning API", "Audio API", "Integrations API", "Files API", "Batch API", "Workflows API", "Console", "Prompts API", "Responses API", "Skills API", "Vibe"; only Console and Vibe lack the " API" suffix) and incidents; "All Systems Operational" with no open incidents at retrieval | [status JSON](https://status.mistral.ai/api/v2/summary.json) |

**Error codes the docs define (Existing)** ([error glossary](https://docs.mistral.ai/resources/error-glossary),
Common error codes table and per-status sections, retrieved 2026-12-16). The `code` is a four-digit
string; triage keys on the pair (HTTP status, `code`) and reads `type` as a cross-check.

| HTTP | Code | `type` | Meaning |
| ---- | ---- | ------ | ------- |
| 400 | 1500 | `invalid_model` | Unknown, misspelled or retired model ID ("Invalid model: <name>"), or missing `model` ("Missing model parameter."). One of two documented outcomes after retirement; see § 4 lifecycle and § 5 cluster 8 |
| 400 | 3730 | n/a | OCR document with too many pages (over 1,000 for a PDF) ([known limitations](https://docs.mistral.ai/resources/known-limitations)) |
| 400 | **Unknown** | n/a | OCR document over 50 MB: the size limit is documented, no code is |
| 402 | 2300 | `billing_customer_monthly_spending_limit_reached` | Monthly overage spending cap reached |
| 402 | 2302 | `billing_payment_failure` | A recent invoice payment failed |
| 402 | 2303 | `billing_api_budget_exhausted` | Included API budget exhausted and pay-as-you-go not enabled |
| 402 | 2304 | `billing_vibe_budget_exhausted` | Vibe Code budget included in the plan exhausted |
| 402 | 2306 | Unknown (the Common error codes table gives a `type` only for the 403 variant) | Non-personal Organization has no plan (only the personal Organization can use Free mode) |
| 402 | 2308 | `billing_wallet_depleted` | Prepaid credits depleted |
| 402 | 2309 | `billing_spend_limit_org` | Organization spending limit reached |
| 402 | 2310 | `billing_spend_limit_workspace` | Workspace spending limit reached |
| 402 | 2311 | `billing_spend_limit_user_group` | User group spending limit reached |
| 402 | 2312 | `billing_spend_limit_user` | User spending limit reached |
| 402 | 2313 | `billing_spend_limit_api_key` | API-key spending limit reached |
| 402 | 2314 | `billing_no_api_budget_configured` | Free mode or no API budget ("You need a subscription to access this API") |
| 403 | 2305 | `billing_organization_inactive` | Organization inactive |
| 403 | 2306 | `billing_api_tier_pending` | API tier activation pending |
| 403 | 2307 | `billing_spend_check_denied` | Billing spend check denied (for example a payment dispute) |
| 429 | 1300 | `rate_limited` | The Organization's own rate limit; with `x-ratelimit-limit-req-minute: 0` it means Free mode |
| 429 | 3505, 3801 | `backend_out_of_capacity` | Model out of capacity, not the caller's limit |
| 503 | 3505, 3801 | `internal_server_error` | Same capacity condition returned as 503 |
| 500 or 503 | 1000 | `internal_server_error` | Service unavailable |
| 503 | 3800 | `internal_server_error` | Service unavailable |

Spending-limit scope map for triage (Existing, same source): 2309 Organization, 2310 Workspace,
2311 user group, 2312 user, 2313 API key. The `message` names the limit and when it resets.

**Observed in issues, not documented (pain evidence only):**

| HTTP | Code | Observation | Source |
| ---- | ---- | ----------- | ------ |
| 400 | 3740 | OCR rejected valid PDFs. A full-text search of `https://docs.mistral.ai/llms-full.txt` on 2026-12-16 found no 3740 error code | [client-python #485](https://github.com/mistralai/client-python/issues/485) |

## 4. Plans, admin and compliance

**Plans (Existing)** ([subscriptions](https://docs.mistral.ai/admin/billing-usage/subscriptions),
[usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits)):

- **Free mode** (default): Vibe and Studio usage, no API usage. Keys can be created; calls return
  402 code 2314. Exactly one personal Organization.
- **Pay-as-you-go:** prepaid credits by card or gift code.
- **Pro** $14.99/month and **Team** $24.99/user/month, excluding taxes and subject to fair usage
  ([mistral.ai/pricing](https://mistral.ai/pricing), retrieved 2026-12-16; the docs pages do not
  state the prices): a monthly API allowance, then pay-as-you-go from credits. The size of the
  allowance is not stated (Unknown).
- **Enterprise:** by contact. Enterprise-only: the Admin API
  ([Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics)), audit logs
  ([audit logs](https://docs.mistral.ai/admin/monitor-comply/audit-logs)) and SAML SSO
  ([SAML SSO](https://docs.mistral.ai/admin/set-up-organization/sign-in-method/saml-sso)).

**Admin controls (Existing):** hierarchy Enterprise Account › Organization › Workspaces › members,
groups and keys. Roles include `member`, `organization_admin`, `workspace_contributor`, and Admin
and Billing org roles; legacy codes A, M, B are deprecated. Spending limits can be set per
Organization, Workspace, user group (Enterprise only), user or API key
([limits](https://docs.mistral.ai/admin/billing-usage/limits)); the monthly overage cap needs the
Admin or Billing role; the 80% credit email goes to Admin and Billing roles
([usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits)). API keys are scoped to
one Workspace; Workspace, connector scope and expiry are fixed at creation; expiry policies arrived
2026-08-20; Studio-key requests count against Organization rate limits
([API keys](https://docs.mistral.ai/admin/identity-access/api-keys)).

**Rate-limit scope (Existing, design-driving):** rate limits sit at the Organization level per
model, shared across all Workspaces and API keys in the Organization; Organization admins can add
per-Workspace rules in its Quota tab, which apply on top and can only make that Workspace stricter
([Workspace usage limits](https://docs.mistral.ai/admin/workspaces/usage-limits)). **Exception:**
Vibe and Mistral Code keys are rate-limited per user, not per Organization (same page, and
[API keys](https://docs.mistral.ai/admin/identity-access/api-keys)). Spending limits are the
per-Workspace spend control ([limits](https://docs.mistral.ai/admin/billing-usage/limits)). The current pack says
limits are "workspace-shared across keys" in four skills; that is stale.

**Prices (Existing, docs pricing page)** ([pricing](https://docs.mistral.ai/inference/pricing)), per
million tokens unless noted: Large 4 $0.70 in, $0.07 cached, $2.10 out; Small 4 $0.15 in, $0.60
out; Ministral 3 14B $0.20, 8B $0.15, 3B $0.10; OCR 4.1 $4 per 1,000 pages, OCR 3 $2; Mistral Embed
$0.10; Codestral Embed $0.15; Moderation 2603 free; Voxtral Mini Transcribe 3 $0.0035 per minute;
TTS 3 $13 per million characters. Batch is 50% off
([batch processing](https://docs.mistral.ai/inference/batch-processing)); cached input is "up to 90%
savings" ([priority tier](https://docs.mistral.ai/inference/priority-tier)); the docs pricing page
states neither discount. **Conflict:**
`https://mistral.ai/pricing` shows "Mistral Large" at $0.5 in / $1.5 out. Which page is
authoritative is Unknown; any cost arithmetic must cite the page and date it used.

**Priority Tier (Existing):** `service_tier` `auto` or `standard_only` (default), needs an
entitlement set by Mistral sales, falls back to Standard
([priority tier](https://docs.mistral.ai/inference/priority-tier)).

**Data retention and ZDR (Existing)**
([zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention)):

- Documented as available on pay-as-you-go for supported stateless API calls; availability on Pro,
  Team or Enterprise is not stated (Unknown). Requested through support with a stated reason;
  Mistral may deny it. Once approved it shows under Admin Panel › Vibe › Privacy.
- Covers stateless endpoints only: chat completions, responses and input_tokens, FIM, embeddings,
  moderations and chat moderations, classifications and chat classifications, OCR, audio speech,
  audio transcriptions.
- Excludes Labs and Public Preview models.
- Does not cover agents, conversations, libraries, batch files, `/v1/files`, Vibe Work, Chat, or
  traces sent to Studio Observability.
- ZDR and training opt-out are separate controls; the ZDR page links Help Center article
  [455207](https://help.mistral.ai/en/articles/455207-can-i-opt-out-of-my-input-or-output-data-being-used-for-training)
  for opt-out. The opt-out's Admin Panel path and whether API and Vibe have separate toggles are
  **Unknown**: no docs page (full-text search of `llms-full.txt`, 2026-12-16) names the setting;
  confirm in the live Admin Panel or that article.
- Labs and Public Preview models "Don't support data collection opt-out"
  ([model lifecycle](https://docs.mistral.ai/inference/model-lifecycle)), so opt-out does not cover
  them.
- The default retention period for non-ZDR API data is not stated in the docs read (Unknown).
  Third parties say 30 days; no primary source confirmed it.

**Regions (Existing):** the SDKs define named servers `eu` and `us` besides the default host. The
global endpoint does not guarantee where inference runs; some models are not offered in every
region, and the `mistral-ocr-4` alias does not work on `api.us.mistral.ai`
([known limitations](https://docs.mistral.ai/resources/known-limitations)).

**Security advisories (Existing)** ([release notes](https://docs.mistral.ai/resources/release-notes)):
MAI-2026-001 (2026-03-16, Files API input filtering and access restriction); MAI-2026-002
(2026-05-12, TanStack supply-chain attack affecting Mistral SDK packages); MAI-2026-003
(2026-09-14, Vibe shell permission vulnerabilities).

**Model lineup and lifecycle (Existing)** ([models](https://docs.mistral.ai/models),
[model lifecycle](https://docs.mistral.ai/inference/model-lifecycle)):

- Current: Mistral Large 4 (`mistral-large-latest`, 1M context, Public Preview since 2026-10-06);
  Mistral Small 4 (`mistral-small-2603`); Ministral 3 (14B, 8B, 3B; `*-2512`); OCR 4.1
  (`mistral-ocr-latest`), OCR 3 still available; Voxtral 3 family (Public Preview since
  2026-10-20); `mistral-embed-2312`, `codestral-embed-2505`; `mistral-moderation-2603`; third-party
  `zai-glm-5-3`, `zai-glm-5-3-flash`, `zai-glm-5-4`, `deepseek-v4-1-flash-1017`.
- Retiring: Codestral 25.08 (`codestral-2508`, `codestral-latest`) on **2026-12-31**, no
  alternative listed. Mistral Large 3, Medium 3.5 (`mistral-medium-latest`) and Voxtral v2 models on
  2027-04-30.
- Retired in 2026: OCR 4.0, GLM 5.2, NeMo, Medium 3 and 3.1, Magistral 1.2, Devstral 2, Small 3.2,
  Moderation 2411, Pixtral Large, Large 2.1. About 55 models are listed as deprecated or retired.
- Policy: 6 months' notice for GA models, 1 month for Labs, Public Preview and third-party models.
  OCR 4.0 was deprecated 2026-09-29 and retired 2026-09-30. After retirement an ID either fails with
  400 error (`type` `invalid_model`, code `"1500"`) or is routed to its replacement and billed at the replacement's price, and
  fails with 403 if the tier lacks the replacement. `-latest` and major aliases can change behaviour
  and price without notice.
- Whether Large 4 is GA on 2026-12-16 is Unknown; no GA note appears in the release notes. This
  matters because ZDR excludes Public Preview models.

## 5. Operator pain clusters

Counts are approximate keyword tallies over issue titles in the two SDK repositories (retrieved
2026-12-16); clusters overlap. Ranked by frequency and severity.

| # | Cluster | What goes wrong | Sources |
| - | ------- | --------------- | ------- |
| 1 | OCR, files and document inputs (~37 issues, 23 since 2025-07) | Valid PDFs rejected with 3740 (issue-reported, not a documented code); OCR drops a column at default DPI; `files.upload(purpose='ocr')` type mismatch; TS multipart uploads produce 422; no OCR on Azure; 50 MB / 1,000-page cap (3730 is documented for the page limit only; no code documented for size); two OCR rate limits apply together; OCR batch responses carry no rate-limit headers | [client-python #485](https://github.com/mistralai/client-python/issues/485), #581, #246, #196; client-ts #180, #190, #122, #157; [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| 2 | SDK breaking majors and import/install breakage (~33 issues plus ~13 on migration docs) | Three breaking Python majors (1.0.0 2024-08-07, 2.0.0 2026-03-10, 3.0.0 2026-09-28) and TS majors; imports moved; types renamed; dependency pins conflict; README examples out of date; the migration guide is missing. Present every year 2023–2026 | [v2.0.0 release](https://github.com/mistralai/client-python/releases/tag/v2.0.0); client-python #211, #561, #366, #294, #171, #593; client-ts #146 |
| 3 | Structured output and JSON schema (~30) | `json_object` can stream whitespace indefinitely if the prompt omits JSON; schema adherence not guaranteed; tools plus `json_schema` break agent flows; `response_format_from_pydantic_model` breaks aliases; `chat.parse` crashes on arrays or scalars | [client-python #637](https://github.com/mistralai/client-python/issues/637), #633, #310, #560, #582; client-ts #294, #77, #138; [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| 4 | Function calling and `tool_choice` (~25) | 400 "Not the same number of function calls and responses"; `tool_choice=required` ignored or hangs; Large 4 returns `finish_reason=tool_calls` with no tool calls; parameter descriptions dropped; max 128 tools | client-ts #106; client-python #234, #419, #474, #652, #471, #632; [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| 5 | Streaming (~25) | Missing chunks; leaked connections on error status; DONE-token parse failures; usage absent unless `include_usage` is set; 10-minute idle timeout | [client-ts #75](https://github.com/mistralai/client-ts/issues/75), #36, #264; client-python #532, #624, #628, #40 |
| 6 | Agents, Conversations and handoffs (~24, 16 since 2025-07) | Handoffs return 500; `web_search` breaks validation; beta agents cannot be deleted; typed inputs and headers silently dropped; the surface itself is announced as about to be deprecated (no date) in favour of a preview SDK | [client-python #299](https://github.com/mistralai/client-python/issues/299), #242, #243, #414, #640, #661, #662; client-ts #141, #144, #212; [migration page](https://docs.mistral.ai/studio/agents/getting-started/from-agents-api) |
| 7 | 429s, capacity and reliability (~16 plus status history) | Teams cannot tell their own limit (1300) from provider capacity (3505/3801); Free-mode keys show a limit of 0; SDKs do not expose rate-limit headers; timeouts and intermittent 411s | [error glossary](https://docs.mistral.ai/resources/error-glossary); client-python #178, #449; client-ts #169, #142, #190, #191; [status page](https://status.mistral.ai/) (model-level degradations Oct–Dec 2026, for example Small 4 on 2026-10-23) |
| 8 | Model retirement churn (docs, ~55 deprecated or retired models) | Codestral 25.08 retires 2026-12-31 with no listed alternative; Public Preview models get 1 month's notice (OCR 4.0 got one day between deprecation and retirement); retired IDs either fail or silently reroute at a new price; Large 4 `reasoning_effort` narrowed 2026-10-29 | [model lifecycle](https://docs.mistral.ai/inference/model-lifecycle), [models](https://docs.mistral.ai/models), [release notes](https://docs.mistral.ai/resources/release-notes); client-python #564, #441 |
| 9 | Cost and usage attribution (~9 plus docs gate) | Per-model usage API is Enterprise-only; non-Enterprise teams see spend only in the UI; usage fields untyped; OTEL spans omit cached tokens; no daily-usage endpoint (asked 2024) | [usage limits](https://docs.mistral.ai/admin/billing-usage/usage-limits), [Admin API](https://docs.mistral.ai/admin/admin-api/usage-metrics); client-python #50, #572, #614, #502; client-ts #240 |
| 10 | Supply-chain compromise, May 2026 (6 issues plus advisory) | The "Mini Shai-Hulud" attack (through TanStack) published 10 compromised versions; see the affected-versions table below. PyPI `mistralai` 2.4.6 ran a credential harvester on import; PyPI then quarantined the package and installs broke. The npm versions are documented as non-functional but should still be removed. Operators must pin, hash-lock and audit installed and locked versions | [MAI-2026-002](https://docs.mistral.ai/resources/release-notes/mai-2026-002-tanstack-supply-chain-attack-mistral-sdk) (published 2026-05-12, updated 2026-05-14); [GHSA-wx9m-wx4f-4cmg](https://github.com/mistralai/client-python/security/advisories/GHSA-wx9m-wx4f-4cmg), [GHSA-jgg6-4rpr-wfh7](https://github.com/mistralai/client-ts/security/advisories/GHSA-jgg6-4rpr-wfh7); [client-python #523](https://github.com/mistralai/client-python/issues/523), #524; client-ts #217, #236 |
| 11 | Azure and GCP partner clients (~10) | GCP client timeouts and image failures; Azure OCR endpoint wrong; TS user-agent hook throws on every request | [client-ts #52](https://github.com/mistralai/client-ts/issues/52), #295; client-python #253, #207, #292, #479 |
| 12 | Batch (~5, mostly docs) | Incomplete results; `BatchClient.wait()` crashes on transient errors in multi-hour polls; oversized inline batches return HTML 400; batch files are outside ZDR | [client-python #625](https://github.com/mistralai/client-python/issues/625), #159, #246; client-ts #97; [batch](https://docs.mistral.ai/inference/batch-processing) |
| 13 | Fine-tuning (~3) | API deprecated with no replacement and no date; 422 "Model not available for this type of fine-tuning". Evidence supports a wind-down concern, not an operating workflow | [deprecated](https://docs.mistral.ai/resources/deprecated); client-python #450; client-ts #70, #34 |
| 14 | Data retention, ZDR and region scope (docs only, **no issue evidence**) | ZDR is case-by-case, endpoint-scoped and excludes Public Preview models, files, batch and agents; default retention unstated; global endpoint gives no region guarantee. Pain is inferred from the docs' complexity and is marked as inference | [zero data retention](https://docs.mistral.ai/admin/monitor-comply/zero-data-retention), [known limitations](https://docs.mistral.ai/resources/known-limitations) |
| 15 | Realtime and audio (~10, all since 2025-07) | Browser realtime impossible (header-only auth on WebSocket upgrade); Node crash on unanswered upgrade; dropped events; context bias ignored. Public Preview surface | [client-ts #252](https://github.com/mistralai/client-ts/issues/252), #281, #282; client-python #357, #338 |

**MAI-2026-002 affected versions (Existing)**
([advisory](https://docs.mistral.ai/resources/release-notes/mai-2026-002-tanstack-supply-chain-attack-mistral-sdk),
retrieved 2026-12-16). The advisory counts a version as affecting you if it was installed during the
exposure window or is present in a lockfile, build artifact, container image, package cache or
deployment image. npm versions were uploaded 2026-05-11 22:45 UTC and removed 2026-05-12 01:53 UTC;
the PyPI release was uploaded 2026-05-12 00:05 UTC and removed 03:05 UTC.

| Ecosystem | Package | Affected versions |
| --------- | ------- | ----------------- |
| npm | `@mistralai/mistralai` | 2.2.2, 2.2.3, 2.2.4 |
| npm | `@mistralai/mistralai-azure` | 1.7.1, 1.7.2, 1.7.3 |
| npm | `@mistralai/mistralai-gcp` | 1.7.1, 1.7.2, 1.7.3 |
| PyPI | `mistralai` | 2.4.6 |

Clusters 3, 4, 5 and 15 are SDK or model-behaviour bugs. A read-only operator cannot fix them; it
can only classify the symptom (cluster 7's triage) or flag the affected SDK version (cluster 2's
drift audit). The PRD decides scope.

## 6. Competitive context (scoping only)

- The Langfuse pack 2.1.0 in this repository is the reference operator build (five operators, one
  shared read-only client). Nothing in Mistral's own tooling offers a read-only drift, triage or
  reconciliation report; the Studio console and Admin Panel show state but do not compare it with an
  application's code or job ledger (Existing, from the access-path survey in § 1).
- Mistral's API is OpenAI-compatible on `/v1/chat/completions` and `/v1/responses`
  ([conversations](https://docs.mistral.ai/inference/conversations)). Many teams call it through a
  wrapper, so code scans must recognise OpenAI-client calls pointed at a Mistral base URL, not only
  `mistralai` imports (Proposed design consequence).
- No market sizing is recorded.

## 7. Open questions that need a live account

1. Does `GET /v1/models` succeed (200) on a Free-mode key, or return 402 code 2314?
2. Do `/v1/billing/subscription`, `/v1/billing/budget`, `/v1/billing/spending-limits/me` and
   `beta.users.whoami` work on non-Enterprise keys? Which role do they need, what do they return,
   and do they cost anything?
3. Which `x-ratelimit-*` header names come back on a 200 response, per endpoint, and at what
   granularity (second, minute, month)? Is `x-ratelimit-tokens-query-cost` real?
4. Do per-Workspace Quota rules behave as documented (stricter only, on top of the shared
   Organization limit), and do Vibe and Mistral Code keys show per-user limits in the headers? (The
   Organization-level scope itself is documented on
   [Workspace usage limits](https://docs.mistral.ai/admin/workspaces/usage-limits).)
5. After a retirement date, which models return 400 `invalid_model` and which are silently
   rerouted to a replacement?
6. Does `GET /v1/fine_tuning/jobs` still answer?
7. Do oversized inline batches really return an HTML 400 body, and do OCR batch responses omit
   rate-limit headers?
8. Is Mistral Large 4 still Public Preview (and so excluded from ZDR), or GA?
9. Which price is authoritative for Large: $0.70/$2.10 (docs) or $0.5/$1.5 (marketing page)? A live
   billing read or invoice line may settle it.
10. How large is the Pro and Team monthly API allowance?
11. What does the Enterprise Admin API usage response contain, at what granularity, and what format
    does the non-Enterprise Admin Panel usage export use? (Needs Enterprise, or a UI export.)
12. What is the default retention for non-ZDR API inputs and outputs? (Not a live-account question;
    needs the privacy policy or Help Center article 156207, which returned 404 on one URL.)
13. Does an official Mistral MCP server for platform operations exist? (Docs question; none found.)
14. Where did the Python `MIGRATION.md` go? (Repository question; 404 on `main`.)
