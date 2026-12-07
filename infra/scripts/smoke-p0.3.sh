#!/usr/bin/env bash
# P0.3 smoke test: frontend container and the four apps through Nginx.
# Needs the stack started with the frontend profile (COMPOSE_PROFILES=backend,frontend make up).
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=infra/scripts/lib-env.sh
. infra/scripts/lib-env.sh
load_env .env || exit 1
resolve_ports
G=$'\033[32m'; R=$'\033[31m'; N=$'\033[0m'; FAILS=0
pass() { echo "${G}PASS${N} $1"; }
fail() { echo "${R}FAIL${N} $1"; FAILS=$((FAILS+1)); }
DC="docker compose --profile frontend"
BASE="http://localhost:${CITIZEN_PORT}"

deadline=$(( $(date +%s) + ${SMOKE_WAIT:-120} ))
while [ "$($DC ps --format '{{.Service}} {{.Health}}' | awk '$1=="frontend"{print $2}')" != "healthy" ] \
      && [ "$(date +%s)" -lt "$deadline" ]; do sleep 3; done
st=$($DC ps --format '{{.Service}} {{.Health}}' | awk '$1=="frontend"{print $2}')
[ "$st" = healthy ] && pass "service frontend healthy" || fail "service frontend healthy (got '${st:-not running}')"

for path in /officer/ /officer/applications /officer/xyz /citizen/ /field/ /officer/q/abc; do
  code=$(curl -s -o /tmp/smoke-p03.html -w '%{http_code}' "$BASE$path")
  if [ "$code" = 200 ] && grep -q 'id="root"' /tmp/smoke-p03.html; then pass "$path -> 200 app shell"
  else fail "$path -> 200 app shell (got $code)"; fi
done
rm -f /tmp/smoke-p03.html

loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$BASE/")
[ "$loc" = "302 $BASE/officer/" ] && pass "/ -> 302 /officer/ (port kept)" || fail "/ -> 302 /officer/ (got '$loc')"

code=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/@vite/client")
[ "$code" = 200 ] && pass "vite client reachable through nginx (HMR)" || fail "vite client through nginx (got $code)"

# HMR websocket handshake through nginx on 8080
wskey=$(head -c16 /dev/urandom | base64)
hs=$(curl -s -i -N --max-time 3 -H 'Connection: Upgrade' -H 'Upgrade: websocket' -H 'Sec-WebSocket-Version: 13' \
  -H "Sec-WebSocket-Key: $wskey" -H 'Sec-WebSocket-Protocol: vite-hmr' "$BASE/__hmr?token=x" 2>/dev/null | head -1)
echo "$hs" | grep -q '101' && pass "HMR websocket upgrade (101) through nginx" || fail "HMR websocket upgrade (got '${hs:-none}')"

code=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/api/v1/health/live/")
[ "$code" = 200 ] && pass "/api/ still routed to backend" || fail "/api/ routing (got $code)"

echo; [ "$FAILS" -eq 0 ] && echo "${G}ALL CHECKS PASSED${N}" || { echo "${R}$FAILS CHECK(S) FAILED${N}"; exit 1; }
