# Operator pack templates

Fill-in templates for the pack-level records the skill build method requires. The method and its
rules live in [`000-docs/844-DR-buildplan/`](../../000-docs/844-DR-buildplan/845-DR-GUID-skill-build-method.md);
these files only give each record its shape.

| Template                             | Step                      | Filed as (in the pack's `000-docs/`, with `git add -f`) |
| ------------------------------------ | ------------------------- | ------------------------------------------------------- |
| [`research.md`](research.md)         | 1 Frame: research         | `NNN-RL-RSRC-<vendor>-operator-research.md`             |
| [`prd.md`](prd.md)                   | 2 Frame: PRD and slot bar | `NNN-PR-PRDC-<vendor>-v<major>-operator-prd.md`         |
| [`seed-sources.md`](seed-sources.md) | 3 Seed                    | `NNN-DR-REFF-<vendor>-seed-record.md`                   |

Per-skill documents (`docs/PRD.md`, `docs/ADR.md`, `docs/ONE-PAGER.md`) use
[`templates/skill-docs/`](../skill-docs/README.md), which the intake gate owns. They are not copied
here.

Replace every `<angle-bracket>` placeholder. Delete guidance lines that start with `>` once the
section is written. A section with nothing to say keeps its heading and says "None" with a one-line
reason.

## Skill section: Tests and evidence

Every operator `SKILL.md` carries this section just before `## Resources` (849, required contents;
850 says when to update it). Add the pack to `OPERATOR_PACKS` in
`tests/test_operator_skill_evidence_sections.py`, which fails when a link breaks or a count drifts.
Links outside the skill folder use full `blob/main` URLs, so they still work in installed and
mirrored copies. Keep every line under the validator's 500-character recommendation (break a
long bullet after a semicolon onto a two-space continuation line), and keep the skill body within the
rubric's 150-line target.

```markdown
## Tests and evidence

- **Offline tests:** [`test_<pack>_<skill>.py`](https://github.com/jeremylongshore/tons-of-skills-marketplace/blob/main/tests/test_<pack>_<skill>.py) (<N> tests, <what they cover>). No network or key. Expected answers: [`fixtures/ground_truth.json`](fixtures/ground_truth.json).
- **Eval spec:** [`eval-spec.yaml`](eval-spec.yaml), <N> cases (<N> should trigger, <N> should not). No recorded run.
- **Live proof:** <date>, <account type>: <what ran live> ([record <NNN>](<blob/main URL of the pack's 000-docs record>)). Or: not proven live, and why.
- **Behavioural evals:** none recorded. Runs are stored in Freshie `forge_proofs` ([DoltHub `jeremylongshore/freshie-inventory`](https://www.dolthub.com/repositories/jeremylongshore/freshie-inventory)); method: Intent Eval Platform lab doc 136, the operator skill evaluation profile.
```
