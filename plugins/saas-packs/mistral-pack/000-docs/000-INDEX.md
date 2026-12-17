# Mistral Pack Design Records

This directory records the evidence and decisions behind the Mistral v2 rebuild, following the
skill build method in `000-docs/844-DR-buildplan/`. The public README explains how to use the pack;
these documents explain why the portfolio is shaped this way. Nested pack `000-docs/` folders are
gitignored by the root policy: add each record with `git add -f`.

| Document | Method step | Purpose |
| --- | --- | --- |
| [000-INDEX.md](000-INDEX.md) | n/a | This index |
| [002-RL-RSRC-mistral-operator-research.md](002-RL-RSRC-mistral-operator-research.md) | 1 Frame: research | Dated primary-source research: access paths, surface, documented error codes (with issue-only codes kept apart), plans and ZDR, pain clusters, MAI-2026-002 affected versions, 14 open questions |
| [003-PR-PRDC-mistral-v2-operator-prd.md](003-PR-PRDC-mistral-v2-operator-prd.md) | 2 Frame: PRD and slot bar | Five proposed operators, slot-bar scoring (spend forensics rule 2a Partial), disposition and redirect target for all 24 current skills, open-question dispositions, owner decisions |
| [004-DR-STND-mistral-seed-sources.md](004-DR-STND-mistral-seed-sources.md) | 3 Seed | Synthetic fixtures with ground truth, cited public sources, proposed seeded live account |
| [005-RA-REPT-mistral-live-proof-2026-12-17.md](005-RA-REPT-mistral-live-proof-2026-12-17.md) | 5 Prove: live proof | One live run of all five operators on an unseeded prepaid account: commands, receipt hashes, results, correct refusals, open question 3 answered, what stays unproven |

Number 001 is reserved for the pack licence record (`001-BL-LICN-license.txt`), which is not yet in
this directory.
