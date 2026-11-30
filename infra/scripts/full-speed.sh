#!/usr/bin/env bash
# Run a command with the CPU in performance mode for as long as it runs; the profile you had
# comes back afterwards. On battery, with FULL_SPEED=0, or without power-profiles-daemon (a
# server, CI, macOS) the command runs unchanged. The command's exit code is passed on.
set -euo pipefail

on_mains() {
  local supply found=0
  for supply in /sys/class/power_supply/*; do
    [ "$(cat "$supply/type" 2>/dev/null || true)" = "Mains" ] || continue
    found=1
    [ "$(cat "$supply/online" 2>/dev/null || true)" = "1" ] && return 0
  done
  [ "$found" -eq 0 ] # a desktop may report no mains supply at all
}

if [ "${FULL_SPEED:-1}" = "1" ] && command -v powerprofilesctl >/dev/null 2>&1; then
  if ! on_mains; then
    echo "full-speed: on battery, the power mode is left as it is" >&2
  elif powerprofilesctl list 2>/dev/null | grep -q 'performance:'; then
    echo "full-speed: $(nproc) CPU threads, performance mode for this run" >&2
    exec powerprofilesctl launch --profile performance --reason "dscc tests" -- "$@"
  fi
fi
exec "$@"
