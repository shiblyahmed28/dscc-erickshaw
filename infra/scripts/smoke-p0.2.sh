#!/usr/bin/env bash
# P0.2 smoke test: backend, worker, beat, health, docs, error envelope, celery.
# Needs the stack started with COMPOSE_PROFILES=backend (make up). Non-zero exit on any failure.
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=infra/scripts/lib-env.sh
. infra/scripts/lib-env.sh
load_env .env || exit 1
resolve_ports

G=$'\033[32m'; R=$'\033[31m'; N=$'\033[0m'; FAILS=0
pass() { echo "${G}PASS${N} $1"; }
fail() { echo "${R}FAIL${N} $1"; FAILS=$((FAILS+1)); }
DC="docker compose --profile backend"
BASE="http://localhost:${CITIZEN_PORT}"

# wait for backend/worker/beat to be healthy (up to SMOKE_WAIT s)
deadline=$(( $(date +%s) + ${SMOKE_WAIT:-180} ))
while :; do
  pending=0
  for s in backend worker beat; do
    [ "$($DC ps --format '{{.Service}} {{.Health}}' | awk -v s="$s" '$1==s{print $2}')" = "healthy" ] || pending=1
  done
  [ "$pending" = 0 ] && break
  [ "$(date +%s)" -ge "$deadline" ] && break
  sleep 3
done

for s in backend worker beat; do
  st=$($DC ps --format '{{.Service}} {{.Health}}' | awk -v s="$s" '$1==s{print $2}')
  [ "$st" = "healthy" ] && pass "service $s healthy" || fail "service $s healthy (got '${st:-not running}')"
done

health=$(curl -s "$BASE/api/v1/health/")
for c in database redis s3 keycloak celery; do
  st=$(echo "$health" | python3 -c "import sys,json; print(json.load(sys.stdin)['checks']['$c']['status'])" 2>/dev/null)
  [ "$st" = "ok" ] && pass "health: $c ok" || fail "health: $c ok (got '${st:-no response}')"
done
ov=$(echo "$health" | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])" 2>/dev/null)
case "$ov" in ok|degraded) pass "health overall $ov";; *) fail "health overall (got '${ov:-no response}')";; esac

code=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/docs/")
[ "$code" = 200 ] && pass "/api/docs/ 200" || fail "/api/docs/ 200 (got $code)"

hdr=$(curl -s -D - -o /tmp/smoke-p02-404.json -H 'X-Request-ID: smoke-p02' "$BASE/api/v1/does-not-exist/")
typ=$(python3 -c "import json; d=json.load(open('/tmp/smoke-p02-404.json')); print(d['type'], d['request_id'])" 2>/dev/null)
rm -f /tmp/smoke-p02-404.json
[ "$typ" = "not_found smoke-p02" ] && echo "$hdr" | grep -qi '^x-request-id: smoke-p02' \
  && pass "unknown API path -> not_found envelope, request_id matches header" \
  || fail "unknown API path envelope (got '$typ')"

code=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/admin/login/")
[ "$code" = 200 ] && pass "/admin/login/ 200" || fail "/admin/login/ 200 (got $code)"

out=$($DC exec -T backend celery -A config inspect ping --timeout 5 2>&1)
echo "$out" | grep -q pong && pass "celery ping -> pong" || fail "celery ping -> pong"

echo; [ "$FAILS" -eq 0 ] && echo "${G}ALL CHECKS PASSED${N}" || { echo "${R}$FAILS CHECK(S) FAILED${N}"; exit 1; }
