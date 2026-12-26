#!/usr/bin/env bash
# Waits until every app and infra service of the dev stack is healthy (or the one-shot has exited 0).
# Fails clearly when a service is missing, so `make ci` can never pass against a stack that is down.
# Usage: infra/scripts/wait-healthy.sh   (WAIT_TIMEOUT seconds, default 300)
set -uo pipefail
cd "$(dirname "$0")/../.."
DCA="docker compose --profile backend --profile frontend"
SERVICES=(db keycloak-db redis minio mailpit keycloak nginx backend ride-rt worker beat frontend)
deadline=$(( $(date +%s) + ${WAIT_TIMEOUT:-300} ))

status_of() { $DCA ps --format '{{.Service}} {{.State}} {{.Health}}' | awk -v s="$1" '$1==s{print $2" "$3; exit}'; }

while :; do
  pending=()
  for s in "${SERVICES[@]}"; do
    st="$(status_of "$s")"
    [ "$st" = "running healthy" ] || pending+=("$s (${st:-missing})")
  done
  if [ "${#pending[@]}" -eq 0 ]; then echo "wait-healthy: all ${#SERVICES[@]} services healthy"; exit 0; fi
  if [ "$(date +%s)" -ge "$deadline" ]; then
    echo "wait-healthy: timed out waiting for: ${pending[*]}" >&2
    echo "wait-healthy: start the stack first with: make up" >&2
    exit 1
  fi
  sleep 3
done
