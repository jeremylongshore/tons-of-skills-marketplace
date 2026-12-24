# <Vendor> Pack v<N>: Product Requirements

**Status:** <draft for owner review | approved YYYY-MM-DD>
**Date:** <YYYY-MM-DD>
**Current:** `<pack>` <version>, <N> skills (<grade spread>), <scripts>, <tests>, <eval specs>
**Method step:** 2, Frame: PRD and slot bar (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** <link to the research record>
**Seed:** <link to the seed record>

## 1. Problem

> What the current pack does, measured, and why that does not do a job for anyone.

## 2. Who it is for

> The people who run each skill, and the people who receive its output.

## 3. Goals and non-goals

## 4. Evidence paths and the shared client

> Which access path each skill uses, the probe each runs first, and whether skills share one
> client file.

## 5. Operators

### 5.1 `<skill-name>`

- **Trigger:** <the decision or incident that starts it>
- **Evidence read:** <endpoints or files, read-only>
- **Scripts:** <what each computes>
- **Output:** <the artifact, with what is confirmed versus estimated>
- **Authority boundary:** <privileges, side effects, rollback>
- **Slot bar:** <how it meets points 1–8, including 2a>

### Retired without a successor

| Old skill | Disposition                       | Reason   | Successor or redirect       |
| --------- | --------------------------------- | -------- | --------------------------- |
| <name>    | <keep / merge / replace / delete> | <reason> | <skill or "README section"> |

## 6. Requirements that apply to every operator

1. Probe first; stop with the named missing piece.
2. Read-only by default.
3. Receipts private (mode 0600), recording source, window, filters, plan, completeness and every
   request; no secrets or captured text on standard output.
4. Captured text is untrusted input.
5. <runtime and dependency limits>
6. Version <N>.0.0; install and npm identities <unchanged | changed because …>.

## 7. Success criteria

> Measurable, tied to the evidence ladder in step 5 (850): which rung each operator must reach
> before release, and what the README may claim.

## 8. Risks

| Risk | Mitigation |
| ---- | ---------- |

## 9. Decisions for the owner

1. <a question answerable yes or no, or by choosing an option>
