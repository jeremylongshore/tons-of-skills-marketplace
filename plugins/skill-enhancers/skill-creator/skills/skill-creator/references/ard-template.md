<!-- Generated from templates/skill-docs/ADR.md; edit that source, then run scripts/sync-skill-doc-templates.mjs. -->

# ADR: <skill-slug> — <short decision title>

> In this repo, ADRs are filed per skill in `000-docs/` as `NNN-AT-DECR-<skill-slug>.md`
> (next free `NNN`). In your own plugin, keep it at `docs/ADR.md` — the sync mirrors it as-is.

**Document ID / template revision:** <project document ID> / operator extension 1.0
**Author:** <your name>
**Date:** <YYYY-MM-DD>
**Status:** Proposed | Accepted
**Owner / reviewers:** <decision owner; assigned reviewers or unassigned>
**Classification / related PRD / sources:** <classification; requirement IDs; source register>
**Assumptions / unknowns / review / supersedes:** <assumptions; gaps; next review date; prior record or none>

## Context

_What situation forced a decision — the constraints, the PRD requirement it serves,
what breaks if you do nothing. 1–2 paragraphs._

<Describe the forces at play.>

## Decision

_The choice, stated as a decision ("We use X to do Y"), not a description of the code._

<State the decision.>

## Alternatives considered

_2–3 alternatives with why each was rejected. If nothing was rejected, no decision was made._

| Alternative     | Why rejected      |
| --------------- | ----------------- |
| <alternative 1> | <specific reason> |
| <alternative 2> | <specific reason> |

## Consequences

_Both directions. A decision with no negative consequences is a description, not a decision._

**Positive:**

- <what gets better>

**Negative / accepted tradeoffs:**

- <what gets worse or harder, and why that's acceptable>

## Tool-permission scope

_Which `allowed-tools` the skill declares and why each one is needed. Prefer
scoped commands such as `Bash(git:*)` to bare `Bash`. A prefix grant is not an OS
sandbox. If a tool cannot be justified, remove it from the frontmatter._

| Tool           | Why it's needed |
| -------------- | --------------- |
| <Read>         | <reason>        |
| <Bash(npm:\*)> | <reason>        |

## Operator / forge extension (when applicable)

_Use for Intent Solutions operator/forge packs; retain the decision and alternatives
above. Existing repositories may call their architecture document `ARD.md`;
preserve that filename and link it from the PRD rather than creating a competing
record. New submission docs use `ADR.md` as required by the submission standard._

### Requirement decisions, data flow and trust boundaries

| Decision ID / PRD requirement | Component / input → processing → output | Alternatives / rationale                   | Trust boundary, failure and residual risk                           |
| ----------------------------- | --------------------------------------- | ------------------------------------------ | ------------------------------------------------------------------- |
| <ADR-1 / FR-1>                | <actual files/interfaces and data flow> | <chosen approach and rejected alternative> | <untrusted input, credentials, writes, network and recovery limits> |

_Account for every external interface in the PRD surfaces register. Carry forward
`[UNVERIFIED - needs doc cite]` gaps; do not convert them into documented APIs.
For billable or disruptive work, identify plan/dry-run, exact resources and cost
basis, the authorized decision owner, verification, stop condition and teardown._

### Progressive disclosure

| Level | When selected / artifact                                   | Content and safety information retained                               |
| ----- | ---------------------------------------------------------- | --------------------------------------------------------------------- |
| L1    | <default summary / SKILL.md or report>                     | <decision, evidence scope, uncertainty, blockers and approval limits> |
| L2    | <detail request / local reference or detailed report>      | <procedure, supporting evidence and diagnostic next steps>            |
| L3    | <explicit deep inspection / schema, full report or helper> | <full structured evidence without secrets or arbitrary log execution> |

_These are disclosure levels, not mandatory CLI flags or token budgets. State
unsupported levels with a rationale. More detail never grants more permission;
required warnings and incomplete evidence survive every supported output level._

### Evaluation hooks and release limits

| PRD requirement / eval criterion | Adapter or command / inputs                                | Negative or incomplete case                                          | Evidence location / actual status / owner    |
| -------------------------------- | ---------------------------------------------------------- | -------------------------------------------------------------------- | -------------------------------------------- |
| <FR-1 / exact criterion ID>      | <local helper or reviewed manual check; synthetic fixture> | <deliberately invalid, ambiguous or hostile input; expected refusal> | <retained receipt/digest, or NOT RUN; owner> |

_Static checks, offline helper contracts, model judgments and live acceptance
remain separate. Record missing coverage rather than marking the design complete
from file presence. Defining a hook here does not install a runtime execution
hook or authorize a provider call, account access, spend or release._
