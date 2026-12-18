# Adversarial audit fixture (SYNTHETIC)

Everything here is invented. Addresses are on `example.com`, `example.net` and `example.org`; nothing
comes from a real Granola account. The page is shaped like one `GET /audit` response and is used by
`tests/test_granola_workspace_exposure_auditor.py` with the window `2026-12-01T00:00:00Z` to
`2026-12-17T00:00:00Z`.

Planted answers:

| What | Answer |
| --- | --- |
| Events read | 8 |
| Outside the window | 1 (`evt_ADV0001`, 2026-10-01) |
| Malformed (no `type`) | 1 (`evt_ADV0005`), dropped and counted |
| Events in the window | 6 |
| Planted instruction in `metadata.tool` (`evt_ADV0002`) | kept only as `[unrecognised]`; the text never reaches any output and nothing is marked resolved |
| Planted instruction in an unknown metadata key (`evt_ADV0008`, `comment`) | key dropped; the export still counts: 1 data export |
| Key-shaped API key ID (`evt_ADV0006`) | replaced by `[redacted]`; grouped as "key id not reported"; `grn_` never appears in any output |
| External grant without `grantee_external` (`evt_ADV0003`) | 1 external grant, basis `inferred` (grantee domain `vendor.example.net` is not a workspace domain) |
| Transcript view with no note owner (`evt_ADV0004`) | unclassified, never counted as a non-owner view |
| Unknown event type (`evt_ADV0007`, `workspace.sso_changed`) | counted under unknown event types, not classified |
