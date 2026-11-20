#!/usr/bin/env bash
# P0.1 smoke test: proves the infra stack works. Non-zero exit on any failure.
set -uo pipefail
cd "$(dirname "$0")/../.."
[ -f .env ] || { echo "missing .env"; exit 1; }
set -a; . ./.env; set +a

G=$'\033[32m'; R=$'\033[31m'; N=$'\033[0m'; FAILS=0
pass() { echo "${G}PASS${N} $1"; }
fail() { echo "${R}FAIL${N} $1"; FAILS=$((FAILS+1)); }
check() { local d="$1"; shift; if "$@" >/dev/null 2>&1; then pass "$d"; else fail "$d"; fi; }
DC="docker compose"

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

# 4. minio bucket exists, anonymous denied
check "minio bucket ${S3_BUCKET} exists" $DC run --rm --no-deps -T --entrypoint /bin/bash minio-init -c \
  "mc alias set l http://minio:9000 '$MINIO_ROOT_USER' '$MINIO_ROOT_PASSWORD' >/dev/null && mc ls l/${S3_BUCKET}"
c=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:9002/${S3_BUCKET}/anything")
[ "$c" = "403" ] && pass "minio anonymous access denied (403)" || fail "minio anonymous access denied (got $c)"

# 5. keycloak
c=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8081/realms/master/.well-known/openid-configuration)
[ "$c" = "200" ] && pass "keycloak OIDC discovery 200" || fail "keycloak OIDC discovery (got $c)"

# 6. mailpit
c=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8025/api/v1/info)
[ "$c" = "200" ] && pass "mailpit API 200" || fail "mailpit API (got $c)"

# 7. nginx
[ "$(curl -s http://localhost:8080/healthz)" = "ok" ] && pass "nginx /healthz ok" || fail "nginx /healthz"
curl -s http://localhost:8080/ | grep -q 'ই-রিকশা' && pass "nginx placeholder page" || fail "nginx placeholder page"

# 8. mail through Mailpit arrives
tag="smoke-$(date +%s)"
if EMAIL_MODE=mailpit bash infra/scripts/mail-test.sh "$tag@example.com" >/dev/null 2>&1 \
   && sleep 1 && curl -s http://localhost:8025/api/v1/messages | grep -q "$tag@example.com"; then
  pass "test mail delivered to Mailpit"
else fail "test mail delivered to Mailpit"; fi

# 9. optional Gmail
if [ "${EMAIL_MODE:-}" = "gmail" ] && [ -n "${SMOKE_GMAIL_TO:-}" ]; then
  out=$(bash infra/scripts/mail-test.sh "$SMOKE_GMAIL_TO" 2>&1) && pass "gmail send to $SMOKE_GMAIL_TO" || echo "INFO gmail send failed: $out"
else echo "SKIP gmail send (needs EMAIL_MODE=gmail and SMOKE_GMAIL_TO)"; fi

# 10. .env untracked
git ls-files --error-unmatch .env >/dev/null 2>&1 && fail ".env is tracked by git" || pass ".env not tracked by git"

echo; [ "$FAILS" -eq 0 ] && echo "${G}ALL CHECKS PASSED${N}" || { echo "${R}$FAILS CHECK(S) FAILED${N}"; exit 1; }
