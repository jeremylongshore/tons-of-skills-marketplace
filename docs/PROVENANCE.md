# Source provenance observation pilot

| Document control           | Value                                                                             |
| -------------------------- | --------------------------------------------------------------------------------- |
| ID / type                  | PROV-001 / combined design, decision and verification record                      |
| Document schema / template | 1 / blueprint-docs tailored design 3.0.0                                          |
| Status                     | Implemented pilot; repository review pending; no rights approval                  |
| Owner                      | Repository maintainers                                                            |
| Reviewers                  | Maintainer review requested through the implementation PR; none asserted complete |
| Created / updated          | 2026-12-01 / 2026-12-01                                                           |
| Classification             | Public; public repository metadata and hashes only                                |
| Sources                    | S1–S7 below                                                                       |
| Assumptions / unknowns     | A1 / U1–U4 below                                                                  |
| Related work               | Bead `claude-xx4k.2.2`; parent `claude-24x2`; Slack follow-up `claude-e1mk.10`    |
| Review date                | 2027-01-01, or sooner when a selected source changes                              |
| Supersession               | New pilot format; supersedes no sync or security policy                           |

The pilot makes five existing source records inspectable without changing mirror
content, source selection, locks, publication permissions, or merge gates. It is
an observation format and an offline report, not a chain-of-title certification.

## Evidence and authority

