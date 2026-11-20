#!/bin/bash
# Env-dependent Keycloak configuration, run by the one-shot `keycloak-config` service (and `make kc-config`).
# Idempotent: safe to re-run. Nothing secret lives in the realm JSON; secrets come from the environment
# and are passed to kcadm through a 0600 temp file, never on a command line.
set -euo pipefail

KCADM=/opt/keycloak/bin/kcadm.sh
SERVER="${KC_SERVER_URL:-http://keycloak:8080}"
REALM="${KEYCLOAK_REALM:-dscc}"
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-http://localhost:8080}"
EMAIL_MODE="${EMAIL_MODE:-mailpit}"
ADMIN_CLIENT_ID="${KEYCLOAK_ADMIN_CLIENT_ID:-backend-admin}"
export HOME="${HOME:-/tmp}"
umask 077
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

: "${KC_BOOTSTRAP_ADMIN_USERNAME:?}" "${KC_BOOTSTRAP_ADMIN_PASSWORD:?}"

# --- admin login ---
$KCADM config credentials --server "$SERVER" --realm master \
  --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null

# --- the realm is created by --import-realm at Keycloak start; wait briefly for it ---
for _ in $(seq 1 30); do
  $KCADM get "realms/$REALM" --fields realm >/dev/null 2>&1 && break
  sleep 2
done
$KCADM get "realms/$REALM" --fields realm >/dev/null || { echo "keycloak-config: realm '$REALM' not found" >&2; exit 1; }

# --- SMTP ---
if [ "$EMAIL_MODE" = "gmail" ]; then
  : "${EMAIL_HOST_USER:?EMAIL_MODE=gmail needs EMAIL_HOST_USER}" "${EMAIL_HOST_PASSWORD:?EMAIL_MODE=gmail needs EMAIL_HOST_PASSWORD}"
  cat > "$TMP/smtp.json" <<JSON
{"smtpServer": {
  "host": "${EMAIL_HOST:-smtp.gmail.com}", "port": "${EMAIL_PORT:-587}",
  "from": "${EMAIL_HOST_USER}", "fromDisplayName": "DSCC E-Rickshaw",
  "auth": "true", "user": "${EMAIL_HOST_USER}", "password": "${EMAIL_HOST_PASSWORD}",
  "starttls": "true", "ssl": "false"}}
JSON
  SMTP_DESC="gmail (${EMAIL_HOST:-smtp.gmail.com}:${EMAIL_PORT:-587}, STARTTLS, user ${EMAIL_HOST_USER})"
else
  cat > "$TMP/smtp.json" <<JSON
{"smtpServer": {
  "host": "${MAILPIT_SMTP_HOST:-mailpit}", "port": "${MAILPIT_SMTP_PORT:-1025}",
  "from": "no-reply@dscc.local", "fromDisplayName": "DSCC E-Rickshaw",
  "auth": "false", "starttls": "false", "ssl": "false"}}
JSON
  SMTP_DESC="mailpit (${MAILPIT_SMTP_HOST:-mailpit}:${MAILPIT_SMTP_PORT:-1025}, no auth, no TLS)"
fi
$KCADM update "realms/$REALM" -f "$TMP/smtp.json"

# --- backend-admin client secret ---
if [ -n "${KEYCLOAK_ADMIN_CLIENT_SECRET:-}" ]; then
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$ADMIN_CLIENT_ID" --fields id --format csv --noquotes)"
  printf '{"secret": "%s"}' "$KEYCLOAK_ADMIN_CLIENT_SECRET" > "$TMP/secret.json"
  $KCADM update "clients/$ID" -r "$REALM" -f "$TMP/secret.json"
fi

# --- redirect URIs / web origins / post-logout URIs from PUBLIC_BASE_URL ---
for CID in officer-portal citizen-portal field-app; do
  APP="${CID%-portal}"; APP="${APP%-app}"
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$CID" --fields id --format csv --noquotes)"
  cat > "$TMP/client.json" <<JSON
{"rootUrl": "$PUBLIC_BASE_URL", "baseUrl": "/$APP/",
 "redirectUris": ["$PUBLIC_BASE_URL/$APP/*"], "webOrigins": ["$PUBLIC_BASE_URL"],
 "attributes": {"post.logout.redirect.uris": "$PUBLIC_BASE_URL/$APP/*"}}
JSON
  $KCADM update "clients/$ID" -r "$REALM" -f "$TMP/client.json"
done

echo "keycloak-config: realm '$REALM' configured"
echo "  smtp:           $SMTP_DESC"
echo "  public base:    $PUBLIC_BASE_URL"
echo "  backend-admin:  secret $( [ -n "${KEYCLOAK_ADMIN_CLIENT_SECRET:-}" ] && echo set || echo 'NOT set (left as generated)')"
