#!/usr/bin/env bash
# Runs prettier/eslint for staged frontend files inside the running frontend container
# (the toolchain lives there). Skips with a warning when the container is not running;
# CI (P0.5) is the hard gate. Usage: pre-commit-frontend.sh prettier|eslint <files...>
set -euo pipefail
cd "$(dirname "$0")/../.."
tool="$1"; shift
DCA="docker compose --profile backend --profile frontend"
if ! $DCA ps --status running --services 2>/dev/null | grep -qx frontend; then
  echo "pre-commit: frontend container not running, skipping $tool (start it: make up)" >&2
  exit 0
fi
files=()
for f in "$@"; do files+=("${f#frontend/}"); done
[ "${#files[@]}" -gt 0 ] || exit 0
case "$tool" in
  prettier) exec $DCA exec -T frontend npx prettier --check "${files[@]}" ;;
  eslint)   exec $DCA exec -T frontend npx eslint --max-warnings=0 "${files[@]}" ;;
  *) echo "unknown tool $tool" >&2; exit 2 ;;
esac
