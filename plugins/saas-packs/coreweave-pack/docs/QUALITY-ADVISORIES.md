# Canonical static advisories: CoreWeave pack

Community-contributed; not affiliated with CoreWeave.

These are the verbatim advisory messages from the canonical static validator,
captured 2026-11-05. They are retained for review, not waived or converted to
behavioral passes. The machine receipt retains their rule identifiers; rerunning
the pack gate produces the complete messages. Some are heuristic false positives;
others identify opportunities to deepen guides or tighten declared tools.

## coreweave-caios-stage-model

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [scripts] Code block 1: Magic number '2026' - add comment explaining why
- [line-length] Line 54 is 569 chars (recommended limit 500)
- [stub-section] Section '## Examples' appears to be a stub (10 words, 1 sentence)
- [stub-section] Section '## Output' appears to be a stub (12 words, 1 sentence)

## coreweave-ci-integration

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [line-length] Line 144 is 600 chars (recommended limit 500)

## coreweave-cks-provisioning

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [scripts] Code block 1: Magic number '2026' - add comment explaining why
- [line-length] Line 54 is 681 chars (recommended limit 500)
- [stub-section] Section '## Examples' appears to be a stub (10 words, 1 sentence)
- [stub-section] Section '## Output' appears to be a stub (12 words, 1 sentence)

## coreweave-common-errors (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-core-workflow-a

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [scripts] Code block 2: Magic number '2026' - add comment explaining why
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration
- [line-length] Line 81 is 627 chars (recommended limit 500)

## coreweave-core-workflow-b

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [frontmatter] Consider using action verbs (analyze, detect, forecast, etc.)
- [scripts] Code block 2: Magic number '2026' - add comment explaining why
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration
- [line-length] Line 80 is 618 chars (recommended limit 500)

## coreweave-cost-tuning (retired 2026-11-30; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-data-handling

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-debug-bundle (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-deploy-integration (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-enterprise-rbac

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [scripts] Code block 2: Magic number '2026' - add comment explaining why
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration
- [line-length] Line 72 is 639 chars (recommended limit 500)

## coreweave-fabric-diagnostics

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [reference-quality] references/allreduce-baseline.md is too thin (4 non-blank lines, 654 chars after frontmatter)
- [reference-quality] references/rdma-engagement-checklist.md is too thin (4 non-blank lines, 775 chars after frontmatter)

## coreweave-gpu-cost-leak-hunter

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:auth-documented] External API surface referenced (curl/fetch/MCP/OAuth/etc.) but no authentication method documented — add an Auth section or reference auth.md
- [reference-quality] references/cfo-output-format.md is too thin (4 non-blank lines, 934 chars after frontmatter)
- [reference-quality] references/gpu-right-sizing.md is too thin (4 non-blank lines, 782 chars after frontmatter)

## coreweave-gpu-node-forensics

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [reference-quality] references/cordon-rules.md is too thin (4 non-blank lines, 750 chars after frontmatter)
- [reference-quality] references/row-remap-decision.md is too thin (4 non-blank lines, 646 chars after frontmatter)

## coreweave-hello-world (retired 2026-11-30; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-incident-runbook

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [frontmatter] Consider using action verbs (analyze, detect, forecast, etc.)
- [scripts] Code block 2: Magic number '2026' - add comment explaining why
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration
- [line-length] Line 72 is 557 chars (recommended limit 500)

## coreweave-install-auth (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-local-dev-loop (retired 2026-11-30; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-multi-env-setup (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-observability

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-performance-tuning

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-prod-checklist (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-sdk-patterns (retired 2026-12-01; historical findings)

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-security-basics

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-upgrade-migration

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [tier2:allowed-tools-accuracy] Tool 'Grep' is declared in allowed-tools but never referenced in the skill body — over-permissive or stale declaration

## coreweave-workload-health

- [frontmatter] Missing conditional field: 'argument-hint' (relevant for this skill's configuration)
- [scripts] Code block 1: Magic number '2026' - add comment explaining why
- [tier2:auth-documented] External API surface referenced (curl/fetch/MCP/OAuth/etc.) but no authentication method documented — add an Auth section or reference auth.md
- [line-length] Line 47 is 651 chars (recommended limit 500)
- [stub-section] Section '## Examples' appears to be a stub (10 words, 1 sentence)
- [stub-section] Section '## Output' appears to be a stub (12 words, 1 sentence)
