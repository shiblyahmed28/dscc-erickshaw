#!/bin/bash
# Env-dependent Keycloak configuration, run by the one-shot `keycloak-config` service (and `make kc-config`).
# Idempotent: safe to re-run. Nothing secret lives in the realm JSON; secrets come from the environment
# and are passed to kcadm through a 0600 temp file, never on a command line.
set -euo pipefail

KCADM=/opt/keycloak/bin/kcadm.sh
SERVER="${KC_SERVER_URL:-http://keycloak:8080}"
REALM="${KEYCLOAK_REALM:-dscc}"
PUBLIC_BASE_URL="${PUBLIC_BASE_URL:-http://localhost:${CITIZEN_PORT:-8080}}"
# W1.3: the citizen client allows only the citizen origin, the officer clients only the officer origin
CITIZEN_BASE_URL="${CITIZEN_BASE_URL:-$PUBLIC_BASE_URL}"
OFFICER_BASE_URL="${OFFICER_BASE_URL:-$PUBLIC_BASE_URL}"
EMAIL_MODE="${EMAIL_MODE:-mailpit}"
ADMIN_CLIENT_ID="${KEYCLOAK_ADMIN_CLIENT_ID:-backend-admin}"
export HOME="${HOME:-/tmp}"
umask 077
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

: "${KC_BOOTSTRAP_ADMIN_USERNAME:?}" "${KC_BOOTSTRAP_ADMIN_PASSWORD:?}"

# --- admin login ---
# Keycloak reports "ready" while it is still importing the realm and answers 503 ("Bootstrap in
# progress"); retry the login for up to 5 minutes instead of failing the install.
for attempt in $(seq 1 60); do
  if $KCADM config credentials --server "$SERVER" --realm master \
      --user "$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null 2>&1; then
    break
  fi
  [ "$attempt" = 60 ] && { echo "keycloak-config: Keycloak did not accept the admin login after 5 minutes" >&2; exit 1; }
  sleep 5
done

# --- the realm is created by --import-realm at Keycloak start; wait briefly for it ---
for _ in $(seq 1 30); do
  $KCADM get "realms/$REALM" --fields realm >/dev/null 2>&1 && break
  sleep 2
done
$KCADM get "realms/$REALM" --fields realm >/dev/null || { echo "keycloak-config: realm '$REALM' not found" >&2; exit 1; }

# --- SMTP ---
if [ "$EMAIL_MODE" = "gmail" ]; then
  : "${EMAIL_HOST_USER:?EMAIL_MODE=gmail needs EMAIL_HOST_USER}" "${EMAIL_HOST_PASSWORD:?EMAIL_MODE=gmail needs EMAIL_HOST_PASSWORD}"
  # X10.6: follows EMAIL_USE_TLS like the backend does (the test mail catcher has no STARTTLS)
  case "${EMAIL_USE_TLS:-true}" in
    false|False|FALSE|0|no|off) STARTTLS=false; TLS_DESC="no TLS" ;;
    *) STARTTLS=true; TLS_DESC=STARTTLS ;;
  esac
  cat > "$TMP/smtp.json" <<JSON
{"smtpServer": {
  "host": "${EMAIL_HOST:-smtp.gmail.com}", "port": "${EMAIL_PORT:-587}",
  "from": "${EMAIL_HOST_USER}", "fromDisplayName": "DSCC E-Rickshaw",
  "auth": "true", "user": "${EMAIL_HOST_USER}", "password": "${EMAIL_HOST_PASSWORD}",
  "starttls": "$STARTTLS", "ssl": "false"}}
JSON
  SMTP_DESC="gmail (${EMAIL_HOST:-smtp.gmail.com}:${EMAIL_PORT:-587}, $TLS_DESC, user ${EMAIL_HOST_USER})"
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

