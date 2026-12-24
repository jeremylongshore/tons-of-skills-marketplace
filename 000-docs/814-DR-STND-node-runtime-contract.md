<!-- doc-class: record -->

# Repository Node.js Runtime Contract

Status: active

## Full-repository contract

Repository-level development and verification commands require Node.js
`>=22.23.4`. This floor is required by the Astro dependency used by the
`marketplace/` build: astro 7.4 and its `@astrojs/prism` and `@astrojs/telemetry`
dependencies declare `>=22.23.4`. The floor was `22.12.0` until 2026-12-23, when
astro moved from 7.3.3 to 7.4.7 to take the fixes for GHSA-mh32-jxcr-mh9f and
GHSA-r3h5-4585-7x3w, which exist only in 7.4.x. `.node-version` is the single source for the tested minimum, and
`scripts/check-node-version.mjs` is the dependency-free preflight used before
repository-level build, test, lint, typecheck, verification, development, and
quick-test paths.

The full-repository entry points are:

- `pnpm build` (includes the Astro marketplace build through the workspace)
- `pnpm test`, `pnpm typecheck`, `pnpm lint`, and `pnpm run verify`
- `./scripts/quick-test.sh`
- CI jobs that install the root workspace or build/generated-content surfaces
- `cd marketplace && npm run build`

These paths should use the `.node-version` runtime or an equivalent Node.js
22.23.4+ setup.

The production deploy is the exception that matters most: `deploy-vps.yml` runs
the marketplace build on the VPS host itself, under that host's system Node (a
NodeSource package), not under the runner's `setup-node`. Raising this floor
therefore requires the VPS to run a Node release at or above it first; check
with `ssh intentsolutions node --version`. On 2026-12-23 #2022 raised the floor
while the VPS ran 22.22.2, the preflight refused the host build, and #2023
reverted it until the VPS moved to 22.24.0.

CI jobs that run repository-wide commands or build or install the marketplace
use the maintained Node 22 line. Using the moving LTS line in CI keeps security
patches current while the engine and preflight preserve the explicit `22.23.4`
compatibility floor. Those jobs invoke the preflight explicitly after Node setup;
package lifecycle hooks provide a second boundary for guarded root and marketplace
build commands. Marketplace-local commands without a matching lifecycle hook are
not independently guarded and must not be added to a full-repository CI lane
without an explicit preflight step.

Focused CI lanes may remain on Node 20 when they install only a filtered
package/tooling slice and do not build or install the marketplace:
`validate-plugins`'s validation-scripts, package-manager, CLI smoke, codeblock
syntax, CODEOWNERS, and document-governance checks; the CLI compatibility
matrix; and package-publish lanes. This is deliberate scope preservation, not
a second full-repository contract.

This is a permission, not a description of the current state. When GitHub
retired the `node20` action runtime, #1554 and #1558 moved every hosted lane to
Node 22, so no lane runs Node 20 today. Since #1569 `packages/cli` declares
`>=22.0.0` and its compatibility matrix tests Node 22 and 24, so no lane
exercises a line older than 22.

## Narrower compatibility matrices

The repository contains independently consumable packages and focused CI
jobs with lower runtime declarations. Those declarations remain intentional:

| Surface                                                             | Supported Node line | Boundary                                 |
| ------------------------------------------------------------------- | ------------------- | ---------------------------------------- |
| `packages/cli`                                                      | `>=22.0.0`          | Package-local CLI runtime/build contract |
| `packages/plugin-validator`                                         | `>=14.0.0`          | Package-local validator contract         |
| `plugins/mcp/a2a-client` and `plugins/mcp/databricks-workspace-mcp` | `>=20.0.0`          | Package-local MCP runtime contracts      |

Lowering the root engine or changing these package-local floors would be a
different compatibility decision. A package-local command can continue to
use its own declared floor when it does not enter the repository build or
verification path.

## Failure behavior

The preflight exits nonzero before any guarded repository command when the
active Node version is below `22.23.4`. Its message names both the actual
version and the required minimum, and points to `.node-version` for recovery.

Plain filtered dependency installation is intentionally not a guarded
repository command: the CLI compatibility matrix installs only the CLI slice
under its lower declared runtime. The root engine warning still exposes the
mismatch, and every command that can enter the marketplace build fails closed.
