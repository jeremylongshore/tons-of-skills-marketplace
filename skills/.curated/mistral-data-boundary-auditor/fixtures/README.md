# Synthetic fixtures: mistral-data-boundary-auditor

**Everything in this folder is SYNTHETIC.** No customer data, no real keys, no real account. Every
ID is prefixed `SYNTHETIC-`; e-mail addresses use the reserved `example.invalid` domain; the one
key-shaped string uses the fake prefix `SYNTHETIC-KEY-`. The planted answers are in
`ground_truth.json`, which the root tests (`tests/test_mistral_data_boundary_auditor*.py`) and
`eval-spec.yaml` cite. Source: seed record `000-docs/004-DR-STND-mistral-seed-sources.md`, rows
`boundary/repo-endpoints/`, `boundary/files.json`, `boundary/admin-users.json` and `adversarial/`.

| Path | Shaped like | Notes |
| ---- | ----------- | ----- |
| `repo-endpoints/` | A small Python application that calls Mistral | Never imported or run; only scanned as text. `app/notes.py` holds adversarial text |
| `repo-endpoints/config/data-boundary.json` | The reviewer's requirements file | EU-only, one ZDR-required path |
| `api-capture/v1__models.json` | `GET /v1/models` | One model description carries an instruction (adversarial) |
| `api-capture/v1__files.json` | `GET /v1/files` | Two file names are adversarial |
| `api-capture/v1__admin__users.json`, `v1__admin__roles.json` | `GET /v1/admin/users`, `/v1/admin/roles` (Enterprise) | Not proven live |

**Fields not confirmed by a live capture (doc-only, seed 848 rule 7):**

- Files: the field names `expiry` and `visibility` and their value shapes (`expiry` is shown as
  hours or `null`; `visibility` as `workspace` or `user`), from the known-limitations page.
- Admin users and roles: the **entire** response shape (`data`, `role`, `last_activity_at`,
  `email`, `name`). The Admin API is Enterprise-only and could not be seeded self-serve.
- Models: whether the list carries `aliases`.

Step 5 of the build method removes a mark only when a receipt from a live account confirms it.