# --- R2.2 long sessions (ADR-R-004): Remember Me lasts 30 days; the long-session client for police
# (officer-long) follows the SSO session, the other portals cap their client session at the normal
# 30 min idle / 10 h max. The mobile app's two PKCE clients are set up below (M0.3). Idempotent. ---
$KCADM update "realms/$REALM" -s rememberMe=true -s ssoSessionIdleTimeoutRememberMe=2592000 \
  -s ssoSessionMaxLifespanRememberMe=2592000
OFFICER_ID="$($KCADM get clients -r "$REALM" -q clientId=officer-portal --fields id --format csv --noquotes)"
BROWSER_FLOW="$($KCADM get "clients/$OFFICER_ID" -r "$REALM" \
  | sed -n 's/.*"browser" *: *"\([^"]*\)".*/\1/p' | head -1)"
# the long-session client must use the same staff login flow (password + TOTP): refuse to go on without it
[ -n "$BROWSER_FLOW" ] || { echo "keycloak-config: cannot read the officer login flow (MFA) binding" >&2; exit 1; }
ensure_client() { # clientId, name, enabled, redirect
  if [ -z "$($KCADM get clients -r "$REALM" -q "clientId=$1" --fields id --format csv --noquotes)" ]; then
    cat > "$TMP/new-client.json" <<JSON
{"clientId": "$1", "name": "$2", "enabled": $3, "protocol": "openid-connect", "publicClient": true,
 "standardFlowEnabled": true, "implicitFlowEnabled": false, "directAccessGrantsEnabled": false,
 "serviceAccountsEnabled": false, "fullScopeAllowed": false, "redirectUris": ["$4"],
 "attributes": {"pkce.code.challenge.method": "S256", "client.use.lightweight.access.token.enabled": "false"},
 "authenticationFlowBindingOverrides": {"browser": "$BROWSER_FLOW"},
 "protocolMappers": [{"name": "dscc-api-audience", "protocol": "openid-connect",
   "protocolMapper": "oidc-audience-mapper", "consentRequired": false,
   "config": {"included.custom.audience": "dscc-api", "id.token.claim": "false",
              "access.token.claim": "true", "introspection.token.claim": "true"}}]}
JSON
    $KCADM create clients -r "$REALM" -f "$TMP/new-client.json"
  fi
}
# M0.3: where the app takes the sign-in back (flutter_appauth, the Android redirect scheme)
APP_REDIRECT="bd.gov.dscc.erickshaw:/oauthredirect"
ensure_client officer-long "Officer Portal (long session, police)" true "$OFFICER_BASE_URL/officer/*"
ensure_client officer-mobile "Officer mobile app" true "$APP_REDIRECT"
ensure_client citizen-mobile "Citizen mobile app" true "$APP_REDIRECT"
# W2.1 (ADR-W-016): citizens sign in with username (mobile number or email) + password through the
# same form flow as staff; the TOTP step skips logins holding the citizen role (ADR-W-033, below).
# One flow on purpose: the portals share the SSO cookie, so a password-only citizen flow would let
# staff into the officer portal without TOTP.
# The email-code flow `dscc-citizen-email-otp` stays in the realm and the provider stays in the image.
for CID in officer-long officer-mobile citizen-mobile citizen-portal; do # also repairs a client created without the flow binding
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$CID" --fields id --format csv --noquotes)"
  $KCADM update "clients/$ID" -r "$REALM" -s "authenticationFlowBindingOverrides.browser=$BROWSER_FLOW"
done
# M0.3: also corrects the disabled placeholder client of earlier installs (its old redirect)
for CID in officer-mobile citizen-mobile; do
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$CID" --fields id --format csv --noquotes)"
  case "$CID" in officer-mobile) NAME="Officer mobile app";; *) NAME="Citizen mobile app";; esac
  cat > "$TMP/app-client.json" <<JSON
{"name": "$NAME", "enabled": true, "publicClient": true, "standardFlowEnabled": true,
 "implicitFlowEnabled": false, "directAccessGrantsEnabled": false, "serviceAccountsEnabled": false,
 "redirectUris": ["$APP_REDIRECT"], "webOrigins": [],
 "attributes": {"pkce.code.challenge.method": "S256", "post.logout.redirect.uris": "$APP_REDIRECT",
                "client.use.lightweight.access.token.enabled": "false"}}
