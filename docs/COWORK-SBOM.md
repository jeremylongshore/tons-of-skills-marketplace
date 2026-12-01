# Cowork archive content bills

| Document control             | Value                                                                               |
| ---------------------------- | ----------------------------------------------------------------------------------- |
| ID / type; schema / template | SBOM-002 / design and verification; 1 / blueprint-docs tailored design 3.0.0        |
| Status                       | Content and served-publication integration verified for the dated deployment below  |
| Owner / reviewers            | Repository maintainers / implementation PR; no completed review asserted            |
| Created / updated / review   | 2026-12-01 / 2026-12-01 / next distribution change or 2027-01-01                    |
| Classification               | Public; downloadable file names, sizes and hashes                                   |
| Sources                      | S1–S7 below; existing [native SBOM design](SBOM.md)                                 |
| Assumptions / unknowns       | A1 and U1–U3 below                                                                  |
| Related work / supersession  | `claude-xx4k.13`, `claude-24x2`; extends SBOM-001, supersedes no publication policy |

The Cowork builder now writes one adjacent CycloneDX 1.6 bill for every plugin,
category and aggregate ZIP. A bill inventories the static files actually appended
to that archive. It is separate from the native npm dependency graph: it does not
claim runtime dependency closure, license applicability, deployment or signatures.

## Sources and requirements

