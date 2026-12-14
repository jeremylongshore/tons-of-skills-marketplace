#!/usr/bin/env bash
# Install the generated skill redirect block into the existing Caddy fragment.
# Run as root on the tonsofskills.com VPS after the matching static release is live.
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
CHECK_ONLY=0
if [[ ${1:-} == "--check" ]]; then
  CHECK_ONLY=1
  shift
fi
# With no SOURCE argument (the deploy path), install every generated fragment the repository
# owns, in a fixed order: the Snowflake v2 skill tombstones, then the retired-path map.
DEFAULT_SOURCES=("$SCRIPT_DIR/snowflake-v2-redirects.caddy" "$SCRIPT_DIR/retired-path-redirects.caddy")
if [[ -n ${1:-} ]]; then
  SOURCES=("$1")
else
  SOURCES=("${DEFAULT_SOURCES[@]}")
fi
TARGET=${2:-/etc/caddy/tonsofskills-redirects.caddy}
MAIN_CONFIG=${3:-/etc/caddy/Caddyfile}
BEGIN_MARKER='# BEGIN tons-of-skills generated skill redirects'
END_MARKER='# END tons-of-skills generated skill redirects'

if [[ $CHECK_ONLY -eq 0 && ${EUID} -ne 0 ]]; then
  echo "install-skill-redirects: must run as root" >&2
  exit 77
fi
for path in "${SOURCES[@]}" "$TARGET" "$MAIN_CONFIG"; do
  [[ -f "$path" ]] || { echo "install-skill-redirects: missing file: $path" >&2; exit 66; }
done

TMP_DIR=$(mktemp -d)
BACKUP="${TARGET}.bak.$(date -u +%Y%m%dT%H%M%SZ)"
INSTALLED=0

cleanup() {
  rm -rf -- "$TMP_DIR"
}
rollback_on_error() {
  local status=$?
  set +e
  if [[ $INSTALLED -eq 1 && -f "$BACKUP" ]]; then
    cp --preserve=mode,ownership,timestamps -- "$BACKUP" "$TARGET"
    # Reload only a configuration that validates. If the restored file does not validate,
    # leave the running Caddy process on its last good in-memory config and fail loudly.
    if sudo -n -u caddy caddy validate --config "$MAIN_CONFIG" >/dev/null 2>&1; then
      systemctl reload caddy
      echo "install-skill-redirects: rolled back to $BACKUP" >&2
    else
      echo "install-skill-redirects: CRITICAL: restored $BACKUP does not validate; NOT reloading Caddy." >&2
      echo "install-skill-redirects: the running process keeps its last good config; fix $TARGET by hand before any reload." >&2
      cleanup
      exit 70
    fi
  fi
  cleanup
  exit "$status"
}
# Keep only the newest REDIRECT_BACKUP_KEEP timestamped backups of TARGET. Every deploy writes
# one, and nothing removed them: by 2026-12-11 /etc/caddy held 198 of them (intent-os D239
# census). Only exact "<TARGET>.bak.<UTC stamp>" names are considered; anything else is left
# alone. Runs after a successful reload, and a pruning problem never fails the deploy.
prune_backups() {
  local keep=${REDIRECT_BACKUP_KEEP:-10} old
  [[ $keep =~ ^[0-9]+$ ]] && (( keep >= 1 )) || keep=10
  find "$(dirname -- "$TARGET")" -maxdepth 1 -type f \
       -name "$(basename -- "$TARGET").bak.[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]T[0-9][0-9][0-9][0-9][0-9][0-9]Z" \
       -printf '%f\n' 2>/dev/null | sort | head -n "-$keep" | while IFS= read -r old; do
    rm -f -- "$(dirname -- "$TARGET")/$old" || true
  done
  return 0
}
trap cleanup EXIT
trap rollback_on_error ERR

SOURCE="$TMP_DIR/generated.caddy"
cat -- "${SOURCES[@]}" > "$SOURCE"

python3 - "$TARGET" "$TMP_DIR/base.caddy" "$BEGIN_MARKER" "$END_MARKER" <<'PY'
import sys
from pathlib import Path

source, output, begin, end = sys.argv[1:]
lines = Path(source).read_text(encoding="utf-8").splitlines()
kept = []
inside = False
seen_begin = seen_end = 0
for line in lines:
    if line == begin:
        if inside:
            raise SystemExit("nested generated redirect marker")
        inside = True
        seen_begin += 1
        continue
    if line == end:
        if not inside:
            raise SystemExit("unmatched generated redirect end marker")
        inside = False
        seen_end += 1
        continue
    if not inside:
        kept.append(line)
