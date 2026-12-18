# Worked example: workspace exposure audit on synthetic fixtures

Every input is **synthetic** (`plugins/saas-packs/granola-pack/fixtures/audit/` and
`fixtures/settings/`; planted answers in `fixtures/GROUND-TRUTH.md` § 3 and § 4). The run uses
offline replay (`--fixtures`), so no key is needed and nothing touches the network. Commands run from
the pack root, `plugins/saas-packs/granola-pack/`, on 2026-12-18; outputs below are pasted as printed.
`S=skills/granola-workspace-exposure-auditor/scripts`.

## Step 1: Probe

```bash
python3 $S/capture_exposure.py --probe-only --fixtures fixtures/audit
```

```json
{"analytics_state": "fixture-missing", "audit_state": "ok", "enterprise_key_present": false, "key_present": false, "key_type": "enterprise-admin (cannot read notes)", "missing": [{"missing": "analytics.json", "scope": "analytics", "state": "fixture-missing"}], "offline": true, "plan": "enterprise (the Audit API answered)", "status": "probe-ok"}
```

Exit 0. The fixtures hold no Analytics capture (its path is unconfirmed), so analytics is a gap.

The same probe against a folder whose `audit.json` is the shared `errors/notes__err-403.json`
envelope (a notes key that cannot read audit):

```json
{"analytics_state": "not-requested", "audit_state": "forbidden", "enterprise_key_present": false, "http_status": 403, "key_present": false, "key_type": "none-answered", "missing": [{"missing": "GRANOLA_ENTERPRISE_API_KEY is not set: a notes key (GRANOLA_API_KEY) alone cannot read the Audit API. An Enterprise admin creates an Audit key and you set it in GRANOLA_ENTERPRISE_API_KEY", "scope": "audit", "state": "enterprise-key-absent"}, {"missing": "needs an Enterprise plan and its own key type (Audit, Analytics or Legal Holds) in GRANOLA_ENTERPRISE_API_KEY; notes keys cannot read it", "scope": "audit", "state": "forbidden"}], "offline": true, "plan": "unknown (no Enterprise read answered)", "status": "probe-failed"}
```

Exit 2, and the capture would write no receipt.

## Step 2: Capture

```bash
python3 $S/capture_exposure.py --fixtures fixtures/audit \
  --window-start 2026-11-17T00:00:00Z --window-end 2026-12-17T00:00:00Z \
  --settings fixtures/settings/settings-checklist.json --policy fixtures/settings/policy.json \
  --out "$T/receipt.json"
```

```json
{"collection_complete": true, "events_in_window": 37, "gaps": ["analytics_not_read"], "receipt": "receipt.json", "source": "api", "status": "captured", "window": {"bounds": "[start, end)", "end": "2026-12-17T00:00:00Z", "start": "2026-11-17T00:00:00Z"}}
```

Two audit pages were read (`audit.json`, then `audit@cursor=a2.json`). The receipt is mode 0600.

## Step 3: Analyse

```bash
python3 $S/exposure_findings.py "$T/receipt.json"   # exit 1: findings
```

Selected keys of the output:

```json
{"gaps": ["analytics_not_read"], "noise": {"internal_access_grant": 2, "transcript_view_by_owner": 3}, "risk_groups": {"high": ["external_access_grant", "notes_transfer_out", "data_export"], "medium": ["transcript_view_non_owner", "failed_login"], "review": ["api_key_use", "mcp_use"]}, "totals": {"api_key_use_events": 8, "api_keys_used": 2, "data_exports": 1, "external_access_grants": 1, "failed_logins": 3, "mcp_actors": 2, "mcp_use_events": 4, "notes_transfer_out": 1, "transcript_views_by_non_owners": 2}}
```

```bash
python3 $S/settings_drift.py "$T/receipt.json"      # exit 1: differences
```

Summarised from the output:

```json
{"settings_recorded": 8, "matching": 6, "differences": [["apps_and_connectors", "workspace", "disabled", "enabled"], ["heads_up", "team:Sales", "on", "off"]]}
```

Offboarding view for one member:

```bash
python3 $S/exposure_findings.py "$T/receipt.json" --subject usr_SYNmarlowe   # exit 1
```

```json
{"api_key_use_events": 2, "api_keys_used": 1, "data_exports": 1, "external_access_grants": 0, "failed_logins": 0, "mcp_actors": 0, "mcp_use_events": 0, "notes_transfer_out": 1, "transcript_views_by_non_owners": 0}
```

## Step 4: Report

```bash
python3 $S/render_report.py "$T/receipt.json" --out "$T/report.md"   # exit 1
```

Excerpt of `report.md` (mode 0600). The recoverable-from time is one year before the capture's own
clock, so it differs from run to run:

```markdown
- Audit window: Granola's Audit API serves the last year only and never backfills; history before 2025-12-18T19:19:56Z cannot be recovered.
- Workspace domains: example.com (inferred (domains of audit actors, who are workspace members)).

### External access grants (high)

| Event ID | collected_at | Actor | Detail | Basis |
| --- | --- | --- | --- | --- |
| evt_SYN0023 | 2026-12-04T18:20:00Z | alder.quince@example.com | note not_SYN06hollin to casey.ward@contractor.example.org (view) | stated (grantee_external in the event) |

### Notes transferred out (`notes.transfer_out`) (high)

| Event ID | collected_at | Actor | Detail | Basis |
| --- | --- | --- | --- | --- |
| evt_SYN0031 | 2026-12-10T16:40:00Z | marlowe.tesh@example.com | 23 notes to marlowe.tesh@personal.example.org; 30.4 h after export evt_SYN0029 (inferred (same actor, within 72 hours)) | stated |

### Transcript views by someone other than the note's owner (medium)

| Event ID | collected_at | Actor | Detail | Basis |
| --- | --- | --- | --- | --- |
| evt_SYN0018 | 2026-12-02T12:00:00Z | sorrel.vandt@example.com | note not_SYN03tessellate, owner alder.quince@example.com | stated (actor and note owner in the event) |
| evt_SYN0021 | 2026-12-03T13:10:00Z | tamsin.rookwood@example.com | note not_SYN04scoping, owner alder.quince@example.com | stated (actor and note owner in the event) |

### MCP use, by actor (MCP is OAuth: there is no key) (review)

| actor | Events | First | Last | tools | Event IDs |
| --- | --- | --- | --- | --- | --- |
| alder.quince@example.com | 3 | 2026-11-30T09:15:00Z | 2026-12-11T09:00:00Z | get_meeting_transcript, get_meetings, search_meetings | evt_SYN0013, evt_SYN0014, evt_SYN0032 |
| odalys.brennick@example.com | 1 | 2026-12-07T09:00:00Z | 2026-12-07T09:00:00Z | list_meetings | evt_SYN0025 |

| Setting | Scope | Policy | Recorded | Screenshot |
| --- | --- | --- | --- | --- |
| apps_and_connectors | workspace | disabled | enabled | screenshots/apps-and-connectors.png |
| heads_up | team:Sales | on | off | screenshots/heads-up-sales.png |

- `metadata.grantee_external`: 1 of 3
- Analytics: not read (fixture-missing).
- `analytics_not_read`: Analytics API not read (its path is unconfirmed, or the key or plan does not include it).
```

Every number matches `fixtures/ground-truth.json` (`audit`, `settings`) with no difference.
