#!/usr/bin/env bash
# Sends a test mail in the current EMAIL_MODE using the curl container over SMTP.
# Usage: infra/scripts/mail-test.sh [recipient]
set -euo pipefail
cd "$(dirname "$0")/../.."
# shellcheck source=infra/scripts/lib-env.sh
. infra/scripts/lib-env.sh
# A caller-supplied EMAIL_MODE (e.g. the smoke test forcing mailpit) wins over .env.
CALLER_MODE="${EMAIL_MODE:-}"
load_env .env
[ -z "$CALLER_MODE" ] || EMAIL_MODE="$CALLER_MODE"

CURL_IMAGE="curlimages/curl:8.11.1"
TO="${1:-}"
MODE="${EMAIL_MODE:-mailpit}"
STAMP="$(date -Is)"
NET=()

if [ "$MODE" = "gmail" ]; then
  : "${EMAIL_HOST_USER:?set EMAIL_HOST_USER in .env}" "${EMAIL_HOST_PASSWORD:?set EMAIL_HOST_PASSWORD in .env}"
  [ -n "$TO" ] || { echo "gmail mode: pass a recipient, e.g. make mail-test TO=you@example.com"; exit 1; }
  FROM="$EMAIL_HOST_USER"
  URL="smtp://${EMAIL_HOST}:${EMAIL_PORT}"
  # Credentials travel as an inherited env var (-e NAME, no value on the command line),
  # so they never appear in the host process list.
  export SMTP_AUTH="${EMAIL_HOST_USER}:${EMAIL_HOST_PASSWORD}"
  SECURE=1
else
  TO="${TO:-test@example.com}"
  FROM="no-reply@dscc.local"
  URL="smtp://${MAILPIT_SMTP_HOST}:${MAILPIT_SMTP_PORT}"
  NET=(--network dscc_net)
  SECURE=0
fi

send() {
  docker run --rm -i "${NET[@]}" -e SMTP_AUTH --entrypoint sh "$CURL_IMAGE" -c '
    if [ "$4" = 1 ]; then
      exec curl -sS --fail-with-body "$1" --mail-from "$2" --mail-rcpt "$3" --ssl-reqd --user "$SMTP_AUTH" -T -
    else
      exec curl -sS --fail-with-body "$1" --mail-from "$2" --mail-rcpt "$3" -T -
    fi' sh "$URL" "$FROM" "$TO" "$SECURE"
}

printf 'From: DSCC E-Rickshaw <%s>\r\nTo: %s\r\nSubject: DSCC mail test (%s) %s\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nপরীক্ষামূলক ইমেইল / Test email, mode=%s, at %s\r\n' \
  "$FROM" "$TO" "$MODE" "$STAMP" "$MODE" "$STAMP" | send \
  && echo "mail-test: sent via ${MODE} to ${TO}"
