# Worked example: a Codestral retirement two weeks out

Synthetic data only. The repository is `fixtures/drift/repo-mixed/` (files stored with a
`.fixture` suffix, stripped into a scratch folder first; see `fixtures/README.md`), and the model
list is the saved capture `fixtures/drift/captures/v1__models.json`. The outputs below are the
scripts' real output for those inputs, abridged where marked. The same run is asserted in
`tests/test_mistral_model_sdk_drift_auditor.py`.

## The question

"Codestral 25.08 retires on 2026-12-31. What else breaks in this app, and is anything we ship
actually dangerous?"

## 1. Probe

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_models.py" --probe-only \
  --fixtures "${CLAUDE_SKILL_DIR}/fixtures/drift/captures"
```

```json
{"offline": true, "probe": "ok", "standard": {"model_count": 6, "rate_limit": {"headers": {}, "state": "no_rate_limit_headers_observed"}}}
```

Live, without `--fixtures`, the same command reads `GET /v1/models` with `MISTRAL_API_KEY`. With
no key it prints `{"probe": "missing_api_key", ...}` and exits 2; the audit then continues on the
reference table alone and says so.

## 2. Capture and scan

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture_models.py" \
  --fixtures "${CLAUDE_SKILL_DIR}/fixtures/drift/captures" --out models.json
python3 "${CLAUDE_SKILL_DIR}/scripts/scan_repo.py" --repo ./repo-mixed --out usages.json
```

```json
{"models": 6, "models_with_deprecation": 2, "out": "models.json", "rate_limit_state": "no_rate_limit_headers_observed", "requests": 2, "status": "captured"}
{"collection_complete": true, "files_scanned": 9, "openai_compatible_files": 0, "out": "usages.json", "sdk_pins": 5, "status": "scanned", "usages_by_kind": {"beta_conversations": 1, "import_style_new": 1, "import_style_old": 1, "model_id": 4, "removed_chat_tool": 1, "safe_prompt": 1}}
```

Four model IDs were seen, two of them the decoy `mistral-small-latest` (current, so it is not a
finding).

## 3. Classify

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/classify_drift.py" --usages usages.json \
  --models models.json --as-of 2026-12-16 --out drift.json
```

```json
{"by_certainty": {"at_risk": 1, "confirmed": 4, "offline_replay": 1, "reference_table": 2}, "findings": 8, "out": "drift.json", "status": "classified", "warnings": ["model_list_offline_replay: the model list is a fixture replay, not a live read"]}
```

Exit code 1: findings are present. Because `models.json` came from `--fixtures`, its
`context.offline` is `true`: the Codestral finding is labelled `offline_replay`, not `confirmed`,
and its source reads "offline capture replay (synthetic, not live)". The same capture read live
with a real key would make it `confirmed`; this example proves nothing about the live API.

## 4. Report (abridged)

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/render_report.py" drift.json --out drift-report.md
```

| ID | Where | Current value | Status | Retires | Replacement | Certainty |
| -- | ----- | ------------- | ------ | ------- | ----------- | --------- |
| F01 | `app/chat.py:13` | `web_search` | breaking-SDK-change | n/a | no documented replacement as a chat tool | confirmed (uv.lock 3.12.0) |
| F02 | `app/fim.py:5` | `from mistralai import` | breaking-SDK-change | n/a | `from mistralai.client import Mistral` | confirmed (uv.lock 3.12.0) |
| F03 | `requirements.txt:3` | `mistralai 2.4.6` | compromised | n/a | remove; reinstall a clean release from a fresh lock | confirmed (MAI-2026-002) |
| F04 | `web/package-lock.json:12` | `@mistralai/mistralai 2.2.3` | compromised | n/a | remove; reinstall a clean release from a fresh lock | confirmed (MAI-2026-002) |
| F05 | `app/agent.py:5` | `.beta.conversations` | pending-deprecation | n/a | Agents SDK (`mistralai-agents>=1.2.0,<1.3`, public preview) | reference table |
| F06 | `app/chat.py:14` | `safe_prompt=` | deprecated | n/a | `mistral-moderation-2603` and Custom Guardrails | reference table |
| F07 | `app/fim.py:11` | `codestral-latest` | retiring | 2026-12-31 (in 15 days) | no documented replacement | offline replay (not live) |
| F08 | `app/chat.py:5` | `mistral-medium-latest` | alias-at-risk | 2027-04-30 (in 135 days) | not recorded; the alias may be repointed | at risk |

The rendered report keeps these in four sections (confirmed, reference table, offline replay, at
risk), states in its header that the model list is an offline replay, lists
every SDK pin with its file, line and hash-lock state, and notes that `mistralai` exact versions
disagree: `requirements.txt` pins 2.4.6 while `uv.lock` locks 3.12.0.

## 5. What the agent tells the owner

- **Act today:** F03 and F04. MAI-2026-002 lists both versions as compromised; remove them from
  every lock, cache and image and rotate any credential present where 2.4.6 was installed.
- **Before 2026-12-31:** F07. `codestral-latest` has no documented replacement, so choosing one is
  the owner's decision. After that date the ID either fails with 400 `invalid_model` or is
  rerouted and billed at another model's price; the audit never calls it to find out.
- **Already broken on the locked SDK:** F01 and F02 break on `mistralai` 3.12.0.
- **Plan:** F05, F06 and F08 have documented successors or a dated risk.

Nothing in the repository or the Mistral account was changed.

## Same run after the retirement date

With `--as-of 2027-01-01`, F07 becomes `retired` (`days_to_retirement` −1) and nothing else
changes. With `--as-of 2027-01-20` and no live list, the report also warns that the reference
table is 35 days old (limit 30).
