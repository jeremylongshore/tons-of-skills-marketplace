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
