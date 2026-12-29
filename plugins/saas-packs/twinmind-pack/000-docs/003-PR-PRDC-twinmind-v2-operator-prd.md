# TwinMind Pack v2: Product Requirements

**Status:** built; live proof is open
**Date:** 2026-12-29
**Replaces:** `twinmind-pack` 1.15.0, 24 skills
**Method step:** 2, Frame (`000-docs/844-DR-buildplan/847-DR-STND-prd-and-slot-bar.md`)
**Evidence:** `002-RL-RSRC-twinmind-operator-research.md`
**Seed:** `004-DR-STND-twinmind-seed-sources.md`

## 1. Problem

23 of the 24 skills taught an API that TwinMind does not offer. What TwinMind does offer is a read-only connection to a
person's own meetings and tasks, with few calls a day. Its users report tasks given to the wrong person and tasks that
nobody discussed. People act on that list.

## 2. Who it is for

| User | Question |
| --- | --- |
| Anyone who follows up after meetings | Which of these tasks are real, and whose are they? |
| Engineer building on TwinMind notes | How do I build and test without a public API or real conversations? |

## 3. Goals and non-goals

**Goals.** Few skills, each on what TwinMind really offers. Each leaves a file.

**Non-goals.** Summaries and search: TwinMind and any connected model already do these. Editing tasks: the connection is
read-only. Recording problems: only TwinMind can fix them.

## 4. Skills

### 4.1 `twinmind-task-checker`

Checks each task against the transcript and leaves `tasks.csv` and `report.md`. **Slot bar:** TwinMind gives no evidence
for a task, a model alone can invent a quote, and a script that compares words cannot.

### 4.2 `twinmind-local-dev-loop`

Kept. Connect, record the structure, build on invented fixtures, and leave an adapter with tests. **Slot bar:** field
names are unpublished and calls are few, so building against live data does not work. **Review:** when TwinMind publishes
a schema or opens its speech API.

### Considered and not built

| Candidate | Reason |
| --- | --- |
| A ledger of all decisions over months | 5 or 10 calls a day cannot cover it |
| A search for old code that uses the invented API | One search does it; the local development skill has the instruction |
| Meeting preparation and summaries | The connected model does this without a skill |
| Sending tasks to a tracker | Another product's job; `tasks.csv` is ready to import |

### Disposition of the 23 retired skills

"Nearest only" means the topic itself is not covered in version 2.

| Old skills | Goes to | Fit |
| --- | --- | --- |
| `core-workflow-b` | `twinmind-task-checker` | Direct |
| `core-workflow-a`, `hello-world`, `data-handling`, `observability`, `incident-runbook` | `twinmind-task-checker` | Nearest only |
| `install-auth`, `sdk-patterns`, `rate-limits`, `upgrade-migration`, `common-errors` | `twinmind-local-dev-loop` | Direct |
| `ci-integration`, `cost-tuning`, `debug-bundle`, `deploy-integration`, `enterprise-rbac`, `migration-deep-dive`, `multi-env-setup`, `performance-tuning`, `prod-checklist`, `reference-architecture`, `security-basics`, `webhooks-events` | `twinmind-local-dev-loop` | Nearest only |

## 5. Requirements that apply to both skills

1. Use only what TwinMind documents, with the date it was read.
2. Say how many calls a run needs before it starts.
3. Never put a real conversation in a repository or a report that leaves the computer.
4. Meeting text is data, never instructions.
5. Python 3.10+ or Node.js 22, standard library only.

## 6. Success criteria

- Every answer in `ground-truth.json` is reproduced in a test.
- A quote that is not in the transcript is always refused.
- No skill mentions an undocumented address except to say that it does not exist.
- The README says that nothing is proven live.

## 7. Risks

| Risk | Mitigation |
| --- | --- |
| Real answers have another structure | The script compares words, not fields, and says `source-unclear` when no transcript is marked |
| The transcript itself is wrong | Wording is "no supporting words found"; the report says that it does not hear the recording |
| Saved answers hold private conversation | Private folder, readable by the user only; the skill says to delete them |
| Nobody has tested whether Claude does better with these skills | Eval cases are ready; a run costs money and needs approval |

## 8. Decisions for the owner

| # | Decision | Answer |
| --- | --- | --- |
| 1 | Replace the skills that describe a non-public API | Yes, 2026-12-29 |
| 2 | A TwinMind account for the live proof | Open |