| ID  | Evidence                                                                                                                                                            | Use and claim status                                                                                                                                         |
| --- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| S1  | [Canonical document index](../STANDARDS.md#canonical-documents), blueprint 727 §11                                                                                  | Existing policy ownership; this document does not replace that authority map.                                                                                |
| S2  | [Mirror-by-default decision](../000-docs/694-AT-DECR-external-sync-mirror-by-default-model.md)                                                                      | Existing source ownership and upstream-first model.                                                                                                          |
| S3  | [sources.yaml](../sources.yaml)                                                                                                                                     | Provided source selection, declared credit and license; declarations can conflict with observed bytes.                                                       |
| S4  | [sources.lock.json](../sources.lock.json)                                                                                                                           | Existing resolved upstream commits and per-file content-lock authority.                                                                                      |
| S5  | Each selected target's `.source.json`, located by its observation record                                                                                            | Existing mirror identity authority, author declaration, last sync and owned file list.                                                                       |
| S6  | [Observation schema](../.provenance/schema.json), [report implementation](../scripts/report-source-provenance.mjs), [CLI tests](../tests/test_source_provenance.py) | Implemented format, derived findings and reproducible offline verification.                                                                                  |
| S7  | The five exact-commit upstream root `LICENSE` links in the pilot table                                                                                              | Verified during pilot authoring: license bytes matched retained local bytes and the lock digest. The offline report does not fetch or reverify remote bytes. |

The authoring snapshot is marketplace commit
`78d25fdce40dbc52c41174ebb8a9ac956aedf1b8`. All 118 selected payload files and
five source markers were independently compared with their tracked bytes at that
commit before recording observations. The records' `observed_repository_commit`
is this authoring assertion. The report labels runtime Git-commit verification
`not_performed`; it checks the current working tree against recorded hashes.

## Requirements and decisions

All requirements below are pilot requirements owned by repository maintainers,
priority P1, status implemented. Their rationale is S2–S6 and the child bead's
acceptance criteria. They do not introduce a catalog publication or legal gate.

| ID          | Requirement / rationale                                                                                                                                                                                | Verification               |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------- |
| REQ-PROV-01 | Record upstream repository, full 40-character commit, selected paths, declared authorship/license, observed root-license title/digest, sync timestamps and local payload snapshot. Preserve conflicts. | TEST-PROV-01, TEST-PROV-02 |
| REQ-PROV-02 | Keep `.source.json` authoritative for identity and `sources.lock.json` authoritative for upstream content locks. Observations are derived, versioned evidence outside mirror payloads.                 | TEST-PROV-02, TEST-PROV-03 |
| REQ-PROV-03 | Report five selected sources and list every configured source without a record. Absence is unassessed, never approval.                                                                                 | TEST-PROV-01, TEST-PROV-03 |
| REQ-PROV-04 | Read only local bounded files. Refuse unsafe paths, symlinks, malformed metadata and schema violations; do not run payloads, contact providers, alter files or echo raw input.                         | TEST-PROV-03               |
| REQ-PROV-05 | Report findings without adding a new merge gate. Distinguish completed observations from incomplete input processing. Never attest rights or per-file applicability.                                   | TEST-PROV-01, TEST-PROV-03 |

**ADR-PROV-01 — One JSON record per configured source.** A source is the existing
sync and content-lock unit, which may include multiple skills. Records live at
`.provenance/<source-name>.json`, validated with the strict, tool-owned Draft
2020-12 schema. The source name `schema` is reserved for the format definition.
Per-skill records would duplicate source evidence and still would
not resolve differing licenses within one upstream repository. If that occurs,
record the limitation and arrange a separately reviewed format revision rather
than infer per-file rights from a root title. Owner: maintainers; status:
implemented pilot; rationale: S3–S6; verification: TEST-PROV-01/03.

**ADR-PROV-02 — Separate upstream locks from local observations.** The manifest
records the selected source's complete lock-entry hash and a separate digest of
local owned payload paths and bytes. Known sync transformations can make local
payloads differ from raw upstream bytes. The local snapshot does not claim
upstream byte parity. It includes only `.source.json.files`; the marker itself
has a separate byte digest. Unowned overlays, dependencies and the remainder of
the target tree are outside that snapshot. Owner: maintainers; status:
implemented pilot; rationale: S2/S4/S5; verification: TEST-PROV-02/03.

**ADR-PROV-03 — Observations never grant rights.** Every record fixes
`rights_review` and license `applicability` to `not_assessed`. The schema rejects
invented approvals. Root-title recognition covers the four license titles in
this pilot; it is not full-text equivalence, an SPDX expression parser, copyright
ownership verification or dependency-notice analysis. `AGPL-3.0` is the existing
declaration and observed title family, without an inferred only/or-later variant.
Owner: maintainers; status: implemented pilot; rationale: S3/S7 and U1/U2;
verification: TEST-PROV-02/03.

Hashes use SHA-256. Structured lock entries and local path-to-hash maps use
recursive key-sorted compact JSON with array order preserved, then UTF-8 hashing.
That encoding is defined by the implementation; it is not a JCS signature or a
signed attestation. Marker and license hashes cover their literal file bytes.
The report reads a mutable working tree, not an atomic filesystem snapshot.

## Five-source proof

Observed on 2026-12-01 at the snapshot above. Every row has matching recorded
local bytes; that observation does not decide redistribution rights.

| Source / record                                                    | Pinned upstream root license                                                                                                             | Declared → observed title | Payload files | Report finding                   |
| ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- | ------------: | -------------------------------- |
| [slack-channel](../.provenance/slack-channel.json)                 | [c4abc2c… / LICENSE](https://github.com/jeremylongshore/claude-code-slack-channel/blob/c4abc2c393729020f1c01838284363b46d60b8a6/LICENSE) | MIT → Apache-2.0          |            67 | `DECLARED_ROOT_LICENSE_CONFLICT` |
| [governed-second-brain](../.provenance/governed-second-brain.json) | [52f1962… / LICENSE](https://github.com/jeremylongshore/bobs-big-brain-plugin/blob/52f1962c00949dd5d9fbb1903af8f7f02cd5f5df/LICENSE)     | Apache-2.0 → Apache-2.0   |            13 | No observed conflict             |
| [publishing-skills](../.provenance/publishing-skills.json)         | [43fbe3d… / LICENSE](https://github.com/AutomateLab-tech/publishing-skills/blob/43fbe3d700d0c658ed71acf51b8a26188b719e11/LICENSE)        | MIT-0 → MIT-0             |            10 | No observed conflict             |
| [skyvern](../.provenance/skyvern.json)                             | [4a3ca3a… / LICENSE](https://github.com/Skyvern-AI/skyvern/blob/4a3ca3abccf831250f81b01f741b571564249bc4/LICENSE)                        | AGPL-3.0 → AGPL-3.0       |            24 | No observed conflict             |
| [mnemos](../.provenance/mnemos.json)                               | [abcea37… / LICENSE](https://github.com/polyxmedia/mnemos/blob/abcea3715899993c8988fd1162f934e2abb9d09c/LICENSE)                         | MIT → MIT                 |             4 | No observed conflict             |

Skyvern selects the nested upstream path `skyvern/cli/skills/skyvern`; its retained
license comes from the upstream repository root, following the existing sync
contract. The record does not infer that this root text covers every selected
file. Credits in these records are declared upstream credits, not a claim that
this marketplace or a company owns the sources.

Slack's conflict is retained explicitly. Changing a record cannot make it go
away: a newly captured observation still reports the declaration conflict.
Correcting upstream metadata, source declarations and any distribution contract
belongs to the existing Slack follow-up; this pilot changes none of them.

## Offline operation and trust boundary

```bash
node scripts/report-source-provenance.mjs
node scripts/report-source-provenance.mjs --json
node scripts/report-source-provenance.mjs --root /path/to/local/checkout --json
python3 -m unittest discover -s tests -p test_source_provenance.py -v
```

The CLI has no write, sync, execute or network mode. `--root` selects data to
inspect; the validation schema always comes from the tool's own checkout, never
from that inspected data root. The exported `captureSourceObservation` function
returns a proposed record for an author's explicit review/publication; it also
does no writes or network calls. It does not replace an upstream evidence review.

| Outcome                                                                                                                                     | Report                                                                     | Exit |
| ------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- | ---: |
| Inputs processed, with or without findings                                                                                                  | `execution_status: complete`; individual `observed` or `needs_review` rows |    0 |
| Invalid schema/JSON, missing files, unsafe input, registry/lock set mismatch, unsupported root-license title or other incomplete processing | `execution_status: incomplete`; error codes, no fabricated observation     |    2 |

Exit 0 means the report completed, including when Slack has a conflict. It is
unsuitable as a legal-clearance or all-sources-complete gate. No workflow, branch
protection, sync scanner or publication permission changes in this pilot. The
CLI regression tests run within the existing full Python test discovery job;
that job already provides Node and the root's frozen dependencies.

The trust boundary is the tool versus local metadata and payload bytes. Safe
reads reject traversal and symlinked files/parents. Metadata and license reads
are capped at 256 KiB; individual payloads at 16 MiB and each source's total at
64 MiB. Both the lock and marker must name the same paths before payloads are
read. Snapshots never execute or display payloads. These bounds are pilot
limits, not a promise to support every possible future source shape.

## Verification and remaining scope

| Test ID      | Environment / data                                                                                                  | Expected and observed result                                                                                                                                                                                                                                                                    | Requirements   |
| ------------ | ------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| TEST-PROV-01 | Node 22, pnpm 9; selected tracked public files at the frozen commit; offline report                                 | 45 configured, five recorded, 40 named unrecorded; four observed, Slack needs review; no input errors                                                                                                                                                                                           | 01, 03, 05     |
| TEST-PROV-02 | Independent authoring comparison against Git objects and pinned upstream root-license bytes                         | 123 tracked files matched (118 payloads plus five markers); five local licenses matched upstream and lock digests; conflict preserved                                                                                                                                                           | 01, 02, 05     |
| TEST-PROV-03 | Python unittest invoking the real Node CLI on temporary fixtures; no credentials, vendor accounts or paid inference | 25 tests pass: drift, known conflict, missing/invalid pins and hashes, missing files, identity conflict, malformed/duplicate input, traversal/symlinks, nested marker, reserved name, root-license containment, partial coverage, untrusted schema, prototype-named files, no writes/raw output | 02, 03, 04, 05 |
| TEST-PROV-04 | Final staged pilot at `35cfc3d62db552086d8584a9c52e389845b6b6f3`; existing repository checks                        | Canonical E1 generation produced no byte change and its indexed check passed. Harness hashes, document authority/fact assertions, README contract and the generated documentation index passed. No policy repin or score refresh was needed.                                                    | 02, 05         |

**A1 — Assumption:** the existing lock and marker describe the intended selected
source payload. The tool reports disagreement rather than repairing either.

**U1 — Unknown:** legal sufficiency of each source's chain of title, ownership,
redistribution scope, dependency notices and per-file license applicability.
Review owner: repository maintainers with appropriate rights reviewers; review
trigger: source intake/publication. Residual risk remains unaccepted by this
document; no reviewer approval is implied.

**U2 — Unknown:** the 40 currently unrecorded sources' observation status. The
runtime report names them; new sources change that list automatically. The parent
bead retains full-inventory disposition and unresolved source work, including
tonone. No catalog-wide clearance is claimed.

**U3 — Out of scope for this pilot:** [native publication SBOM retention](SBOM.md),
complete archive bills, signed publication acceptance and upstream byte-parity
verification. The parent remains open for these and its other acceptance criteria.

**U4 — Unknown:** future sources with unrecognized root-license titles or
different license locations. They currently yield incomplete reports, requiring
an explicitly reviewed format/recognition extension; no fallback license guess.

The rollout path is to review one source at a time against an exact upstream
commit, retain declared/observed conflicts, verify selected bytes, and add its
observation through a normal PR. Follow sync/curated ownership rules in S1/S2;
do not regenerate or overwrite mirror payloads to make this report green.
Resolve conflicts through the applicable upstream and maintainer review process.
Any future gate or rights-attestation format is a separate decision, not a
consequence of adding these passive records. Removing the pilot's new records,
CLI and tests through a normal revert rolls back this feature;
the existing source locks, scanner, mirror bytes and merge gates remain intact.
