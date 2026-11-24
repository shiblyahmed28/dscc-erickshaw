#!/usr/bin/env bash
# Run on the VM BEFORE deploying a second copy next to an existing one (DEPLOY.md §11).
#   infra/scripts/preflight-ports.sh 9080 9443            ports the new copy will publish (must be free)
#   PROJECT=dscc-b infra/scripts/preflight-ports.sh 9080 9443
# Fails (exit 1) when a port is already listening, or when the Compose project name already has
# containers or volumes (that would mean you are about to reuse the old deployment's data).
# It only reads: nothing is started, stopped or changed.
set -uo pipefail
PROJECT="${PROJECT:-dscc-b}"
bad=0
[ "$#" -gt 0 ] || { echo "usage: $0 PORT [PORT...]" >&2; exit 2; }
for port in "$@"; do
  if ss -ltn "sport = :$port" 2>/dev/null | tail -n +2 | grep -q .; then
    echo "BUSY  tcp/$port is already in use:"; ss -ltnp "sport = :$port" 2>/dev/null | tail -n +2 | sed 's/^/        /'; bad=1
  else
    echo "free  tcp/$port"
  fi
done
if docker ps -a --filter "label=com.docker.compose.project=$PROJECT" --format '{{.Names}}' | grep -q .; then
  echo "TAKEN project '$PROJECT' already has containers: pick another COMPOSE_PROJECT_NAME"; bad=1
else
  echo "free  project name '$PROJECT' (no containers)"
fi
if docker volume ls --format '{{.Name}}' | grep -q "^${PROJECT}_"; then
  echo "TAKEN project '$PROJECT' already has volumes: pick another COMPOSE_PROJECT_NAME"; bad=1
else
  echo "free  project name '$PROJECT' (no volumes)"
fi
echo
echo "Already running on this machine (left untouched):"
docker ps --format '  {{.Names}}  {{.Ports}}' | head -30
[ "$bad" = 0 ] && echo "preflight: OK to deploy" || { echo "preflight: FIX THE ABOVE FIRST" >&2; exit 1; }
