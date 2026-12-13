#!/usr/bin/env bash
# Local verification, in two sizes.
#
#   ./scripts/quick-test.sh            checks that apply to what you changed (seconds)
#   ./scripts/quick-test.sh --explain  what would run for your change, and why
#   ./scripts/quick-test.sh --full     install, build the packages (not the site), lint,
#                                      then every applicable check including the slow ones
#
# Anything after the first form is passed to `pnpm run check:changed`
# (scripts/ci/check-changed.mjs), which decides what applies from
# scripts/ci/change-impact.json.
#
# This script exits non-zero when a check fails. It does not downgrade a
# failure to a warning, and it does not run the whole-corpus validator: the
# corpus carries known, ratcheted debt, so a raw corpus run fails on a clean
# checkout and tells you nothing about your change. CI holds that debt with
# ratchets; the --full path runs the same ratchets.

set -euo pipefail

cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"

node scripts/check-node-version.mjs

if [ "${1:-}" != "--full" ]; then
  exec node scripts/ci/check-changed.mjs "$@"
fi
shift

if ! command -v pnpm >/dev/null; then
  echo "pnpm not found. Install it with: corepack enable pnpm (https://pnpm.io/installation)" >&2
  exit 1
fi

# One directory per run, so two sessions never overwrite each other's logs.
logs="$(mktemp -d "${TMPDIR:-/tmp}/quick-test.XXXXXX")"
failed=0

step() {
  local name="$1"
  shift
  local started=$SECONDS
  if "$@" >"$logs/$name.log" 2>&1; then
    printf 'PASS %4ss %s\n' "$((SECONDS - started))" "$name"
  else
    printf 'FAIL %4ss %s\n' "$((SECONDS - started))" "$name"
    echo "  Reproduce: $*"
    echo "  Full output: $logs/$name.log"
    tail -n 20 "$logs/$name.log" | sed 's/^/  | /'
    failed=1
  fi
}

step install pnpm install --frozen-lockfile
# The site build takes minutes and has its own CI job; build everything else.
step build pnpm --filter '!marketplace' build
step lint pnpm lint

if [ "$failed" -ne 0 ]; then
  echo
  echo "FAILED before the changed-scope checks ran. Logs: $logs"
  exit 1
fi

node scripts/ci/check-changed.mjs --slow "$@"
