# Publication SBOM retention

| Document control           | Value                                                                                      |
| -------------------------- | ------------------------------------------------------------------------------------------ |
| ID / type                  | SBOM-001 / design, operation and verification record                                       |
| Schema / template          | 1 / blueprint-docs tailored design 3.0.0                                                   |
| Status                     | Native-publication implementation; broader pack coverage and release acceptance incomplete |
| Owner / reviewers          | Repository maintainers / review through the implementation PR; none asserted complete      |
| Created / updated / review | 2026-12-01 / 2026-12-01 / next publication or 2027-01-01                                   |
| Classification             | Public; package metadata and synthetic test evidence                                       |
| Sources                    | S1–S6 below                                                                                |
| Assumptions / unknowns     | A1; U1–U4 below                                                                            |
| Related work               | Bead `claude-xx4k.13`; parent `claude-24x2`; [provenance pilot](PROVENANCE.md)             |
| Supersession               | Extends native publication retention; supersedes no licensing, release or signing policy   |

The existing publisher generated CycloneDX files in a temporary directory and
passed their digests to a separate signing job. Those bytes did not cross the job
boundary. This implementation hands the files across by immutable artifact ID,
checks them against the publication facts, then embeds their original UTF-8 text
in the retained publication manifest. Existing signed rows and their format stay
the same; their signed `sbom_digest` binds the attachment bytes.

## Scope and source register

