#!/usr/bin/env bash
# Runs prettier for the **homepage** files (H1) — the homepage has no npm package of its own,
# so the frontend container is used as the **prettier binary**: the repository root is mounted
# read-only at `/repo` and the files are checked from there.
#
# `docker compose run` (not `exec`): `exec` cannot mount a volume, and the homepage is not in
# the container's `/app` — it is a separate tree.
#
# Skips with a warning when the container is not running; CI (P0.5) is the hard gate.
set -euo pipefail
cd "$(dirname "$0")/../.."
DCA="docker compose --profile backend --profile frontend"
if ! $DCA ps --status running --services 2>/dev/null | grep -qx frontend; then
  echo "pre-commit: frontend container not running, skipping the homepage check (start it: make up)" >&2
  exit 0
fi
files=()
for f in "$@"; do
  case "$f" in
    homepage/*.js|homepage/*.json|homepage/*.css) files+=("/repo/$f") ;;
  esac
done
# The count is checked with `${#files[@]}` and not with an array test, so an empty array is
# safe under `set -u` (bash 4.3 and older refuse to expand an empty array under `set -u`).
if [ "${#files[@]}" -eq 0 ]; then
  exit 0
fi
exec $DCA run --rm -T \
  -v "$PWD:/repo:ro" \
  -w /repo \
  frontend npx --yes prettier --check "${files[@]}"
