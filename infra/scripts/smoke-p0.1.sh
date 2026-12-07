#!/usr/bin/env bash
# P0.1 smoke test: proves the infra stack works. Non-zero exit on any failure.
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=infra/scripts/lib-env.sh
. infra/scripts/lib-env.sh
load_env .env || exit 1
resolve_ports

G=$'\033[32m'; R=$'\033[31m'; N=$'\033[0m'; FAILS=0
pass() { echo "${G}PASS${N} $1"; }
fail() { echo "${R}FAIL${N} $1"; FAILS=$((FAILS+1)); }
check() { local d="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$d"; else fail "$d"; fi; }
DC="docker compose"
BIND="${BIND_HOST:-127.0.0.1}"

# 0. wait (up to SMOKE_WAIT seconds, default 240) for every infra service to become healthy,
#    so the test is reliable right after `make up` (Keycloak needs 60-90 s).
deadline=$(( $(date +%s) + ${SMOKE_WAIT:-240} ))
while :; do
  pending=0
  for s in db keycloak-db redis minio mailpit keycloak nginx; do
    [ "$($DC ps --format '{{.Service}} {{.Health}}' | awk -v s="$s" '$1==s{print $2}')" = "healthy" ] || pending=1
  done
  [ "$pending" = 0 ] && break
  [ "$(date +%s)" -ge "$deadline" ] && break
  sleep 3
done

# 1. service health
for s in db keycloak-db redis minio mailpit keycloak nginx; do
  st=$($DC ps --format '{{.Service}} {{.Health}}' | awk -v s="$s" '$1==s{print $2}')
  [ "$st" = "healthy" ] && pass "service $s healthy" || fail "service $s healthy (got '${st:-none}')"
done
code=$($DC ps -a --format '{{.Service}} {{.ExitCode}} {{.State}}' | awk '$1=="minio-init"{print $2" "$3}')
[ "$code" = "0 exited" ] && pass "minio-init exited 0" || fail "minio-init exited 0 (got '$code')"

# 2. postgres extensions
check "postgis_full_version()" $DC exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT postgis_full_version();"
for e in btree_gist pg_trgm unaccent; do
  r=$($DC exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT 1 FROM pg_extension WHERE extname='$e'" 2>/dev/null | tr -d '[:space:]')
  [ "$r" = "1" ] && pass "extension $e" || fail "extension $e"
done

# 3. redis
r=$($DC exec -T redis redis-cli PING 2>/dev/null | tr -d '[:space:]')
[ "$r" = "PONG" ] && pass "redis PING" || fail "redis PING"

# 4. minio: bucket private; app user can use only its bucket
check "minio bucket ${S3_BUCKET} exists (root)" $DC run --rm --no-deps -T --entrypoint bash minio-init -c \
  'mc alias set l http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null && mc ls "l/$S3_BUCKET"'
c=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:${MINIO_API_PORT}/${S3_BUCKET}/anything")
[ "$c" = "403" ] && pass "minio anonymous access denied (403)" || fail "minio anonymous access denied (got $c)"
check "app S3 user can write, read, delete in ${S3_BUCKET} and is denied elsewhere" $DC run --rm --no-deps -T --entrypoint bash minio-init -c '
  set -e
  mc alias set app http://minio:9000 "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null
  echo smoke | mc pipe "app/$S3_BUCKET/smoke.txt" >/dev/null
  [ "$(mc cat "app/$S3_BUCKET/smoke.txt")" = smoke ]
  mc rm "app/$S3_BUCKET/smoke.txt" >/dev/null
  if mc mb app/smoke-forbidden-bucket >/dev/null 2>&1; then exit 1; fi
  if mc admin info app >/dev/null 2>&1; then exit 1; fi'

# 5. keycloak
c=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:${KEYCLOAK_HOST_PORT}/realms/master/.well-known/openid-configuration)
[ "$c" = "200" ] && pass "keycloak OIDC discovery 200" || fail "keycloak OIDC discovery (got $c)"

# 6. mailpit
c=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:${MAILPIT_UI_PORT}/api/v1/info)
[ "$c" = "200" ] && pass "mailpit API 200" || fail "mailpit API (got $c)"

# 7. nginx
[ "$(curl -s http://localhost:${CITIZEN_PORT}/healthz)" = "ok" ] && pass "nginx /healthz ok" || fail "nginx /healthz"
# P0.3 replaced the placeholder page: / redirects to the officer app (frontend itself is checked in smoke-p0.3).
[ "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' http://localhost:${CITIZEN_PORT}/)" = "302 http://localhost:${CITIZEN_PORT}/officer/" ] \
  && pass "nginx / redirects to /officer/" || fail "nginx / redirects to /officer/"