| Source | Evidence / status                                                                                                                                                                                                                                                                                                                        |
| ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1     | [Canonical authorities](../STANDARDS.md#canonical-documents) and [publication policy](../scripts/publication-policy.cjs): existing ownership and publication eligibility. This design does not grant eligibility.                                                                                                                        |
| S2     | [Report builder](../scripts/build-publication-report.mjs), [generator](../scripts/generate-publication-sbom.mjs) and [supported BOM contract](../scripts/publication-sbom-contract.mjs): implemented metadata/graph generation.                                                                                                          |
| S3     | [Retention helper](../scripts/retain-publication-sboms.mjs), [MCP receipt selector](../scripts/completed-mcp-publications.mjs), [reusable signer](../.github/workflows/emit-publication-evidence.yml): implemented byte, identity and workflow-run checks.                                                                               |
| S4     | [Pinned upload contract](https://github.com/actions/upload-artifact/blob/cf430e030ddbb5b0abf93d22962f4752f3646cd9/README.md), [pinned download contract](https://github.com/actions/download-artifact/blob/9000827ccba6bdab643e8b6fd33ac0654aef8333/README.md): verified action inputs, immutable IDs and current-run download behavior. |
| S5     | [GitHub job-attempt API](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt): primary API scope; actual current main run `46669878952`, attempt 1, separately confirmed per-job `run_id`, `run_attempt`, `head_sha` and step results. This was an API read, not a publication.                   |
| S6     | [Byte-binding tests](../ci/emit-evidence/retained-sboms.test.mjs), [receipt tests](../ci/emit-evidence/completed-mcp-publications.test.mjs), [workflow/shell tests](../tests/ci/test_publication_sboms.py): executed offline evidence.                                                                                                   |

Native scope is the five current callers of the reusable publication signer:

| Caller                                                                    | Publication unit / completed-publication evidence                                                     |
| ------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| [Changed npm packages](../.github/workflows/publish-changed-packages.yml) | Each npm client success, with source release checks preserved                                         |
| [Bulk npm packages](../.github/workflows/publish-all-packages.yml)        | Each npm client success; skipped existing versions are excluded                                       |
| [CLI publisher](../.github/workflows/cli-publish.yml)                     | Completed CLI npm publication                                                                         |
| [MCP publisher](../.github/workflows/publish-mcp-registry.yml)            | Successful publish steps from this exact workflow run/attempt, including a later verification failure |
| [Marketplace release](../.github/workflows/release.yml)                   | Completed repository release and its workspace package graph                                          |

This is **not the complete M4 pack deliverable**. The downloadable plugin,
category and aggregate archives produced by
[build-cowork-zips.mjs](../scripts/build-cowork-zips.mjs) now have a separate [content inventory/BOM implementation](COWORK-SBOM.md),
with [dated served-publication signature and retained-byte acceptance](COWORK-SBOM.md#dated-live-acceptance-2026-12-01)
verified. They are not covered by
a root workspace dependency graph. The SBOM child and parent remain open until
that distribution scope and their other acceptance requirements are resolved.

## Requirements and decisions

Owner for every requirement is repository maintainers; priority P1. These are
implementation requirements, not new merge or legal-approval gates.

| ID          | Requirement / rationale                                                                                                                                                                                                                                        | Status / verification                                                                                                          |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| REQ-SBOM-01 | Supply an appropriate bill for each supported plugin/pack publication unit; a native dependency bill cannot substitute for a static archive inventory.                                                                                                         | Native and Cowork implementations present; dated Cowork acceptance verified, native acceptance remains. S1/S2; TEST-SBOM-01–03 |
| REQ-SBOM-02 | Retain the actual SBOM bytes corresponding to every positively recorded native publication, including known partial batch successes. Never turn selected candidates, dry runs or skipped existing versions into publication claims.                            | Implemented; S3/S5; TEST-SBOM-01/02                                                                                            |
| REQ-SBOM-03 | Before signing, bind the input artifact to this run/head and check its file digests, supported format and package identity. Before retention, check attachment digests against the canonical signed-payload metadata.                                          | Implemented; S3/S4; TEST-SBOM-01/02                                                                                            |
| REQ-SBOM-04 | Resolve the selected npm workspaces from the frozen lockfile without running install lifecycle scripts. Reject a missing declared production dependency or mismatched package identity/version. Preserve all observed edges when dependency identities repeat. | Implemented; S2; TEST-SBOM-01–03                                                                                               |
| REQ-SBOM-05 | Preserve existing source eligibility, required contexts, kernel row format, Cosign version and OIDC identity. Test with synthetic receipts and unsigned assembly fixtures without publishing or performing a signing trial.                                    | Implemented boundary; S1/S3/S6; TEST-SBOM-01/02                                                                                |

**ADR-SBOM-01 — Transfer files separately from job-output JSON.** The publisher
uploads only its generated `.cdx.json` files, with an error on an empty upload,
overwrite disabled and seven-day transient retention. It sends the action's
artifact ID through job outputs alongside the existing small report. The signer
checks artifact ID, exact workflow run/head, expected artifact-name family and
nonexpiration before downloading that one artifact. A previous attempt in the
same run is usable only if its immutable bytes still match the report. Nothing
falls back to an artifact name search, a different run or regeneration.

**ADR-SBOM-02 — Embed bytes in the existing retained manifest.** After the
existing signature verification and assembly steps, the helper verifies the
canonical payload hashes and publication facts, then adds `publication_sboms`:
one `{digest, format, spec_version, content}` object per distinct digest. Content
is the original text, including whitespace/newline; reformatting would change its
digest. The existing signed rows and root `repo`/`signing` fields are preserved.
The observed reports-hub structural parser accepts extra root fields, but live
consumer acceptance is not claimed by a source-shape inspection.

**ADR-SBOM-03 — Positive completion receipts survive later failures.** Npm
reports are written before returning a partial-batch failure. The upload and
evidence jobs can retain explicitly recorded successes even if the publisher
job later fails. MCP preparation queries the current run attempt with Actions
read permission and selects successful `Publish to MCP Registry` steps. It does
not infer publication from the requested server list or from final job success.
Missing, ambiguous, stale or incomplete receipt sets fail closed. A lost receipt
is an unresolved observation, never proof that an artifact was not published.

These decisions are implemented, owned by maintainers, and verified by
TEST-SBOM-01/02. No publisher, signing or protection approval is supplied here.

## Format, data and operational boundary

The native generator emits the repository's supported CycloneDX 1.6 **npm production
dependency graph subset**. Served Cowork publications use the separate strict
[static archive content subset](COWORK-SBOM.md), binding each archive digest,
version and deployment receipt to its original bill bytes. The contract checks component identity/purls, graph
references, duplicate identities and root identity. It rejects unsupported
fields and distribution URLs with user information, queries or fragments. These
shape checks do not establish that every metadata value is public or free of
sensitive information; publication review still owns that assessment. It is not a
general CycloneDX schema validator, a license inventory, a complete archive file
inventory or an assertion that every optional runtime dependency was exercised.

File handling is bounded: 1,000 input files, 8 MiB per BOM and 32 MiB total
attachment text. Symlinks, nonregular files, unexpected filenames, invalid UTF-8,
unreported content, changed hashes and wrong identities are errors. The report
is capped at 1 MiB; retained-manifest checking at 128 MiB. These are supported
limits, not silent truncation rules. Raw failure input is not echoed.

After independently verifying the manifest's Sigstore signatures and identity
with the existing trusted verifier, check retained byte bindings offline:

```bash
node scripts/retain-publication-sboms.mjs \
  --check-manifest downloaded-publication-manifest.json \
  --source-sha EXPECTED_FULL_40_CHARACTER_SOURCE_SHA
```

This command checks byte/payload binding and performs no writes or network calls.
It does **not** verify signatures, certificate identity, Rekor inclusion or
publication ownership. Its success cannot replace those checks. The publishing
workflow continues to run its existing Cosign verification before assembly.

An expired/missing artifact, API error, malformed graph or binding mismatch stops
the evidence path. Inspect the failed run and its recorded accepted units; do not
replace a missing bill with a newly resolved graph and the old digest. A release
asset is uniquely named and uploaded without clobbering; this is not WORM storage
or a promise that an owner cannot remove it. A normal revert of this feature is
the source rollback; already retained signed evidence is preserved.

## Verification and unresolved acceptance

| Test         | Environment and actual result                                                                                                                                                                                                                                                                                                                                            | Limits                                                                                                                    |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| TEST-SBOM-01 | Node 22: 78 tests pass across the generator, report builder, real evidence producer/assembler and retention/receipt suites. Mutation cases cover stale artifacts, changed bytes, metadata/source/subject binding, missing/duplicate attachments, unsafe inputs and lost repeated-dependency edges.                                                                       | Assembly fixtures use empty test Sigstore objects; no cryptographic or live publication pass is asserted.                 |
| TEST-SBOM-02 | Isolated pytest/PyYAML environment: workflow and actual publisher-shell fixtures plus existing Cosign-control regressions pass. Git/npm/gh/curl/pnpm publication effects are replaced by explicit fixtures; the real BOM/report/retention code runs. Partial npm success, no-publication, malformed workspace input and older-payload controls separation are exercised. | The fixture clients do not publish, authenticate, install real fixture dependencies or stand in for a live registry test. |
| TEST-SBOM-03 | Local installed CLI `@intentsolutionsio/ccpi@3.0.3`: its observed production graph validates with 51 components. All nine privileged workflows retain full-SHA action pins.                                                                                                                                                                                              | This is an installed-graph observation, not a published tarball comparison or a claim covering every catalog pack.        |

**A1 (assumed):** the pinned publisher implementation's successful client result
is its completed-publication receipt. This feature preserves that existing trust
boundary and makes missing evidence visible; it does not independently query
every registry to reconstruct deleted or interrupted receipts.

**U1 (verified for the dated Cowork deployment):** per-plugin/category/aggregate archive
[content bills](COWORK-SBOM.md) are implemented; their signed deployment/publication
binding passed actual collection/signing, independent pinned-consumer crypto and
all 430 retained-byte checks for source `30d4bf089694c2d124dfbdb800affdc01480b37c`.
See the dated acceptance record for the immutable asset and digest. Native live
publication acceptance remains U2; do not close the child from Cowork evidence alone.

**U2 (open for native publications):** execution of these new handoff/retention
steps for a real approved native publication and independent verification of its
retained result. Cowork acceptance does not establish the native workflow path.
No native publication or protected-environment approval was manufactured to
validate it. The implementation work used no manual workflow dispatch, signing
trial, provider/account access or model evaluation.

**U3 (open):** historical releases without retained bills, unsupported BOM shapes
and registry acceptance not represented by a surviving positive receipt. Do not
backfill a fictional publication event or claim current generation proves a
historical artifact's dependency graph.

**U4 (open in the parent):** remaining source dispositions, tonone provenance,
license applicability, rights and signed publication acceptance. A dependency
bill does not resolve those concerns. Review owner is the maintainer; the trigger
is the relevant distribution/release review. No risk acceptance is implied.
