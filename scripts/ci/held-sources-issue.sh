#!/usr/bin/env bash
# Keep one GitHub issue listing the external sources the weekly sync is holding for review.
# Needs GH_TOKEN, GITHUB_REPOSITORY, RUN_URL, QUARANTINED (count) and QUARANTINED_SOURCES (names).
# Names come from sources.yaml, which outside contributors edit, so they are only ever passed as
# data: never evaluated, and stripped to safe characters so they cannot mention or format.
# shellcheck disable=SC2016  # backticks here are literal markdown
set -euo pipefail

TITLE='External plugin sources held for review'
[[ "$QUARANTINED" =~ ^[0-9]+$ ]] || { echo "::error::QUARANTINED is not a number"; exit 1; }

number=$(gh issue list --repo "$GITHUB_REPOSITORY" --state open --app github-actions \
  --search "in:title \"$TITLE\"" --json number,title \
  --jq "[.[] | select(.title == \"$TITLE\")][0].number // empty")

if [ "$QUARANTINED" -eq 0 ]; then
  if [ -n "$number" ]; then
    gh issue close "$number" --repo "$GITHUB_REPOSITORY" --comment "No source is held any more ($RUN_URL)."
  fi
  exit 0
fi

names=$(printf '%s' "$QUARANTINED_SOURCES" | tr ',' '\n' | tr -cd 'A-Za-z0-9._\n-' | sed '/^$/d; s/.*/- `&`/')
body=$(printf '%s source(s) changed upstream since we last reviewed them. Our copies stay at the reviewed version until someone approves the change.\n\n%s\n\nTo approve: read the upstream diff, then run the sync workflow with `relock` set to the source name.\n\nLatest run: %s\n\nThis issue is updated by `scripts/ci/held-sources-issue.sh` and closes itself when nothing is held.\n' \
  "$QUARANTINED" "$names" "$RUN_URL")

if [ -n "$number" ]; then
  gh issue edit "$number" --repo "$GITHUB_REPOSITORY" --body "$body"
else
  gh issue create --repo "$GITHUB_REPOSITORY" --title "$TITLE" --body "$body"
fi
