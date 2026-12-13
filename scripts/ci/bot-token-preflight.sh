#!/usr/bin/env bash
# Check BOT_PR_TOKEN before a job pushes a branch and opens a pull request
# with it.
#
# Why this exists: these jobs must not fall back to the built-in token. A pull
# request opened with the built-in token starts no required checks, so it can
# never merge and nothing says why. Without this check an expired token fails
# later, at checkout, with a generic authentication error.
#
# Exit 0: the token works, or GitHub could not be asked (reported as a
#         warning, not as a pass; the job's own steps will fail if the token
#         is in fact bad).
# Exit 1: the token is missing, rejected, or cannot see this repository.
#
# The token is sent to curl on standard input, never on a command line, and is
# never printed.
set -euo pipefail

repo="${GITHUB_REPOSITORY:?GITHUB_REPOSITORY is required}"
api="${GITHUB_API_URL:-https://api.github.com}"
warn_days="${BOT_TOKEN_WARN_DAYS:-14}"
fix="Create a fine-grained token limited to ${repo} with contents and pull-requests write access, and save it as the BOT_PR_TOKEN repository secret."

if [ -z "${BOT_PR_TOKEN:-}" ]; then
  echo "::error title=BOT_PR_TOKEN is missing::The BOT_PR_TOKEN secret is not set or is empty. ${fix}"
  exit 1
fi

response=""
curl_status=0
response=$(printf 'Authorization: Bearer %s\n' "$BOT_PR_TOKEN" |
  curl --silent --show-error --max-time 20 --output /dev/null --dump-header - \
    --write-out 'preflight-status:%{http_code}\n' \
    --header @- \
    --header 'Accept: application/vnd.github+json' \
    "${api}/repos/${repo}" 2>/dev/null) || curl_status=$?

if [ "$curl_status" -ne 0 ]; then
  echo "::warning title=BOT_PR_TOKEN could not be checked::The request to GitHub failed (curl exit ${curl_status}). This is not a pass. Continuing; a bad token will fail the next step."
  exit 0
fi

status=$(printf '%s\n' "$response" | sed -n 's/^preflight-status:\([0-9][0-9][0-9]\).*$/\1/p' | tail -n 1)
expiry=$(printf '%s\n' "$response" | tr -d '\r' |
  sed -n 's/^[Gg][Ii][Tt][Hh][Uu][Bb]-[Aa]uthentication-[Tt]oken-[Ee]xpiration:[[:space:]]*//p' | tail -n 1)

case "$status" in
  200)
    echo "BOT_PR_TOKEN works for ${repo}."
    if [ -n "$expiry" ]; then
      if expiry_epoch=$(date -u -d "$expiry" +%s 2>/dev/null); then
        now_epoch=$(date -u +%s)
        days_left=$(((expiry_epoch - now_epoch) / 86400))
        if [ "$days_left" -lt "$warn_days" ]; then
          echo "::warning title=BOT_PR_TOKEN expires soon::BOT_PR_TOKEN expires in ${days_left} day(s) (${expiry}). ${fix}"
        else
          echo "It expires in ${days_left} day(s) (${expiry})."
        fi
      else
        echo "GitHub reports this expiry: ${expiry}"
      fi
    fi
    exit 0
    ;;
  401)
    echo "::error title=BOT_PR_TOKEN was rejected::GitHub answered 401: the token has expired or been revoked. ${fix}"
    exit 1
    ;;
  404)
    echo "::error title=BOT_PR_TOKEN cannot see this repository::GitHub answered 404 for ${repo}: the token is valid but was not granted this repository. ${fix}"
    exit 1
    ;;
  *)
    echo "::warning title=BOT_PR_TOKEN could not be checked::GitHub answered ${status:-nothing readable}. This is not a pass. Continuing; a bad token will fail the next step."
    exit 0
    ;;
esac
