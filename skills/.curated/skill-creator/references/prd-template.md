<!-- Generated from templates/skill-docs/PRD.md; edit that source, then run scripts/sync-skill-doc-templates.mjs. -->

# PRD: <skill-or-plugin-name>

**Document ID / template revision:** <project document ID> / operator extension 1.0
**Author:** <your name>
**Date:** <YYYY-MM-DD>
**Status:** Draft | Active
**Owner / reviewers:** <decision owner; assigned reviewers or unassigned>
**Classification / sources / assumptions / unknowns:** <classification; source register; assumptions; gaps>
**Related records / review / supersedes:** <PRD/ADR/eval links; next review date; prior record or none>

_Start with the five core sections below. A micro-skill can keep every section to a sentence or two —
the bar is honesty, not length. Delete the italic instruction lines when you fill this in._

## Problem

_What hurts, for whom, and how you know. Cite evidence where you have it — an issue link,
a benchmark, your own scar tissue._

<Describe the problem: who hits it, when, and what it costs them today.>

## Target users

_Who reaches for this. 2–4 rows is plenty._

| User        | Context                           | Primary need                     |
| ----------- | --------------------------------- | -------------------------------- |
| <user type> | <when/where they hit the problem> | <what they need from this skill> |
| <user type> | <context>                         | <need>                           |

## Success criteria

_2–4 measurable statements. "Works well" is not measurable; "resolves X without manual
edits across the three README examples" is._

1. <Measurable outcome 1>
2. <Measurable outcome 2>
3. <Measurable outcome 3 (optional)>

## Functional requirements

_The top 3–5 things it must do, numbered FR-1… One line each._

- **FR-1:** <requirement>
- **FR-2:** <requirement>
- **FR-3:** <requirement>

## Out of scope

_What this deliberately does NOT do. Saves reviewers guessing and saves you scope creep._

- <Non-goal 1>
- <Non-goal 2>

## Operator / forge extension (when applicable)

_Use this extension for Intent Solutions operator/forge packs. Keep the core
sections above. Remove this extension for a micro-skill that does not need it.
Add one row per user story and functional requirement; several rows may share
one pain or criterion. Keep the actual identifiers from the source catalog and
`eval-spec.yaml`. A planned criterion is not an executed evaluation._

| Story / requirement ID | Pain ID and source / evidence state                            | Required result / acceptance                                | Eval criterion / fixture or manual check                | Owner / priority / status                           |
| ---------------------- | -------------------------------------------------------------- | ----------------------------------------------------------- | ------------------------------------------------------- | --------------------------------------------------- |
| <US-1 / FR-1>          | <Dxx; source path/revision; provided/verified/assumed/unknown> | <observable outcome, including refusal or incomplete state> | <exact criterion ID; check; NOT RUN or retained result> | <owner; Must/Should; proposed/implemented/accepted> |

_If a historical pain record or criterion cannot be recovered, preserve its ID
with `unknown` and an action owner. Do not invent a replacement mapping or
claim the requirement is accepted. A manual check may support a criterion, but
does not replace a missing eval-spec mapping. Distinguish repository inspection, static
validation, fixture replay, model evaluation and live operation in evidence._

### Surfaces and authority

| Surface / method / scope                                   | Primary source and checked date          | Verification state / limits                 | Credential, cost and mutation authority             |
| ---------------------------------------------------------- | ---------------------------------------- | ------------------------------------------- | --------------------------------------------------- |
| <local file, command or exact endpoint; method and target> | <source URL or repo path/revision; date> | <verified or [UNVERIFIED - needs doc cite]> | <read-only or exact approval and teardown boundary> |

_Unknown endpoints, role names, prices or recovery behavior remain explicitly
`[UNVERIFIED - needs doc cite]` and are excluded from executable examples until
verified. Local-only skills identify their local interface rather than inventing
a cloud endpoint. Supplied confirmation JSON does not grant execution authority._
