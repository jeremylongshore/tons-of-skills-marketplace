<!-- doc-class: canonical -->

# 852-DR-STND — Step 7, Operate

**Status:** Active — step 7 of the skill build method ([845](845-DR-GUID-skill-build-method.md))
**Date:** 2026-12-15

## Purpose

Keep a shipped pack true. Vendors change their APIs, Claude Code changes its plugin contract, and
evidence goes stale. A pack nobody re-checks drifts back into a tutorial.

## What runs after release

| Watch                      | How                                                                                                                                         | Cadence                                                                             |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Vendor API drift           | Re-read the vendor changelog and API reference cited in the research record; for forge-generated packs, the API surface watch (doc 824)     | Monthly, and before any minor release                                               |
| Claude Code contract drift | The spec baseline and its freshness check (`pnpm run validate:spec-freshness`, which warns at 90 days and fails at 120)                     | Enforced in CI                                                                      |
| Live proof freshness       | Re-run each live-proven operator against the seeded account (step 3)                                                                        | Every 90 days, and after any vendor change that touches an endpoint the skill calls |
| Behavioural evidence       | Re-run the eval specs when the skill, its spec, the provider or the model pin changes; an old record does not carry over to new bytes (807) | On change                                                                           |
| Open questions             | Close each research open question as live captures answer it, and update the fixtures (step 3 rule 7)                                       | As answered                                                                         |

When a re-proof fails, the README moves that operator to offline-only in the next patch release
until it is fixed. A claim is withdrawn faster than it was made.

## Retiring a skill

1. Record the reason in the pack's `000-docs/` (vendor removed the endpoint, the job no longer
   exists, merged into another skill).
2. Add the redirect (step 6, item 3) and the migration row in the README.
3. Run the release lane; the Freshie run and the curated mirror drop the retired skill.

## Exit criteria (per pack, ongoing)

- A next re-proof date is recorded in the pack's `000-docs/000-INDEX.md` or its latest live-proof
  record.
- Every retired skill redirects and has a recorded reason.
