#!/usr/bin/env bash
# P0.4 smoke test: Keycloak realm, clients, admin API access, JWKS, SMTP, API auth guard.
# User logins are exercised only in the browser e2e (Direct Access Grants stay disabled on all clients).
set -uo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=infra/scripts/lib-env.sh
. infra/scripts/lib-env.sh
CALLER_MODE="${EMAIL_MODE:-}"
load_env .env || exit 1
resolve_ports
[ -z "$CALLER_MODE" ] || EMAIL_MODE="$CALLER_MODE"

G=$'\033[32m'; R=$'\033[31m'; N=$'\033[0m'; FAILS=0
pass() { echo "${G}PASS${N} $1"; }
fail() { echo "${R}FAIL${N} $1"; FAILS=$((FAILS+1)); }
KC="http://localhost:${KEYCLOAK_HOST_PORT}"
REALM="${KEYCLOAK_REALM:-dscc}"
DCA="docker compose --profile backend --profile frontend"
json() { python3 -c "import sys,json; d=json.load(sys.stdin); print($1)" 2>/dev/null; }

# 1. realm discovery with the public issuer
disc=$(curl -s "$KC/realms/$REALM/.well-known/openid-configuration")
iss=$(echo "$disc" | json "d['issuer']")
[ "$iss" = "$KC/realms/$REALM" ] && pass "realm $REALM discovery, issuer $iss" || fail "realm discovery (issuer '${iss:-none}')"
echo "$disc" | json "'S256' in d['code_challenge_methods_supported']" | grep -q True && pass "PKCE S256 supported" || fail "PKCE S256 supported"

# 2. backend-admin client credentials -> Admin API (users, events)
tok=$(curl -s -d grant_type=client_credentials -d client_id="${KEYCLOAK_ADMIN_CLIENT_ID:-backend-admin}" \
  --data-urlencode "client_secret=${KEYCLOAK_ADMIN_CLIENT_SECRET}" "$KC/realms/$REALM/protocol/openid-connect/token" | json "d['access_token']")
if [ -n "$tok" ]; then pass "backend-admin client-credentials token"; else fail "backend-admin client-credentials token (run: make kc-config)"; fi
for ep in "users?max=1" "events?max=1"; do
  code=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $tok" "$KC/admin/realms/$REALM/$ep")
  [ "$code" = 200 ] && pass "backend-admin Admin API /$ep" || fail "backend-admin Admin API /$ep (got $code)"
done

# 3. clients (read with the bootstrap admin: backend-admin deliberately cannot read clients)
mtok=$(curl -s -d grant_type=password -d client_id=admin-cli -d username="$KC_BOOTSTRAP_ADMIN_USERNAME" \
  --data-urlencode "password=$KC_BOOTSTRAP_ADMIN_PASSWORD" "$KC/realms/master/protocol/openid-connect/token" | json "d['access_token']")
clients=$(curl -s -H "Authorization: Bearer $mtok" "$KC/admin/realms/$REALM/clients")
flows=$(curl -s -H "Authorization: Bearer $mtok" "$KC/admin/realms/$REALM/authentication/flows")
for c in officer-portal citizen-portal field-app; do
  res=$(echo "$clients" | json "[x for x in d if x['clientId']=='$c'][0]['publicClient'], [x for x in d if x['clientId']=='$c'][0]['directAccessGrantsEnabled'], [x for x in d if x['clientId']=='$c'][0]['attributes'].get('pkce.code.challenge.method')")
  [ "$res" = "True False S256" ] && pass "client $c: public, PKCE S256, direct grants off" || fail "client $c (got $res)"
done
# W2.1 (ADR-W-016): citizens use the staff form flow; its TOTP step skips the citizen role
cit_flow=$(echo "$flows" | json "[f['id'] for f in d if f['alias']=='dscc-staff-browser'][0]")
bound=$(echo "$clients" | json "[x for x in d if x['clientId']=='citizen-portal'][0]['authenticationFlowBindingOverrides'].get('browser')")
[ -n "$cit_flow" ] && [ "$cit_flow" = "$bound" ] && pass "citizen-portal bound to dscc-staff-browser" || fail "citizen-portal flow binding"
echo "$clients" | json "[x for x in d if x['clientId']=='backend-admin'][0]['publicClient']" | grep -q False \
  && pass "backend-admin is confidential" || fail "backend-admin is confidential"

# 4. SMTP matches EMAIL_MODE
smtp=$(curl -s -H "Authorization: Bearer $mtok" "$KC/admin/realms/$REALM" | json "d['smtpServer'].get('host'), d['smtpServer'].get('auth')")
if [ "${EMAIL_MODE:-mailpit}" = gmail ]; then want="${EMAIL_HOST:-smtp.gmail.com} true"; else want="${MAILPIT_SMTP_HOST:-mailpit} false"; fi
[ "$smtp" = "$want" ] && pass "Keycloak SMTP matches EMAIL_MODE=${EMAIL_MODE:-mailpit}" || fail "Keycloak SMTP $smtp, expected $want (run: make kc-config)"

# 5. JWKS reachable from inside the backend container
$DCA exec -T backend python -c "
import requests, sys
r = requests.get('http://keycloak:8080/realms/$REALM/protocol/openid-connect/certs', timeout=5)
sys.exit(0 if r.ok and r.json().get('keys') else 1)" && pass "JWKS reachable from the backend container" || fail "JWKS reachable from the backend container"

# 6. API without a token -> 401 envelope
body=$(curl -s -o /tmp/smoke-p04.json -w '%{http_code}' "http://localhost:${CITIZEN_PORT}/api/v1/iam/me/")
env=$(json "d['type'], d['code']" < /tmp/smoke-p04.json); rm -f /tmp/smoke-p04.json
[ "$body" = 401 ] && [ "$env" = "permission not_authenticated" ] && pass "/api/v1/iam/me/ without token -> 401 envelope" || fail "/api/v1/iam/me/ without token (got $body $env)"

# 7. password grant is refused (Direct Access Grants disabled)
code=$(curl -s -o /dev/null -w '%{http_code}' -d grant_type=password -d client_id=officer-portal -d username=x -d password=y "$KC/realms/$REALM/protocol/openid-connect/token")
[ "$code" = 400 ] || [ "$code" = 401 ] && pass "password grant refused ($code)" || fail "password grant refused (got $code)"

echo; [ "$FAILS" -eq 0 ] && echo "${G}ALL CHECKS PASSED${N}" || { echo "${R}$FAILS CHECK(S) FAILED${N}"; exit 1; }
