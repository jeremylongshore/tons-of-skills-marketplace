# Cowork archive content bills

| Document control             | Value                                                                               |
| ---------------------------- | ----------------------------------------------------------------------------------- |
| ID / type; schema / template | SBOM-002 / design and verification; 1 / blueprint-docs tailored design 3.0.0        |
| Status                       | Content inventory implemented; signed deployment binding incomplete                 |
| Owner / reviewers            | Repository maintainers / implementation PR; no completed review asserted            |
| Created / updated / review   | 2026-12-01 / 2026-12-01 / next distribution change or 2027-01-01                    |
| Classification               | Public; downloadable file names, sizes and hashes                                   |
| Sources                      | S1–S5 below; existing [native SBOM design](SBOM.md)                                 |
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
| REQ-ARCH-06 | Bind each actually deployed archive to retained signed publication evidence. Build output alone is insufficient.                                                 | **Open**, U1; no completed-publication report is synthesized by this builder.                                                                                                |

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

## Operation, verification and open acceptance

Generate and check the current catalog offline:

```bash
node scripts/build-cowork-zips.mjs
node scripts/validate-cowork-manifest.mjs
node scripts/validate-cowork-sboms.mjs
node --test ci/emit-evidence/cowork-archive-sbom.test.mjs
```

The normal marketplace build runs the first three operations. Tests use temporary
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
distribution authority. Producing a bill grants no new publishing rights.

**U1 (open):** The website deploy workflow still needs positive deployment
receipts, exact archive/bill binding and retained signed publication evidence.
The current native signer accepts npm dependency bills, not this static content
subset. The SBOM bead remains in progress until this integration is complete.
The pinned reusable VPS workflow triggers a server-side forced command and
health check; it does **not** deploy the uploaded `marketplace-dist` artifact.
The canonical server-script source currently fetches `main` and rebuilds there.
Its installed revision was not inspected. Deployment success alone therefore
cannot bind the caller's tested SHA or local ZIPs to the served bytes. The next
integration must verify the actual served build revision and content, rather
than treating an uploaded pre-deploy artifact as a publication receipt.

**U2 (open):** Independently verify an approved publication/deployment and the
retained signed result. Offline tests and a local website build are not that
acceptance. No manual deployment, release, tag or signing trial is performed here.

**U3 (open in the parent):** Historical archives, source dispositions, tonone
provenance and rights/licensing gaps remain tracked separately. Current content
hashes cannot resolve them or establish historical archive contents.
