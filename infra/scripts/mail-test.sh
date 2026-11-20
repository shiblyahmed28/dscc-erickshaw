#!/usr/bin/env bash
# Sends a test mail in the current EMAIL_MODE using the curl container over SMTP.
# Usage: infra/scripts/mail-test.sh [recipient]
set -euo pipefail
cd "$(dirname "$0")/../.."
# A caller-supplied EMAIL_MODE (e.g. the smoke test forcing mailpit) wins over .env.
CALLER_MODE="${EMAIL_MODE:-}"
set -a; . ./.env; set +a
[ -z "$CALLER_MODE" ] || EMAIL_MODE="$CALLER_MODE"

CURL_IMAGE="curlimages/curl:8.11.1"
TO="${1:-}"
MODE="${EMAIL_MODE:-mailpit}"
STAMP="$(date -Is)"

if [ "$MODE" = "gmail" ]; then
  : "${EMAIL_HOST_USER:?set EMAIL_HOST_USER in .env}" "${EMAIL_HOST_PASSWORD:?set EMAIL_HOST_PASSWORD in .env}"
  [ -n "$TO" ] || { echo "gmail mode: pass a recipient, e.g. make mail-test TO=you@example.com"; exit 1; }
  FROM="$EMAIL_HOST_USER"
  URL="smtp://${EMAIL_HOST}:${EMAIL_PORT}"
  ARGS=(--ssl-reqd --user "${EMAIL_HOST_USER}:${EMAIL_HOST_PASSWORD}")
  NET=()
else
  TO="${TO:-test@example.com}"
  FROM="no-reply@dscc.local"
  URL="smtp://${MAILPIT_SMTP_HOST}:${MAILPIT_SMTP_PORT}"
  ARGS=()
  NET=(--network dscc_net)
fi

printf 'From: DSCC E-Rickshaw <%s>\r\nTo: %s\r\nSubject: DSCC mail test (%s) %s\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nপরীক্ষামূলক ইমেইল / Test email, mode=%s, at %s\r\n' \
  "$FROM" "$TO" "$MODE" "$STAMP" "$MODE" "$STAMP" |
docker run --rm -i "${NET[@]}" "$CURL_IMAGE" -sS --fail-with-body "$URL" \
  --mail-from "$FROM" --mail-rcpt "$TO" "${ARGS[@]}" -T - \
  && echo "mail-test: sent via ${MODE} to ${TO}"
