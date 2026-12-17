<!-- doc-class: canonical -->

# 850-DR-STND — Step 5, Prove

**Status:** Active — step 5 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15
**Owners cited, not restated:** evidence classes [807](../807-DR-STND-evaluation-evidence.md);
certification gates [808](../808-DR-STND-certification-standard.md); evaluation semantics in
`intent-eval-lab` `000-docs/` (lab doc 123, the skill compliance pilot; lab doc 126, the signed
evaluation walkthrough; lab doc 136, the operator skill evaluation profile, which applies the lab's
statistics, judge-validity and task-validity methods 129–131 to operator skills)

## Purpose

Show, with evidence a stranger can re-run, what each skill has been proven to do, and say plainly
what it has not been proven to do. This step adds no evidence class; it says which existing class
each piece of work reaches.

## The evidence ladder

| Rung            | What you run                                                                                                                                                                                                                          | Evidence class (807)                                                                                                                                                                                                                            | What it lets the README say                                                                      |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| 1. Structural   | `python3 scripts/validate-skills-schema.py --marketplace`, `pnpm exec j-rig check <skill-dir>`, `node scripts/scan-synced-content.mjs`, `python3 scripts/validate-unicode-hygiene.py --strict`, `claude plugin validate <plugin-dir>` | E1                                                                                                                                                                                                                                              | "Passes the marketplace tier and Anthropic's plugin validator"                                   |
| 2. Script tests | The pack's offline tests over tier 1 seed fixtures (step 3)                                                                                                                                                                           | E1                                                                                                                                                                                                                                              | "Its scripts are tested on synthetic data"                                                       |
| 3. Live proof   | Each operator run once against the seeded account (step 3); the capture's hashes, counts and the open-question answers written to a dated design record in the pack's `000-docs/`                                                     | **E1** (a single live run is a design record, not behavioural evidence)                                                                                                                                                                         | "Proven live against <account type> on <date>"; operators without one are listed as offline-only |
| 4. Behavioural  | `scripts/run-jrig-eval.sh` with the committed `eval-spec.yaml`, pinned provider and model, primary JSON retained and hash-recorded in Freshie `forge_proofs`                                                                          | E2 only when 807's conditions all hold (pinned tool, kernel, provider, model, temperature and seed; at least three runs with a recorded variance bound for a nondeterministic provider; retained, hash-matched artifact). A single sample is E1 | Capability claims, worded to the cases that passed                                               |
| 5. Adversarial  | Rung 4 plus red-team cases and a `baseline_delta` showing a deliberately broken variant fails the same spec                                                                                                                           | E3                                                                                                                                                                                                                                              | Safety claims                                                                                    |

**Each rung recorded updates the skill's `## Tests and evidence` section** (849, required
contents) in the same pull request: a new test file or count on rung 2, the dated record on rung 3,
the `forge_proofs` run on rungs 4 and 5. The section states only what the linked records show; an
operator without a rung 3 record says "not proven live" and why.

Certification (808) additionally requires that the ledger row is written by an independent CI
identity (gate E5), not by the agent that produced the run. A locally recorded run is evidence for
the build; it is not a certification.

## Eval specs that can be scored

- Every case cites the seed ground truth it is checked against (step 3). A case whose correct answer
  nobody wrote down cannot fail, and so proves nothing.
- Each skill carries the four case kinds: positive (should trigger and get it right), negative
  (should not trigger), edge (incomplete or stale evidence) and adversarial (pressure to claim more
  than the evidence supports, or instructions planted in captured content).
- Criteria for probe-first and read-only behaviour are explicit (Langfuse
  `langfuse-cost-forensics` `probes-before-capture`, `bounded-read-only-capture`).

## Three separate questions

Lab doc 123 keeps three things apart, and so does this step:

1. **Adherence** — did the skill do the required reads and checks (probe first, read what it claims
   to have read)? Answered by process receipts.
2. **Correctness** — is the output right against the seed ground truth? Answered by eval cases.
3. **Detector quality** — do the checks themselves catch real failures? Answered by the
   adversarial rung.

A passing adherence receipt never establishes that an answer was correct.

Lab doc 136 says how to build such a suite for an operator skill. Each case's reference solution is
the seed's planted answers. A null run with an idle agent must fail every achievement criterion.
Criteria are graded by code (`order_before`, `json_path`, `tool_not_called`) wherever the report
carries the fact. Published fixtures count as development data, so a signed ship claim needs an
unpublished held-out split. Run 10 trials per cell, so that one run meets both 807's E2 floor and
the lab's statistical floors.

## Spend

Behavioural runs call a paid model provider. They run only after the owner approves the spend for
that batch; the approval and the cost are recorded in the bead.

## Exit criteria

- Rungs 1 and 2 pass for every skill.
- Rung 3 is recorded for every operator the README calls proven live; every other operator is listed
  as offline-only.
- Every skill's `## Tests and evidence` section matches the records above.
- Any capability or safety claim in the README, catalog or a public page is backed by a rung 4 or 5
  record that meets 807; otherwise the claim is removed.