# 8. mail through Mailpit arrives
tag="smoke-$(date +%s)"
if EMAIL_MODE=mailpit bash infra/scripts/mail-test.sh "$tag@example.com" >/dev/null 2>&1 \
   && sleep 1 && curl -s http://localhost:${MAILPIT_UI_PORT}/api/v1/messages | grep -q "$tag@example.com"; then
  pass "test mail delivered to Mailpit"
else fail "test mail delivered to Mailpit"; fi

# 9. optional Gmail
if [ "${EMAIL_MODE:-}" = "gmail" ] && [ -n "${SMOKE_GMAIL_TO:-}" ]; then
  out=$(bash infra/scripts/mail-test.sh "$SMOKE_GMAIL_TO" 2>&1) && pass "gmail send to $SMOKE_GMAIL_TO" || echo "INFO gmail send failed: $out"
else echo "SKIP gmail send (needs EMAIL_MODE=gmail and SMOKE_GMAIL_TO)"; fi

# 10. port exposure matches the design
# `docker compose port` exits 0 and prints ":0" (or nothing) for a port with no host mapping.
published() { local o; o=$($DC port "$@" 2>/dev/null); [ -n "$o" ] && [ "$o" != ":0" ]; }
for spec in "redis 6379" "keycloak-db 5432" "mailpit 1025"; do
  set -- $spec
  if published "$1" "$2"; then fail "$1:$2 is not published to the host"; else pass "$1:$2 not published to the host"; fi
done
[ "$($DC port db 5432 2>/dev/null)" = "127.0.0.1:${DB_HOST_PORT}" ] && pass "postgres bound to localhost:${DB_HOST_PORT} only" || fail "postgres bound to localhost:${DB_HOST_PORT} only"
for spec in "keycloak 8080 $KEYCLOAK_HOST_PORT" "mailpit 8025 $MAILPIT_UI_PORT" "nginx 80 $CITIZEN_PORT" "minio 9001 $MINIO_CONSOLE_PORT" "minio 9000 $MINIO_API_PORT"; do
  set -- $spec
  [ "$($DC port "$1" "$2" 2>/dev/null)" = "$BIND:$3" ] && pass "$1 published on $BIND:$3" || fail "$1 published on $BIND:$3"
done

# 11. `make nuke` must refuse without an explicit yes, and keep the data
if echo no | make -s nuke >/dev/null 2>&1; then fail "make nuke refuses without 'yes'"; else
  docker volume inspect dscc_pgdata >/dev/null 2>&1 && pass "make nuke refuses without 'yes' (volumes intact)" || fail "make nuke removed volumes"; fi

# 12. backup / restore round trip on a scratch database (never the app DB)
SC="smoke_scratch_$$"
psql_root() { $DC exec -T db psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -tAq "$@"; }
rt_ok=0
if psql_root -c "DROP DATABASE IF EXISTS $SC" -c "CREATE DATABASE $SC" >/dev/null 2>&1 \
   && $DC exec -T db psql -U "$POSTGRES_USER" -d "$SC" -v ON_ERROR_STOP=1 -q -c "CREATE TABLE t(v text); INSERT INTO t VALUES ('before')" >/dev/null 2>&1; then
  f=$(make -s backup DB="$SC" 2>/dev/null | tail -1)
  if [ -n "$f" ] && [ -s "$f" ] \
     && $DC exec -T db psql -U "$POSTGRES_USER" -d "$SC" -q -c "INSERT INTO t VALUES ('after-backup')" >/dev/null 2>&1 \
     && echo yes | make -s restore f="$f" DB="$SC" >/dev/null 2>&1; then
    n=$($DC exec -T db psql -U "$POSTGRES_USER" -d "$SC" -tAc "SELECT string_agg(v, ',') FROM t" 2>/dev/null | tr -d '[:space:]')
    [ "$n" = "before" ] && rt_ok=1
  fi
  rm -f "$f"
fi
psql_root -c "DROP DATABASE IF EXISTS $SC WITH (FORCE)" >/dev/null 2>&1
[ "$rt_ok" = 1 ] && pass "backup + restore round trip (scratch DB)" || fail "backup + restore round trip (scratch DB)"

# 13. .env untracked
git ls-files --error-unmatch .env >/dev/null 2>&1 && fail ".env is tracked by git" || pass ".env not tracked by git"

echo; [ "$FAILS" -eq 0 ] && echo "${G}ALL CHECKS PASSED${N}" || { echo "${R}$FAILS CHECK(S) FAILED${N}"; exit 1; }
