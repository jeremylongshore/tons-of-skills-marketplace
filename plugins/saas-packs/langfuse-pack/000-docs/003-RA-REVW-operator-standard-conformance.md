# Langfuse Pack Against the Operator Skill Standard

**Date:** 2026-12-15 · **Standard:** `000-docs/843-DR-STND-operator-skill-standard.md` · **Versions:** 2.0.0 → 2.1.0

## Finding

2.0.0 graded A (92 to 94) and passed every automated gate, yet failed rule 2a on all five operators:
each analysed a hand-built receipt and never showed how to get the evidence. Nobody could run it
against a real Langfuse project without reverse-engineering the receipt format.

## What 2.1.0 changes, per rule

| Rule | 2.0.0 | 2.1.0 |
| --- | --- | --- |
| 1 Distinct trigger | met | unchanged |
| 2 Reads live or supplied evidence | supplied only | live capture plus supplied |
| 2a Shows how to get the evidence | **no** | probe first (`GET /api/public/projects`) with named errors; one capture command per operator |
| 3 Tested deterministic scripts | analyzers tested | plus capture scripts and the shared client, offline fake-transport tests |
| 4 Facts separate from estimates | met | unchanged; captures record collection times and completeness |
| 5 Privileges, side effects, rollback | stated repeatedly | stated once; GET-only enforced in code |
| 6 Reviewable artifact with worked example | no worked example | `references/worked-example.md` per operator, real script output on synthetic data |
| 7 Primary-source references | met | refreshed against Langfuse docs read 2026-12-15 (v1 reads removed 2026-11-16; SDK Python v5, JS v6) |
| 8 Positive, negative, edge, adversarial evals | partial | capture-step cases added to each `eval-spec.yaml` |

## Not proven

- No capture has run against a live Langfuse project. Field-group contents (`core` carrying
  `projectId`, `endTime`, `parentObservationId`), the final-page cursor shape, `retentionDays` on the
  projects response and the scope of `v3/scores?experimentId=` are taken from the docs and fail
  safe if wrong (the analyzers reject or withhold rather than pass). Each operator's ADR lists them.
- Behavioural (j-rig) evaluation has not been run; the evidence is deterministic tests only (E1).