| Source | Evidence state and authority                                                                                                                                                                                                                                                            |
| ------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1     | Verified code: [builder](../scripts/build-cowork-zips.mjs) and [publication policy](../scripts/publication-policy.cjs); existing eligibility and filters remain authoritative.                                                                                                          |
| S2     | Implemented: [content contract](../scripts/cowork-archive-sbom.mjs), [binding validator](../scripts/validate-cowork-sboms.mjs), [build pipeline](../marketplace/scripts/build.mjs).                                                                                                     |
| S3     | Executed offline: [real ZIP fixtures and mutations](../ci/emit-evidence/cowork-archive-sbom.test.mjs); synthetic content and no account access.                                                                                                                                         |
| S4     | Primary format reference: [CycloneDX 1.6 schema at the reviewed revision](https://github.com/CycloneDX/specification/blob/55343ba19dee1785acf1ce9191540d5fd7b590db/schema/bom-1.6.schema.json). The local supported-subset contract is not a replacement for general schema validation. |

Every requirement below is owned by repository maintainers, priority P1.

| ID          | Requirement and rationale                                                                                                                                        | Verification                                                                                                                                                                 |
| ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REQ-ARCH-01 | Inventory each individual, category and aggregate archive; a root workspace dependency bill cannot describe static downloads.                                    | Real builder fixtures cover all three forms; full-catalog validation below.                                                                                                  |
| REQ-ARCH-02 | Hash the exact buffer passed to the ZIP writer, and bind the finished ZIP checksum into the bill.                                                                | Independent Python `zipfile` reader checks every fixture name, byte hash and size; mutations reject changed ZIP/bill bindings.                                               |
| REQ-ARCH-03 | Preserve existing quarantine/MCP exclusions, hidden/sensitive-name filtering and symlink omission. Refuse unsafe paths, duplicate names and unsupported entries. | Fixture tests include quarantined/MCP units, hidden files, a key filename, linked files, linked source roots and traversal.                                                  |
| REQ-ARCH-04 | Make ZIPs and bills repeatable for the same content and executable status. Preserve executable files.                                                            | Sorted entries, fixed ZIP timestamps and normalized 0644/0755 permissions; rebuild after source mtime changes produces identical ZIP/bill bytes.                             |
| REQ-ARCH-05 | Require generated bindings in the marketplace build and existing validation workflow.                                                                            | The normal build invokes the validator; fixture tests execute through the existing `ci/emit-evidence/*.test.mjs` CI lane. No required context or security exception changes. |
| REQ-ARCH-06 | Bind each actually deployed archive to retained signed publication evidence. Build output alone is insufficient.                                                 | Implemented in the post-deployment collector and existing trusted signing workflow; dated live acceptance recorded below.                                                    |

S5 (verified source, not live installation): the [pinned reusable VPS workflow](https://github.com/jeremylongshore/.github/blob/829cd9717866025072a1ac2cad4a325fb14677ba/.github/workflows/vps-deploy.yml) triggers a server command. The local canonical `intent-os/ops/deploy/force-commands/deploy-tonsofskills.sh` source fetches `main` and rebuilds. Neither source inspection establishes the installed server revision.

## Data and implementation decisions

**ADR-ARCH-01:** Each `name.zip` has a `name.zip.cdx.json` sidecar. Both generated
manifests expose its path, checksum, size, file count and format. The bill's root
application identifies the download-relative ZIP name and catalog version, with
the ZIP's SHA-256. File components record archive-relative names, SHA-256 hashes
and byte sizes. The graph links the archive to its file components. It describes
membership, not inferred execution behavior. Bills contain no file contents.

**ADR-ARCH-02:** Read a file once through the existing contained filesystem helper,
hash that buffer, then append that same buffer. The writer sorts archive roots
and files, fixes timestamps at 1980-01-01 UTC and preserves executable status as
0755 (otherwise 0644). Links are omitted; errors reading an included file fail
the build instead of silently losing an inventory entry. Supported limits are
64 MiB per input file, 100,000 files and 1 GiB of uncompressed content per ZIP.
Empty archives and colliding paths, including case collisions, fail.

**ADR-ARCH-03:** Validation reads the generated manifest and regular sidecars via
contained paths. It checks ZIP and bill hashes/sizes, the strict generated BOM
subset, root identity/version, component count, expected plugin membership and
orphan bills. It does not decompress archives in the application build: independent
ZIP-content verification is exercised in tests and the full-catalog observation.
It does not verify signatures or an external deployment. Sidecar reads are capped
at 64 MiB and ZIP reads at 1 GiB; exceeding a limit fails without truncation.

Plugin/category output directories are regenerated as before, including sidecars.
Only generated outputs are written. No upstream source, lock, catalog score,
curated skill or licensing record is changed. Filename filtering is not a
confidentiality proof; the existing content/security review remains necessary.

## Served-publication boundary

**ADR-ARCH-04:** The build also writes `/cowork-build.json`, containing the full
Git `source_sha`, `source_dirty`, exact downloads `manifest_digest`, catalog
version and archive count under `cowork-build/v1`. It checks tracked changes and
included files absent from Git. CI-mode builds refuse dirty source. Local builds
can label dirty source explicitly; that label cannot enter publication evidence.
The receipt is a build label, not a signature or hardware attestation.

**ADR-ARCH-05:** The post-deployment collector reads the authenticated run and
job records for the exact deployment attempt. Both the forced-command deployment
and smoke steps must have positively completed. A subsequent redirect or cleanup
failure does not erase a known deployment; missing, ambiguous or stale records
fail. Unsuccessful deployment steps produce no publication claim.

The collector then reads the actual served receipt, exact manifest and **every**
declared ZIP and bill over HTTPS, with four readers. It checks the served full
revision against the deployment source, clean-state label, raw byte hashes/sizes,
archive identities, versions and membership. A standard-library Python reader
then checks every ZIP member name, type, size and decompressed byte hash against
its bill without extraction. The collector rereads the receipt to detect
an intervening build. It writes the report only after the whole set passes.
It never substitutes CI's uploaded candidate artifact or samples a subset.

Supported collection limits are 1,000 units, 1 GiB per ZIP and 1 GiB total
ZIP/bill transfer, 8 MiB per bill and 32 MiB total bill text. Requests are bounded
at 30 seconds. The member check requires Python 3.12 in CI, caps decompressed
files at 64 MiB and each archive at 1 GiB, and has a 60-second process bound.
Cache-bypass queries use an internally generated random nonce.
The compact report's UTF-16 size is limited to 900,000 bytes. It travels inside
the immutable artifact with its bills; job outputs carry only a 64-character
report checksum and artifact ID. A large report must never pass through a process
environment variable. Exceeding a bound fails the collection; it does not omit
units or truncate data. Public errors do not echo input bodies.

**ADR-ARCH-06:** Confirmed facts use `cowork-download` in the existing publication
report. Each unit retains its ZIP digest, bill digest/version, deployment run ID
and attempt, and observed build-receipt/manifest digests. The existing workflow
`emit-evidence.yml` owns collection and signing, using its already pinned identity.
The normal validation emitter remains restricted to its own upstream event.
Deployment publication runs have their own non-cancelling concurrency group.

Current trusted workflow controls can validate an older authenticated main
payload without executing its source. The bill artifact is tied to the current
emitter run/head; statement source and protected checks bind to the actual
recorded deployment SHA. Source mismatches stop publication evidence.

The existing kernel 0.10.0 canonical statement array carries up to 64 statements
per bundle. Thus 430 unit statements plus three protected checks require seven
signatures while preserving all 433 statements. Bundle row counts, subject and
predicate sets, source, redundant projections and canonical hashes must agree.
Cosign 2.5.2 signs and verifies every bundle before the verbatim bills are
embedded. The immutable asset name includes source SHA, run ID and attempt; it
is uploaded without clobbering. The dashboard's ordinary rolling manifest remains
separate from this publication record.

S6 (implemented and fixture-tested): [build receipt](../scripts/build-cowork-receipt.mjs),
[collector](../scripts/collect-cowork-publication.mjs),
[member reader](../scripts/verify-cowork-zip-inventories.py), [publication tests](../ci/emit-evidence/cowork-publication.test.mjs),
[actual workflow-shell tests](../ci/emit-evidence/cowork-workflow.test.mjs),
[signing workflow](../.github/workflows/emit-evidence.yml) and
[retained-byte checker](../scripts/retain-publication-sboms.mjs).

S7 (verified consumer source): the pinned dashboard revision
`546f4fc0a0e7c2a07e5144a61691de0a87bf5e26` allows the existing
`emit-evidence.yml@refs/heads/main` identity and supports multiple canonical
statements per bundle. Its actual verifier checked the retained archive
publication below, including signatures, certificate identity and inclusion
proofs, in an isolated memory-only ingest. No consumer allowlist or production
store was changed; a production dashboard render was not tested.

## Operation, verification and open acceptance

Generate and check the current catalog offline:

```bash
node scripts/build-cowork-zips.mjs
node scripts/validate-cowork-manifest.mjs
node scripts/validate-cowork-sboms.mjs
node scripts/build-cowork-receipt.mjs
node --test ci/emit-evidence/cowork-archive-sbom.test.mjs
```

The normal marketplace build runs the first four operations. Tests use temporary
repositories and a separate Python standard-library ZIP reader; they do not
contact providers, publish artifacts or sign evidence. Changed bytes, missing or
linked bills, orphan bills, wrong identities/versions, omitted categories and
duplicate units fail. A normal revert is the source rollback; retained historical
evidence must not be replaced with new bills for old digests.

Local observation with the unchanged catalog at
`d737700d6d4a76ee28d5f1c19fadb3dded6c6228`: the focused content, checksum and
publication-policy suites pass **33 tests**. A full build produces **411 plugin,
18 category and one aggregate archive**, all 430 passing both manifest alignment
and generated bill binding checks. The aggregate inventories 11,316 files;
sidecars total 17,040,842 bytes, with the largest 5,621,037 bytes. These are local
build results, not live distribution or cryptographic acceptance.

An independent full-catalog audit validates **all 430 bills against the official
CycloneDX 1.6 schema with zero errors**. Python's standard-library ZIP reader
checks all 33,948 file occurrences (155,452,866 uncompressed bytes) across the
individual, category and aggregate archives against their inventory hashes and
sizes. The combined archive/native evidence and adjacent policy/checksum suites
pass **111 tests**. This audit was local and offline; neither publication nor
signature verification was performed.

**A1 (assumed):** Current catalog eligibility and source-file review remain the
distribution authority. Producing a bill grants no new publishing rights. The
publisher trusts authenticated GitHub step receipts and the deployed server's
HTTPS build label, then checks all observed bytes. This is not a claim that a
compromised server cannot forge its own label, nor a remote hardware attestation.

### Dated live acceptance: 2026-12-01

The ordinary automatic [deployment run 46720146611](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/46720146611)
completed successfully for source
`30d4bf089694c2d124dfbdb800affdc01480b37c`. The resulting
[collection and signing run 46721464537](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/46721464537)
confirmed every served ZIP and bill, checked ZIP members, waited for all three
exact-source protected contexts and successfully signed and retained the result.
All six primary source workflows and the deployment-triggered E2E run completed
successfully. No manual deployment, workflow dispatch or signing trial was used.

The [retained publication manifest](https://github.com/jeremylongshore/tons-of-skills-marketplace/releases/download/evidence-latest/cowork-publication-manifest-30d4bf089694c2d124dfbdb800affdc01480b37c-46721464537-1.json)
has SHA-256
`a882a47b2105347e96cc536166360cfed347bb0a2f2c4505c011117bdb4fea44`.
At `2026-12-01T19:09:11Z`, the unmodified pinned consumer described in S7
verified **seven signed bundles and 433 statements** against that independently
selected source SHA and its existing trusted workflow identity. The retained-byte
checker then verified **430 original bills**, totaling **17,040,842 UTF-8 bytes**,
against their signed publication facts. These contain 411 plugin, 18 category
and one aggregate inventory. The ingest used memory-only stores and did not
modify production storage or render a dashboard.

This is evidence for that source and deployment, not a standing guarantee for
later builds or native npm/MCP publications. The [native acceptance](SBOM.md#verification-and-unresolved-acceptance)
and parent provenance/rights work remain open. Retained release assets are not
WORM storage and an owner can remove them.

**U1 (verified for the dated deployment):** the served-revision and
all-unit collection, grouping and retention path is implemented and exercised
with real producer/assembler code and explicit service fixtures. The canonical
server-command source rebuilds rather than deploying CI's candidate artifact;
its installed revision was not inspected or changed. The collector requires the
served revision to match the recorded deployment, so an intervening main update
or inconsistent publication fails visibly rather than receiving a signature.

**U2 (verified for the dated deployment):** the automatic deployment, retained
signed result, pinned consumer signature/identity/inclusion-proof checks and
retained bill byte bindings passed as recorded above. Later publications require
their own evidence; this observation does not establish native publication or
production dashboard acceptance.

**U3 (open in the parent):** Historical archives, source dispositions, tonone
provenance and rights/licensing gaps remain tracked separately. Current content
hashes cannot resolve them or establish historical archive contents.
