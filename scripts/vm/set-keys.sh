#!/usr/bin/env bash
# X10.6: type the Gmail and SMS keys on the server. Nothing is printed, nothing goes through a
# command line or a chat. An empty answer keeps what is there. Then the services are restarted.
#   scripts/vm/set-keys.sh
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
ENV_FILE="${ENV_FILE:-.env.prod}"
[ -f "$ENV_FILE" ] || { echo "set-keys: $ENV_FILE is missing" >&2; exit 1; }

env_set() {
  local value="$2"
  case "$value" in
    *\'*) echo "set-keys: a value with a ' cannot be stored; edit $ENV_FILE by hand" >&2; exit 1 ;;
  esac
  sed -i "/^$1=/d" "$ENV_FILE"
  printf "%s='%s'\n" "$1" "$value" >> "$ENV_FILE"  # quoted: a "$" in a key stays as it is
}

read -r -p "Gmail address that sends the mail (empty = skip): " mail_user
if [ -n "$mail_user" ]; then
  read -r -s -p "Gmail app password (hidden): " mail_pass; echo
  [ -n "$mail_pass" ] || { echo "set-keys: no password; nothing changed" >&2; exit 1; }
  env_set EMAIL_HOST_USER "$mail_user"
  env_set EMAIL_HOST_PASSWORD "${mail_pass// /}"  # Google shows it in groups of four
  env_set DEFAULT_FROM_EMAIL "DSCC E-Rickshaw <$mail_user>"
fi

read -r -s -p "CloudXino SMS API key (hidden, empty = skip): " sms_key; echo
if [ -n "$sms_key" ]; then
  read -r -s -p "CloudXino SMS API secret (hidden): " sms_secret; echo
  [ -n "$sms_secret" ] || { echo "set-keys: no secret; the SMS settings are unchanged" >&2; exit 1; }
  env_set SMS_API_URL "https://sms.cloudxino.com/api/v1/sms/send"
  env_set SMS_API_KEY "$sms_key"
  env_set SMS_API_SECRET "$sms_secret"
  sed -i -e '/^SMS_API_USER=/d' -e '/^SMS_HTTP_METHOD=/d' "$ENV_FILE"  # the former provider's
  env_set SMS_PROVIDER cloudxino
  env_set SMS_ALLOW_MOCK false
fi

docker compose --env-file "$ENV_FILE" -f docker-compose.prod.yml up -d
echo "set-keys: done. Test the SMS with:"
echo "  docker compose --env-file $ENV_FILE -f docker-compose.prod.yml exec backend python manage.py sms_test 01XXXXXXXXX"