if inside or seen_begin != seen_end or seen_begin > 1:
    raise SystemExit("malformed generated redirect marker pair")
Path(output).write_text("\n".join(kept).rstrip() + "\n", encoding="utf-8")
PY

MATCHER_ID='@(redir[0-9]+|retired[0-9a-f]+)'
grep -oE "$MATCHER_ID" "$TMP_DIR/base.caddy" | sort -u > "$TMP_DIR/existing.ids" || true
grep -oE "$MATCHER_ID" "$SOURCE" | sort -u > "$TMP_DIR/new.ids" || true
DUPLICATES=$(grep -oE "^$MATCHER_ID" "$SOURCE" | sort | uniq -d)
if [[ -n "$DUPLICATES" ]]; then
  echo "install-skill-redirects: duplicate generated matcher(s): $DUPLICATES" >&2
  exit 65
fi
COLLISIONS=$(comm -12 "$TMP_DIR/existing.ids" "$TMP_DIR/new.ids")
if [[ -n "$COLLISIONS" ]]; then
  echo "install-skill-redirects: matcher collision(s): $COLLISIONS" >&2
  exit 65
fi

{
  cat "$TMP_DIR/base.caddy"
  echo "$BEGIN_MARKER"
  cat "$SOURCE"
  echo "$END_MARKER"
} > "$TMP_DIR/candidate.caddy"

# Caddy resolves a relative `import` against the directory of the file that contains it.
# The candidate main configuration is written to a scratch directory, so mirror the real
# configuration directory beside it with symlinks. Without the mirror, a fragment that another
# site imports by relative path (`import result-links.caddy`) is reported missing and a valid
# configuration is rejected, which fails every deploy until the import is rewritten.
CONFIG_MIRROR="$TMP_DIR/config"
mkdir -- "$CONFIG_MIRROR"
MAIN_DIR=$(cd -- "$(dirname -- "$MAIN_CONFIG")" && pwd)
MAIN_NAME=$(basename -- "$MAIN_CONFIG")
for entry in "$MAIN_DIR"/* "$MAIN_DIR"/.[!.]*; do
  [[ -e "$entry" || -L "$entry" ]] || continue
  name=$(basename -- "$entry")
  # The candidate replaces the main configuration; it is always named Caddyfile so Caddy
  # selects the Caddyfile adapter whatever the live file is called.
  [[ "$name" == "$MAIN_NAME" || "$name" == "Caddyfile" ]] && continue
  ln -s -- "$entry" "$CONFIG_MIRROR/$name"
done

python3 - "$MAIN_CONFIG" "$TARGET" "$TMP_DIR/candidate.caddy" "$CONFIG_MIRROR/Caddyfile" <<'PY'
import sys
from pathlib import Path

main, target, candidate, output = sys.argv[1:]
text = Path(main).read_text(encoding="utf-8")
needle = f"import {target}"
if text.count(needle) != 1:
    raise SystemExit(f"expected exactly one {needle!r} in main Caddyfile")
Path(output).write_text(text.replace(needle, f"import {candidate}"), encoding="utf-8")
PY

# Parse the complete configuration against the candidate import before touching live state.
caddy adapt --config "$CONFIG_MIRROR/Caddyfile" >/dev/null
if [[ $CHECK_ONLY -eq 1 ]]; then
  echo "install-skill-redirects: candidate valid; sha256=$(sha256sum "$TMP_DIR/candidate.caddy" | awk '{print $1}')"
  exit 0
fi
cp --preserve=mode,ownership,timestamps -- "$TARGET" "$BACKUP"
install -o root -g root -m 0644 "$TMP_DIR/candidate.caddy" "$TMP_DIR/target.next"
mv -f -- "$TMP_DIR/target.next" "$TARGET"
INSTALLED=1

# Validate as the service user so Caddy can open its configured log writers.
sudo -n -u caddy caddy validate --config "$MAIN_CONFIG" >/dev/null
systemctl reload caddy
INSTALLED=0
trap - ERR
prune_backups

echo "install-skill-redirects: installed=$(sha256sum "$TARGET" | awk '{print $1}') backup=$BACKUP"
