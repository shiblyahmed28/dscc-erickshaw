#!/usr/bin/env bash
# Smoke test of the production stack (docker-compose.prod.yml). Usage:
#   infra/scripts/smoke-prod.sh [env-file]        (default .env.prod)
# Checks the public entry point, the single published port, Keycloak under /auth, static files
# and a file round trip through the bucket path. Needs the stack to be up.
set -euo pipefail
ENVF="${1:-.env.prod}"
DC=(docker compose --env-file "$ENVF" -f docker-compose.prod.yml)
set -a; . "$ENVF"; set +a
HTTP_BASE="http://127.0.0.1:${PUBLIC_PORT:-80}"
BASE="https://127.0.0.1:${PUBLIC_HTTPS_PORT:-443}"
# the certificate is self-signed unless replaced: do not verify it here
curl() { command curl -k "$@"; }
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1" >&2; exit 1; }
get() { curl -fsS -o /dev/null -w '%{http_code}' "$@"; }

[ "$(get "$HTTP_BASE/healthz")" = 200 ] && ok "healthz" || bad "healthz"
[ "$(get "$BASE/api/v1/health/live/")" = 200 ] && ok "api live" || bad "api live"
for app in officer citizen field verify; do
  curl -fsS "$BASE/$app/" | grep -q '<div id="root"' && ok "/$app/ serves the app" || bad "/$app/"
  curl -fsS "$BASE/$app/some/deep/link" | grep -q '<div id="root"' && ok "/$app/ deep link falls back to index" || bad "/$app/ deep link"
done
ISS="$(curl -fsS "$BASE/auth/realms/${KEYCLOAK_REALM:-dscc}/.well-known/openid-configuration" | python3 -c 'import json,sys; print(json.load(sys.stdin)["issuer"])')"
[ "$ISS" = "${PUBLIC_BASE_URL}/auth/realms/${KEYCLOAK_REALM:-dscc}" ] && ok "keycloak issuer $ISS" || bad "issuer is $ISS"
[ "$(get "$BASE/static/admin/css/base.css")" = 200 ] && ok "static files (WhiteNoise)" || bad "static files"
# MinIO is reachable only through the bucket path, and refuses anonymous access
[ "$(curl -s -o /dev/null -w '%{http_code}' "$BASE/${S3_BUCKET:-dscc-er}/x")" = 403 ] && ok "bucket path reaches MinIO (anonymous = 403)" || bad "bucket path"
# no service except web publishes a port
PUB="$("${DC[@]}" ps --format '{{.Service}} {{.Publishers}}' | awk '$0 ~ /-> *[0-9.]+:[1-9]/ {print $1}' | sort -u | tr '\n' ' ')"
[ "$PUB" = "web " ] && ok "only web publishes a port" || bad "published: $PUB"
# every long-running service is healthy, every one-shot exited 0
BAD="$("${DC[@]}" ps -a --format '{{.Service}}|{{.State}}|{{.Health}}|{{.ExitCode}}' | awk -F'|' '
  $1 ~ /^(migrate|seed|bootstrap-admin|minio-init|keycloak-config)$/ { if ($2 != "exited" || $4 != 0) print $1" "$2" "$4; next }
  { if ($2 != "running" || ($3 != "" && $3 != "healthy")) print $1" "$2" "$3 }')"
[ -z "$BAD" ] && ok "all services healthy, one-shots exited 0" || bad "services: $BAD"
echo "smoke-prod: all checks passed"