JSON
  $KCADM update "clients/$ID" -r "$REALM" -f "$TMP/app-client.json"
done
# the app's sessions end like the web portals': 30 min idle, 10 h (officer) or 2 h (citizen) at most
for CAP in officer-portal:36000 citizen-portal:7200 field-app:36000 officer-mobile:36000 citizen-mobile:7200; do # client:max seconds (idle 30 min)
  CID="${CAP%%:*}"
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$CID" --fields id --format csv --noquotes)"
  $KCADM update "clients/$ID" -r "$REALM" -s 'attributes."client.session.idle.timeout"=1800' \
    -s "attributes.\"client.session.max.lifespan\"=${CAP##*:}"
done

# W2.1: a mobile-number citizen has the number as username and no email, so the username must not
# be forced to equal the email (it would also be overwritten when an email is added later).
$KCADM update "realms/$REALM" -s registrationEmailAsUsername=false

# X9.3: an officer changes a citizen's mobile number, which is also the Keycloak username. Keycloak
# refuses a username change by anyone ("read-only") unless the realm allows it. Citizens have no
# account page that edits it; the change is made by the backend-admin client and is audited.
$KCADM update "realms/$REALM" -s editUsernameAllowed=true
# ...but only an administrator may edit the username attribute (users keep "view"), so a citizen
# cannot rename themselves in the Account Console or squat another person's future mobile number.
$KCADM get users/profile -r "$REALM" | tr -d '\n' | sed 's/{ *"name" *:/\n&/g' \
  | sed '/"name" *: *"username"/ s/"edit" *: *\[[^]]*\]/"edit": ["admin"]/' | tr -d '\n' \
  > "$TMP/profile-username.json"
$KCADM update users/profile -r "$REALM" -f "$TMP/profile-username.json" -n

# W2.1 / ADR-W-033: a mobile-number citizen has no email, so the user profile must not require one
# (Keycloak otherwise stops them on "Update Account Information" after the password). Only the
# email attribute's "required" entry is removed; staff accounts are always created with an email.
$KCADM get users/profile -r "$REALM" | tr -d '\n' \
  | sed 's/\("name" *: *"email".\{0,200\}\)"required" *: *{[^}]*} *,/\1/' > "$TMP/profile.json"
$KCADM update users/profile -r "$REALM" -f "$TMP/profile.json" -n
if $KCADM get users/profile -r "$REALM" | grep -q '"required"'; then
  echo "keycloak-config: the user profile still requires an attribute; mobile-only citizens could not sign in" >&2
  exit 1
fi

# --- ADR-W-033: citizens sign in with a password only. The authenticator code is asked of every
# login that holds neither mfa-exempt-e2e nor citizen. The order matters: Keycloak treats a role
# condition whose role or settings are missing as "not met", which would switch the code OFF for
# everyone. So: role first, then the step (new steps start disabled), its settings, then enable.
OTP_FLOW="authentication/flows/dscc-staff-browser%20otp/executions"
CITIZEN_COND="dscc-skip-otp-for-citizen"
$KCADM get "roles/citizen" -r "$REALM" >/dev/null 2>&1 || $KCADM create roles -r "$REALM" -s name=citizen \
  -s 'description=Citizen login: signs in with a password, no authenticator code (ADR-W-033)'
