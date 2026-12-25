# Exa Operator Research

**Status:** draft
**Date:** 2026-12-25 UTC (every source was read on this date unless a different date is given)
**Feeds:** PRD, not yet written
**Method step:** 1, Frame: research (`000-docs/844-DR-buildplan/846-DR-STND-frame-research.md`)

## Method

- **Primary sources first:** Exa docs, the OpenAPI spec (`exa-spec.yaml` v2.0.0), the Team Management spec (v1.0.0), changelog, pricing, terms, privacy policy, SDK source at v2.31.0 and the status page.
- **Community sources only for pain:** issues in `exa-labs/exa-py`, `exa-js` and `exa-mcp-server`, issues in other public repositories, and Hacker News. Most were read as single reports; nobody here reproduced them.
- **No Exa account or key was used, and no paid call was made.** Runtime behaviour below is documented or reported by others, never observed by us.
- **Current pack:** read from `origin/main` at `e8ffd240d77282310fd84aa546a8bc8b9ffb1239`, pack version 1.12.0.
- **Labels:** *Fact* = stated in a cited primary source. *Reported* = community source. *Inference* = our reading. *Unconfirmed* = could not be settled.
- **Empty search:** a web search for Reddit threads complaining about Exa returned none. No sentiment is drawn from that.

Source keys used below:

| Key | URL |
|---|---|
| SPEC | https://exa.ai/docs/exa-spec.yaml |
| LLMS | https://exa.ai/docs/llms.txt and https://exa.ai/docs/llms-full.txt |
| CHG | https://exa.ai/docs/changelog.md |
| DEP | https://exa.ai/docs/reference/deprecations.md |
| BILL | https://exa.ai/docs/admin/billing.md |
| PRICE | https://exa.ai/docs/admin/pricing.md and https://exa.ai/pricing |
| ERR | https://exa.ai/docs/admin/error-codes.md |
| TEAM | https://exa.ai/docs/admin/team-management.md |
| KEYS | https://exa.ai/docs/reference/team-management/list-api-keys.md |
| USAGE | https://exa.ai/docs/reference/team-management/get-api-key-usage.md |
| CREDITS | https://exa.ai/docs/reference/team-management/get-team-credits.md |
| ZDR | https://exa.ai/docs/admin/security/zero-data-retention.md |
| MCP | https://exa.ai/docs/get-started/exa-mcp.md |
| EMA | https://exa.ai/docs/admin/mcp-enterprise-managed-auth.md |
| AUTH | https://exa.ai/auth.md |
| URLMON | https://exa.ai/docs/monitors/url-monitors.md |
| MONEV | https://exa.ai/docs/reference/monitors/webhooks/monitor-event.md |
| SDK | https://exa.ai/docs/sdks/quickstart.md |
| SKILLS | https://github.com/exa-labs/agent-skills |
| STATUS | https://status.exa.ai |
| TOS | https://exa.ai/assets/Exa_Labs_Terms_of_Service.pdf |

## 1. Access paths

| Path | Official? | Auth | Plan needed | Limits |
|---|---|---|---|---|
| REST `https://api.exa.ai` | Official | API key as `Authorization: Bearer` or `x-api-key`; both are documented | Any | Section 4 |
| Team Management `https://admin-api.exa.ai/team-management` | Official | **Service key**, `x-api-key` only | Enabled per team by support@exa.ai; plan floor unconfirmed | 429 with Retry-After documented on credits |
| Hosted MCP `https://mcp.exa.ai/mcp` | Official | None (throttled), OAuth, or `x-api-key` | Any | Keyless limit not published now; CHG 2026-02-02 gave 3 QPS and 150 calls a day |
| EU `https://api.eu.exa.ai`, `https://mcp.eu.exa.ai/mcp` | Official | Key from a separate EU team | Enterprise, through sales | Reduced features; wrong region gives 403 `REGION_UNAVAILABLE` |
| SDKs `exa-py`, `exa-js` (both v2.31.0, MIT, 2026-12-18) | Official | `EXA_API_KEY` | Any | Same as REST |
| OpenAI-compatible `/chat/completions`, `/responses` | Official | API key | Any | Same as Answer and Agent |
| Keyless payment (x402, MPP) on `/search`, `/contents` | Official | Payment header | None | A call with no key can return **402** `X402_PAYMENT_REQUIRED`, not 401 |

