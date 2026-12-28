---
title: "cosign CertificateIdentity Mismatch in a Reusable Workflow"
description: "cosign certificates name the reusable workflow that signs, not the caller. GITHUB_WORKFLOW_REF names the caller, so checking it rejects a good signature."
date: "2026-12-27"
tags: ["ci-cd", "release-engineering", "debugging", "automation"]
featured: false
canonical: "https://startaitools.com/posts/cosign-certificate-identity-reusable-github-workflow/"
---
Release jobs often sign their files with cosign, the signing tool from the Sigstore project. With each signature comes a short-lived certificate that says which GitHub workflow did the signing, and a verifier checks that name. If the signing step lives in a reusable workflow (one that other workflows call), it is easy to check for the wrong name and reject a perfectly good signature. If you sign or verify this way, you will be able to read both workflow names from a certificate and write a check that uses the right one.

## What broke

Our release workflow, `publish-all-packages.yml`, published 25 npm packages. It then called a shared workflow, `emit-publication-evidence.yml`, to sign a record of what was published. cosign signed the first record. The very next command, which verifies that signature, failed with `no matching CertificateIdentity found` and this detail:

```text
expected SAN value ".../publish-all-packages.yml@refs/heads/main", got ".../emit-publication-evidence.yml@refs/heads/main"
```

SAN (Subject Alternative Name) is the certificate field that holds the signer's name. Both paths are shortened here; the [full log](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/52208204019) has them. The packages were already on npm when the check failed, so the release had shipped with no signed record.

The cost lasted much longer than one run. The faulty identity line entered the workflow on 2026-08-26. No signed publication manifest (the file that collects those records) was attached to our evidence release until after the fix merged on 2026-12-27, about four months later. Not every missing manifest comes from this bug. An earlier run with 35 packages crashed before signing, for a different reason: the step that builds the software bill of materials (SBOM).

## Why the check failed

Keyless signing means cosign gets a short-lived certificate from Fulcio, the Sigstore certificate authority, using the job's GitHub identity token. No stored key is involved. The SAN in that certificate is the identity cosign checks.

For a reusable workflow, the SAN names the file that holds the signing job. That is the called file, not the caller. You can read this from any bundle written with `--new-bundle-format`:

```bash
jq -r '.verificationMaterial.certificate.rawBytes' file.sigstore.json \
  | base64 -d | openssl x509 -inform der -noout -text \
  | grep -A1 -E 'Alternative Name|57264\.1\.18'
```

On a bundle we later published, that shows both names in one certificate:

- SAN: `.../emit-publication-evidence.yml@refs/heads/main`, the file that signed
- Build Config URI (`1.3.6.1.4.1.57264.1.18`): `.../publish-all-packages.yml@refs/heads/main`, the workflow that started the build

This is documented. Fulcio takes the SAN from the token's [`job_workflow_ref` claim](https://github.com/sigstore/fulcio/blob/main/docs/oidc.md), and the Build Config URI from [`workflow_ref`](https://github.com/sigstore/fulcio/blob/main/docs/oid-info.md), the workflow that started the run.

The bug was in how the sign step built its identity string:

```bash
identity="https://github.com/${GITHUB_WORKFLOW_REF}"
```

GitHub's documentation says that inside a reusable workflow the `github` context ["is always associated with the caller workflow"](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations). `GITHUB_WORKFLOW_REF` follows the same rule, so here it named `publish-all-packages.yml`. The check compared the caller with a SAN that holds the called file, so the two could never match. The same wrong name also went into the manifest as the signer that readers should verify against.

## The identity that passes

Name the called file outright. All five workflows that call it use a local path, `uses: ./.github/workflows/emit-publication-evidence.yml`. Caller and called file therefore share one repository and one ref:

```bash
identity="https://github.com/${GITHUB_REPOSITORY}/.github/workflows/emit-publication-evidence.yml@${GITHUB_REF}"
issuer="https://token.actions.githubusercontent.com"
cosign verify-blob --new-bundle-format --bundle "$sig" \
  --certificate-identity "$identity" \
  --certificate-oidc-issuer "$issuer" "$bundle"
```

That holds only for local calls. When another repository calls the workflow, `GITHUB_REPOSITORY` and `GITHUB_REF` describe the caller, and the string goes wrong. GitHub documents a general form, [`job.workflow_ref`](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts), which names the file that defines the current job. We did not use or test it, and it is not available on GitHub Enterprise Server.

A regular expression that accepts any workflow in the repository would also have passed. We kept the exact name because it is stricter.

## The gap an exact name leaves

An exact SAN match pins the file but not the repository that called it. Two repositories that call the same public reusable workflow at the same ref get the same SAN. The calling repository sits in a separate certificate field, and cosign has a flag for it:

```bash
--certificate-github-workflow-repository jeremylongshore/tons-of-skills-marketplace
```

Run with cosign v2.4.1 against one of our published bundles, the check passed with our repository name. With another name it failed and printed both the expected and the actual repository. The merged fix does not pass this flag. It only checks a signature the same job has just made, so the gap matters to whoever verifies the file later.

## What the test proved

The fix came with a test. It pulls the run text of the two real workflow steps and executes it with bash. Stand-in `cosign` and `node` programs come first on PATH. `GITHUB_WORKFLOW_REF` is set to the caller. The stand-in `cosign` accepts verification only when the identity matches the expected signer. The test fails on the old workflow and passes on the new one.

The limit is that the stand-in encodes our understanding of what Sigstore does. It shows that the script passes the right name. It cannot show what Sigstore actually issues. The PR therefore listed signing, verification and the upload as unproven until the next real publish.

## The first real publish

The fix merged at 20:37 local time on 2026-12-27. The [next real run](https://github.com/jeremylongshore/tons-of-skills-marketplace/actions/runs/52211941894) started at 20:46 and all of its jobs passed. The first publication manifest was attached at 20:55, with 28 signed rows: 25 packages and 3 required checks. Four more bulk runs attached manifests that evening.

A later local check of one published bundle agreed. Naming the caller's workflow gave the same error as CI. Naming the called file gave `Verified OK`.

The fix did not repair the past. The 25 packages from the failed run still had no signed record when the fix merged, and rerunning that run would use the old workflow.

The fix is in [pull request 2047](https://github.com/jeremylongshore/tons-of-skills-marketplace/pull/2047).

## Use this

- Build `--certificate-identity` from the called file's path. Use `GITHUB_REPOSITORY` and `GITHUB_REF` only when caller and called file share a repository and ref.
- When you verify someone's published signature, add `--certificate-github-workflow-repository`, so a signature from another repository's call to the same file is rejected.
- Before you hard-code an identity, print a real certificate with the command above and copy the SAN from it.

## Related Posts

- [Release ordering when npm publish cannot be undone](https://startaitools.com/posts/create-github-release-before-npm-publish/)
- [Testing the packed npm tarball instead of the repository](https://startaitools.com/posts/npm-files-allowlist-module-not-found-test-tarball/)