otp_records() { # one execution per line
  $KCADM get "$OTP_FLOW" -r "$REALM" | tr -d '\n' | sed 's/}/}\n/g' | grep '"providerId"'
}
field() { sed -n "s/.*\"$1\" *: *\"\([^\"]*\)\".*/\1/p"; }
COND_ID="$(otp_records | grep "\"$CITIZEN_COND\"" | field id || true)"
if [ -z "$COND_ID" ]; then
  # a role condition without settings is left over from a run that stopped half-way: reuse it
  COND_ID="$(otp_records | grep '"conditional-user-role"' | grep -v '"authenticationConfig"' | field id | head -1 || true)"
  if [ -z "$COND_ID" ]; then
    COND_ID="$($KCADM create "$OTP_FLOW/execution" -r "$REALM" -s provider=conditional-user-role -i)"
  fi
  printf '{"alias": "%s", "config": {"condUserRole": "citizen", "negate": "true"}}' "$CITIZEN_COND" > "$TMP/cond.json"
  $KCADM create "authentication/executions/$COND_ID/config" -r "$REALM" -f "$TMP/cond.json"
fi
printf '{"id": "%s", "requirement": "REQUIRED"}' "$COND_ID" > "$TMP/req.json"
$KCADM update "$OTP_FLOW" -r "$REALM" -f "$TMP/req.json" -n
# check the result: both conditions and the code form are required, or stop loudly
CONFIG_ID="$(otp_records | grep "\"$CITIZEN_COND\"" | grep '"REQUIRED"' | field authenticationConfig || true)"
[ -n "$CONFIG_ID" ] && $KCADM get "authentication/config/$CONFIG_ID" -r "$REALM" | grep -q '"condUserRole" *: *"citizen"' \
  && [ "$(otp_records | grep -c '"REQUIRED"')" = 3 ] \
  || { echo "keycloak-config: the authenticator-code step is not set up as expected; check the 'dscc-staff-browser otp' flow" >&2; exit 1; }

# --- redirect URIs / web origins / post-logout URIs: officer clients on the officer origin, the
# citizen client on the citizen origin ---
for CID in officer-portal officer-long citizen-portal field-app; do
  APP="${CID%-portal}"; APP="${APP%-app}"; APP="${APP%-long}"
  case "$CID" in citizen-portal) ORIGIN="$CITIZEN_BASE_URL";; *) ORIGIN="$OFFICER_BASE_URL";; esac
  ID="$($KCADM get clients -r "$REALM" -q "clientId=$CID" --fields id --format csv --noquotes)"
  cat > "$TMP/client.json" <<JSON
{"rootUrl": "$ORIGIN", "baseUrl": "/$APP/",
 "redirectUris": ["$ORIGIN/$APP/*"], "webOrigins": ["$ORIGIN"],
 "attributes": {"post.logout.redirect.uris": "$ORIGIN/$APP/*"}}
JSON
  $KCADM update "clients/$ID" -r "$REALM" -f "$TMP/client.json"
done

# --- plain-HTTP installs: Keycloak refuses logins over http from non-private addresses ("HTTPS
# required"). When PUBLIC_BASE_URL is http:// (demo, or TLS ended by a proxy that is not reflected
# in the URL) relax the SSL requirement; an https:// address keeps the realm default (external).
case "$PUBLIC_BASE_URL" in
  http://localhost*|http://127.*) ;;
  http://*)
    $KCADM update realms/master -s sslRequired=NONE
    $KCADM update "realms/$REALM" -s sslRequired=NONE
    echo "  ssl required:   NONE (PUBLIC_BASE_URL is plain http; put TLS in front for production)";;
esac

echo "keycloak-config: realm '$REALM' configured"
echo "  smtp:           $SMTP_DESC"
echo "  public base:    $PUBLIC_BASE_URL"
echo "  citizen origin: $CITIZEN_BASE_URL"
echo "  officer origin: $OFFICER_BASE_URL"
echo "  backend-admin:  secret $( [ -n "${KEYCLOAK_ADMIN_CLIENT_SECRET:-}" ] && echo set || echo 'NOT set (left as generated)')"