- *Fact:* the MCP tools with auth default to `web_search_exa`, `web_fetch_exa`, `agent_run` and `agent_run_status`. `agent_run` is billable. `web_search_advanced_exa` is opt-in with `?tools=`, and that list replaces the defaults.
- *Fact:* AUTH leads with `x-api-key`, and both SDKs send that header themselves ([exa-py `api.py`](https://raw.githubusercontent.com/exa-labs/exa-py/v2.31.0/exa_py/api.py), [exa-js `index.ts`](https://raw.githubusercontent.com/exa-labs/exa-js/v2.31.0/src/index.ts)).
- *Inference:* a text search of the main client file in each SDK found no retry or 429 handling, so callers appear to own backoff. Other SDK files were not read.
- *Fact:* status page at read time showed Search, People, Websets, MCP and Agents all operational. `summary.json` and `v2/components.json` work; its incident JSON, Atom and RSS feeds returned 404.

Sources: SPEC, AUTH, MCP, TEAM, BILL, CHG, STATUS.

## 2. API surface

### 2.1 Read-only, creates things, or costs money

| Class | Endpoints |
|---|---|
| Paid, leaves no durable object | `POST /search`, `/contents`, `/answer`, `/chat/completions`; `POST /findSimilar` (deprecated) |
| Paid, creates a run | `POST /agent/runs`, `POST /responses` |
| Creates recurring spend | `POST /monitors`, `/monitors/{id}/trigger`; Websets searches, enrichments, monitors |
| Creates bulk spend | `POST /batches` (Enterprise beta, header `Exa-Beta: batches-2026-06-06`) |
| Changes or destroys | cancel, stop and delete on runs, monitors, batches, websets; `POST /monitors/batch` (`dry_run` defaults to **true**, deletion permanent) |
| Reads | `GET /agent/runs`, `/agent/runs/{id}`, `/events`; `GET /monitors`, `/monitors/{id}/runs`; `GET /batches`; `GET /websets/v0/*` including `/websets/v0/teams/me` |
| Admin reads (service key) | `GET /api-keys`, `/api-keys/{id}`, `/api-keys/{id}/usage`, `/credits` |
| Admin writes (service key) | create, update, delete, rotate, revoke-previous on keys |

*Unconfirmed:* that all GETs are free. The docs imply it; no sentence states it.

**Every search is a paid call.** There is no free, side-effect-free probe of `/search`. A listing GET is the likely cheap credential probe, subject to the question above.

### 2.2 `/search`

- **Types.** Recommended: `auto` (default), `lite`, `deep-lite`, `deep`. **Legacy since 2026-10-19:** `instant`, `fast`, `deep-reasoning`. `neural` and `keyword` are absent from the spec.
- **`lite` is strict.** Any parameter outside its allowlist gives 400, including `maxAgeHours`, `summary` and `outputSchema`. It drops uncached results when text or highlights are requested.
- **Request fields:** `query`, `numResults` (default 10, max 100, 1,000 on Enterprise, no pagination), `includeDomains`/`excludeDomains` (up to 1,200), published-date range, `userLocation`, `moderation`, `compliance`, `objective`, `userIdentifier`, `systemPrompt`, `outputSchema`, `stream`, `additionalQueries`, `decisions`, `contents{text, highlights, summary, extras, maxAgeHours, livecrawlTimeout, snapshotAsOf}`.
- **Response fields:** `requestId`, `results[]`, `costDollars`, `searchTime`, `output{content, grounding}`, `decisions`, `warnings[]` (for example `IGNORED_FIELD`), `notices[]` (for example `RESTRICTIONS_RELAXED`). `title` can be empty; `publishedDate` is an estimate.
- **Decisions** (up to 100 typed questions, probability answers) are documented at no extra charge.

### 2.3 `/contents`

- Options sit at the top level, not inside `contents`. Up to 100 URLs, up to 100 subpages.
- HTTP 200 does not mean every URL worked. `statuses[]` carries `id`, `status`, `source` (`cached` or `crawled`) and `error{tag, httpStatusCode}`.
- **Freshness rule, the most misread field in the API:**

| `maxAgeHours` | `/contents` | `/search` |
|---|---|---|
| omitted | cached copy of any age, live fetch if none | **cached only** |
| positive N | older pages refetched; **if the fetch fails, the old copy comes back anyway** | same |
| `0` | live, fetched within 60 seconds | same |
| `-1` | cache only | same |

### 2.4 `/answer`

`query`, `stream`, `text`, `model`, `systemPrompt`, `userLocation`, `outputSchema`, `userIdentifier`. Returns `answer`, `citations`, `costDollars`. No date or domain filters.

### 2.5 Agent

- Effort: `minimal`, `low`, `medium`, `high`, `xhigh` (fixed price) and `auto` (**default**), `ultra` (metered). Default caps are $5 for `auto` and $20 for `ultra`. There is no `max`.
- `budget.maxCostDollars` accepts $1 to $100. On fixed efforts it caps only contact enrichment.
- `status`: queued, running, completed, failed, cancelled. `stopReason` separately says why it ended, including `budget_reached`, `time_limit_reached` and `token_limit_reached`, so **`completed` does not by itself mean the schema was satisfied**.
- `output.grounding[]` holds per-field citations and confidence; `usage` and `costDollars` break down spend.

### 2.6 Monitors, webhooks, Snapshot

- Search monitors and URL monitors (1 to 100 URLs). Minimum interval one hour; start can slip 30 minutes. A new scheduled run cancels an overlapping one.
- Monitors are auto-disabled after 10 consecutive authentication failures.
- Webhooks: `Exa-Signature: t=,v1=` is HMAC-SHA256 over `<t>.<raw body>`; several `v1` values can appear. `Exa-Webhook-Format: monitor-event.v1` separates these from Websets events, which reuse event names. The receiver has 10 seconds; redirects count as failures and failures are retried.
- Snapshot (GA 2026-12-22): `snapshotAsOf`. Not on Starter (403 `SNAPSHOT_NOT_ON_PLAN`); last 8 months on Developer and Growth.

### 2.7 Deprecated and removed

| State | Items |
|---|---|
| Removed | `/research/*` (410), `highlightScores`, category `tweet` (400) |
| Deprecated | `/findSimilar`, `/context`, `includeText`, `excludeText`, `contents.context`, `livecrawl`, `subpages` on `/search`, `crawledBeforeDate`, `highlights.numSentences`, `resolvedSearchType` |
| Accepted but ignored | `useAutoprompt`, `highlightsPerUrl`, `startCrawlDate`, `endCrawlDate` |
| Legacy | `category`; types `instant`, `fast`, `deep-reasoning` |

### 2.8 Errors

| HTTP | Tags of note | Operator meaning |
|---|---|---|
| 401 | `INVALID_API_KEY` | Key wrong |
| 402 | `NO_MORE_CREDITS`, `API_KEY_BUDGET_EXCEEDED`, `TEAM_BUDGET_EXCEEDED`, `X402_PAYMENT_REQUIRED` | Four different fixes |
| 403 | `FEATURE_DISABLED`, `REGION_UNAVAILABLE`, `PROHIBITED_CONTENT`, `TEAM_BLOCKED` | Do not retry; `PROHIBITED_CONTENT` counts toward team warnings |
| 429 | `RATE_LIMIT_EXCEEDED`, `CONCURRENCY_LIMIT_REACHED` | QPS and concurrency differ |
| 503 | `SERVICE_OVERLOADED` | Not processed and not billed |

Body is `{requestId, error, tag}` and tags are open-ended. Restricted regions can get Cloudflare HTML instead. "Retry-After when present" is in the docs, but the OpenAPI spec never declares that header.

Sources: SPEC, DEP, CHG, ERR, URLMON, MONEV.

## 3. Cost data and the usage API

- *Fact:* `costDollars.total` is on Search, Contents and Answer responses and on Agent runs. The spec calls it an **estimate, not an invoice record**, and says some search types report only a total.
- *Fact:* the spec's monitor run schemas (`SearchMonitorRun`, Websets `MonitorRun`) list no cost field. exa-py 2.29.0 added `cost_dollars` to Webset searches ([changelog](https://github.com/exa-labs/exa-py/blob/master/CHANGELOG.md)).
- *Fact:* `GET /api-keys/{id}/usage` gives per-key `total_cost_usd` and `cost_breakdown[]` by price. Default 30 days, up to 180 back. **`group_by` has no effect on the response**, so a daily series needs one call per day.
- *Fact:* `GET /credits` gives the balance and expiring credits, up to 5 minutes behind.
- *Fact:* both need a **service key**, not an ordinary API key. We found no usage or balance endpoint for an ordinary key.
- **Secret exposure, a design constraint.** In the usage response, `api_key_id` **is the key's secret**. In `GET /api-keys`, **`id` is the secret** and `publicId` is the identifier. A capture recipe that saves either response raw writes live keys to disk. Redaction must happen before the file is written.

Sources: SPEC, KEYS, USAGE, CREDITS.

## 4. Plans, limits, price, terms

### 4.1 Rate limits (team-wide, shared by all keys)

| Endpoint | Starter | Developer | Growth |
|---|---|---|---|
| `/search`, `/answer`, `/chat/completions` | 10 QPS | 25 | 50 |
| Deep search types | 5 | 12 | 25 |
| `/contents` | 100 | 100 | 100 |
| `/agent/runs`, `/responses` | 5 (50 active runs) | 12 (50) | 25 (50) |
| `/websets/*` | 20 | 20 | 20 |

Buying $1,000 of credits in any 30-day window lifts a team to 50 QPS for 90 days. Starting an agent run counts as two requests. Source: BILL.

### 4.2 Price

| Item | Price |
|---|---|
| Search `lite`, `instant` / `auto`, `fast` / `deep-lite`, `deep` / `deep-reasoning` | $4 / $7 / $12 / $15 per 1,000, up to 10 results each |
| Results above 10; summaries | $1 per 1,000 each |
| Contents | $1 per 1,000 pages **per content type** |
| Answer; monitors | $5; $2 per 1,000 |
| Agent `minimal` / `low` / `medium` / `high` / `xhigh` | $0.012 / $0.025 / $0.10 / $0.50 / $1.00 per run |
| Agent metered | $0.10 per compute unit + $0.005 per search; email $0.02, phone $0.07 |

Plans: Starter (free), Developer (pay as you go), Growth ($1,000 a month or $10,000 a year), Enterprise. Auto-recharge with a blank or zero monthly maximum has **no cap**. Sources: PRICE, BILL.

### 4.3 Terms on storing and reusing results (not legal advice)

- *Fact:* TOS 4.2(a) bars downloading, copying, distributing, publishing, making derivative works from, or selling information obtained through the Services, except browser caching or as expressly permitted. 4.2(e) bars resale; 4.2(f) bars building a competing product from output; 4.2(j) bars automated extraction. A signed agreement or additional terms can override.
- *Inference:* read literally, this conflicts with ordinary API use. We found **no clause giving API customers explicit permission to store results, or for how long**. Counsel should settle it. A [Hacker News commenter](https://news.ycombinator.com/item?id=45382151) raised the same clause on 2025-09-26.
- *Fact:* TOS 1.2(c) grants Exa a perpetual, irrevocable licence to use input and output to improve its services.
- The PDF shows no effective date. Its file metadata says 2025-03-04.

### 4.4 Retention and compliance

- *Fact:* the privacy policy (last updated 2026-06-29) says query data is used to improve products, including training models, and tells users not to put personal information in queries.
- *Fact:* Zero Data Retention is on **Growth and Enterprise**, for Search, Contents, Agent and Answer. Websets are excluded. `userIdentifier` is kept even so. Agent runs last up to 10 minutes after they end.
- *Unconfirmed:* the default retention period without ZDR, and whether Monitors and Batch are covered.
- *Fact:* HIPAA mode is Enterprise after enablement; current type is `lite`; cached content only; no summaries.
- *Fact:* roles are Owner, Manager, Member, Viewer. On teams created before 2026-12-16, Members can view and copy key secrets.

Sources: TOS, https://exa.ai/privacy-policy, ZDR, TEAM.

### 4.5 Where Exa's own docs disagree

- The search quickstart says text plus highlights on `/search` cost nothing extra; the best-practices page says each view is billed separately.
- PRICE says no card is needed for Starter on one page and that one may be requested on the other.

## 5. Operator pain clusters

| Cluster | What goes wrong | Signal | Sources |
|---|---|---|---|
| Stale or empty content reported as success | A page that now 404s returned as success from cache; live crawls fail quietly; error tags outside the documented list | **Strong.** Two users on one issue, plus an independent measured probe; now acknowledged in the docs | [exa-py#281](https://github.com/exa-labs/exa-py/issues/281), [exa-js#219](https://github.com/exa-labs/exa-js/issues/219), [exa-freshness-probe](https://github.com/chazzaoui/exa-freshness-probe) |
| Wrong or ignored parameters | `num_results` silently became 10; null freshness forced live crawl; `extras.links` sent as a boolean gave 400s that mocked tests hid | **Strong.** Several repositories; Exa has since added response warnings | [mcp#506](https://github.com/exa-labs/exa-mcp-server/issues/506), [mcp#470](https://github.com/exa-labs/exa-mcp-server/issues/470), [mcp#477](https://github.com/exa-labs/exa-mcp-server/issues/477), [decafclaw#2773](https://github.com/lmorchard/decafclaw/issues/2773) |
| Keyless MCP throttling disguised as success | Throttle notice arrives as HTTP 200 text with no error flag, so clients treat it as page content or zero results | **Strong for keyless MCP.** Observed envelope quoted; two separate client projects | [hermes#146853](https://github.com/NousResearch/hermes-agent/issues/146853), [hermes#99500](https://github.com/NousResearch/hermes-agent/issues/99500), [cherry-studio#29701](https://github.com/CherryHQ/cherry-studio/issues/29701) |
| Spend counted wrongly by the integrator | Budgets count calls, though price varies by type, results and content; `costDollars` ignored; no usage API on a normal key | **Moderate, rising.** Several downstream projects; no thread about a surprise bill found | [speakertrail#261](https://github.com/timmrkz/speakertrail/issues/261), [OmniRoute#17397](https://github.com/cheaper-inference/OmniRoute/issues/17397), [anysearch-cli#34](https://github.com/Xxx91n/anysearch-cli/issues/34), [exa-py#134](https://github.com/exa-labs/exa-py/issues/134) |
| Non-JSON errors and 403 blocks | HTML pages break parsing; region and network blocks look like bad keys | **Moderate** | [exa-py#233](https://github.com/exa-labs/exa-py/issues/233), [exa-js#139](https://github.com/exa-labs/exa-js/issues/139), [mcp#446](https://github.com/exa-labs/exa-mcp-server/issues/446), [mcp#414](https://github.com/exa-labs/exa-mcp-server/issues/414) |
| Error misdiagnosis | A health check hit the wrong Websets URL, got 404, and told users valid keys were rejected | **Weak to moderate**, one clear case | [basalt#1280](https://github.com/JustYannicc/basalt/issues/1280) |
| MCP auth confusion | OAuth versus key; key placed in the URL | **Moderate** | [mcp#372](https://github.com/exa-labs/exa-mcp-server/issues/372), [mcp#378](https://github.com/exa-labs/exa-mcp-server/issues/378), [mcp#500](https://github.com/exa-labs/exa-mcp-server/issues/500), [mcp#334](https://github.com/exa-labs/exa-mcp-server/issues/334) |
| Timeouts and retries | No built-in retry on 429; long hangs | **Moderate** | [exa-py#128](https://github.com/exa-labs/exa-py/issues/128), [exa-js#158](https://github.com/exa-labs/exa-js/issues/158), [mcp#475](https://github.com/exa-labs/exa-mcp-server/issues/475) |
| Result quality and repeats | Empty-title results; no way to exclude known records | **Weak to moderate** | [exa-js#259](https://github.com/exa-labs/exa-js/issues/259), [exa-py#243](https://github.com/exa-labs/exa-py/issues/243) |
| SDK typing and packaging | Dependency vulnerability, missing types | Moderate, but not an operator job | [exa-js#248](https://github.com/exa-labs/exa-js/issues/248), [exa-py#208](https://github.com/exa-labs/exa-py/issues/208) |

**Counter-evidence to weigh.** The freshness probe (19 August 2026, six usable page pairs) found that `maxAgeHours` did not change price and that its author's planned client-side router was **not worth building**. Four of ten live crawls returned nothing, and those cost $0. This supports checking what came back, not adding a layer that chooses freshness. The sample is small.

**Hacker News** was mostly passing mentions, both favourable ([50139740](https://news.ycombinator.com/item?id=50139740)) and critical of page freshness ([49333690](https://news.ycombinator.com/item?id=49333690), written by someone selling a competing service).

## 6. What the current pack gets wrong

Paths are under `plugins/saas-packs/exa-pack/`. "Wrong" contradicts a current source; "stale" was overtaken by a change; "incomplete" omits something that matters.

| File and line | Says | Current source | Severity |
|---|---|---|---|
| `skills/exa-core-workflow-a/SKILL.md:29` | Omitting `maxAgeHours` uses cache with live fallback | True on `/contents` only. On `/search` it is cached only. Also omits that a failed refetch returns the old copy (SPEC) | **Wrong, high** |
| `skills/exa-known-pitfalls/SKILL.md:29`, `:64` | `x-api-key` is stale; replace it | Documented and current, sent by both SDKs, and the **only** scheme on the admin API (SPEC, AUTH). Following this can break admin code | **Wrong, high** |
| All 30 `SKILL.md:33` | Send the key "only as" Bearer | Either header works. Bearer is valid, "only" is not a contract | Wrong, low |
| `skills/exa-core-workflow-b/SKILL.md:29` | "`auto` and beta `max` are usage-metered" | Metered efforts are `auto` and `ultra`; no `max`. Omits the $5 and $20 default caps (PRICE, SPEC) | **Wrong, high** |
| `skills/exa-cost-tuning/SKILL.md:29` | Higher credit balance does not raise rate limits | Balance alone does not, but buying $1,000 in 30 days raises them for 90 days (BILL) | Misleading, medium |
| `skills/exa-rate-limits/SKILL.md:29`, `:64` | 10 QPS search and answer as the published default | Starter only; 25 and 50 on paid plans. Omits deep and Agent limits (BILL) | Stale, medium |
| `skills/exa-upgrade-migration/SKILL.md:29`, `README.md:104` | Current types include `fast`, `instant`, `deep-reasoning` | All three legacy since 2026-10-19; `lite` missing (DEP, SPEC) | Stale, **high in a migration skill** |
| `skills/exa-security-basics/SKILL.md:64` | HIPAA uses `instant` or `fast` | `lite` is current; the others still work as legacy | Stale, medium |
| `skills/exa-performance-tuning/SKILL.md:64` | Compare `fast` with `auto` | `fast` is legacy; use `lite` | Stale, low |
| `skills/exa-security-basics/SKILL.md:29`, `skills/exa-data-handling/SKILL.md:29` | ZDR is an enterprise control | Also on Growth (ZDR, PRICE) | Stale, medium |
| `skills/exa-webhooks-events/SKILL.md:29`, `:39` | Verify timestamp and HMAC | Also check `Exa-Webhook-Format` and accept several `v1` values (MONEV) | Incomplete, medium |
| `skills/exa-enterprise-rbac/SKILL.md:29`, `skills/exa-install-auth/SKILL.md:29` | Managed MCP auth needs Okta and Claude | ChatGPT or Claude can issue the assertion with **no Okta** (EMA) | Stale, medium |
| `skills/exa-enterprise-rbac/SKILL.md:29` | "Team admins invite members" | Roles are Owner, Manager, Member, Viewer; Owners and Managers invite (TEAM). Omits secret visibility on older teams | Wrong wording, medium |
| `skills/exa-policy-guardrails/SKILL.md:29` | Categories as a normal control | `category` is legacy | Stale, low |
| `skills/exa-migration-deep-dive/SKILL.md:29` | Exa publishes a Bing migration guide | The current [guide](https://exa.ai/docs/search/migrate-to-exa) covers other vendors; no Bing mention found there or in the docs index | Stale, low |

**Structural findings**

- All 30 skills share one 75-line template with word-for-word identical authentication, prerequisites and output sections. All 30 `references/official-docs.md` files are the same file.
- The pack has no scripts. Skills are allowed Read, Glob, Grep, Write and Edit only, so none can gather evidence itself.
- No mention of Snapshot, Decisions, `lite`, URL monitors, response `warnings`/`notices`, or the secret in the admin responses.
- All 20 links in the shared reference work, but 17 redirect to new addresses.
- The skills still grade A (for example 97 and 93 in `freshie/grades.csv`). **The grade did not catch any of these errors.**

**Checked and correct:** batch beta header by reference, HIPAA cache-only limit, separate 503 handling, webhook secret shown once, `neural` as legacy, per-URL status checks, 402 classes.

## 7. Live proof: free credit and cost

*Fact:* Starter gives $10 of credit a month (resets on the 1st, first team only) plus a one-time $10. Sources: PRICE, BILL.

| Call | List price |
|---|---|
| 1 `lite` search | $0.004 |
| 1 `auto` search | $0.007 |
| 1 `deep` search | $0.012 |
| 3 URLs on `/contents`, one content type | $0.003 |
| 1 answer | $0.005 |
| 1 `minimal` and 1 `low` agent run | $0.037 |
| **One pass** | **about $0.07** |

- *Estimate:* ten passes cost about $0.70, so **a $1 ceiling is enough**. No call has been made to check this.
- Never use the default Agent effort in a proof; `auto` can spend up to $5 a run. Set effort explicitly.
- Do not create a scheduled monitor without a recorded deletion step.
- **Starter cannot prove:** Snapshot, ZDR, HIPAA, Batch or EU. The admin API needs support to enable it first.

## 8. Competitive context (scoping only)

Exa publishes its own agent skills: `build-with-exa`, `exa-search`, `exa-contents`, `company-research`, `lead-generation` (SKILLS), plus a docs-hosted skill at https://exa.ai/docs/skill.md. They cover how to call the API and include a common-mistakes reference.

*Inference:* another "how to call Exa" skill would duplicate the vendor. From their file list the repository holds Markdown only, with no scripts; we did not read every file.

## 9. Candidate operator jobs

The evidence column is fact or report. **Everything else in this table is suggestion, not design.**

| # | Candidate job | Evidence it is needed | Why code rather than prose | Evidence it would read | Our view |
|---|---|---|---|---|---|
| 1 | Audit retrieved content: which URLs failed, came from cache, or came back empty | Strongest pain cluster; 2.3; documented silent fallback | Per-URL classification over many responses | Saved `/contents` responses and their requests | Strong; runs offline |
| 2 | Check requests in code or logs against the current contract | Second pain cluster; 2.7; our own pack failed this | Rule table: legacy, ignored, misplaced, rejected on `lite` | Source files, request JSON, `warnings[]` | Strong; no key needed |
| 3 | Reconcile and forecast spend | Integrators count calls; estimate differs from invoice; section 3 | Arithmetic, price table, redaction | Response logs; optional usage export | Strong; must show estimated and billed separately |
| 4 | Review keys, budgets, rotation and recurring resources | Uncapped auto-recharge; secrets in admin responses; monitors keep spending | Joins across keys, budgets, monitors, runs | Admin and listing GETs, redacted on capture | Moderate; little community pain found, and access is gated |
| 5 | Verify Agent results | `completed` can still mean budget reached; per-field grounding | Schema, stop reason and citation checks | Saved run JSON | Moderate; evidence is mostly documentation |
| 6 | Compare search types on a fixed query set | Legacy types need replacing; $4 to $12 spread | Repeatable metrics for cost, latency and overlap | Captured responses per type | Moderate; needs paid calls, and rankings vary |
| 7 | Triage errors from logs | 402 and 403 split into different fixes; disguised throttles | Tag table, HTML and fake-success detection | Redacted error logs | Good evidence, but may belong inside 1 or 2 |
| 8 | Verify webhook deliveries | Format header and multiple signatures | HMAC check on raw bytes | Captured headers and body | Weak pain signal; may belong inside 4 |

## 10. Open questions that need a live account

**Billing**

1. How far does `costDollars` differ from the usage API, and how long does usage lag?
2. Do text plus highlights on `/search` cost extra? (Exa's docs disagree.)
3. Are 4xx errors, failed URLs and partial agent runs billed? One community probe says failed crawls are free.
4. Are listing GETs free, and which is the safest credential probe?
5. Where does monitor run cost appear, if anywhere?

**Behaviour**

6. Is `Retry-After` really sent on 429?
7. Which `costDollars` sub-fields appear for `lite`, `deep` and Answer?
8. Does `/search` say whether content was cached or live?
9. Which crawl error tags appear beyond the documented list?
10. Does the disguised throttle still happen on keyless MCP, and does it affect keyed MCP?

**Access and policy**

11. Will Exa enable the admin API on Starter or Developer?
12. Do live admin responses really carry full secrets where the spec says so?
13. Does Starter ask for a card?
14. What is default retention, and does ZDR cover Monitors and Batch?
15. Do the terms allow storing results, and for how long? This is for Exa or counsel; an account will not answer it.
