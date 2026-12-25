#!/usr/bin/env bash
# X18: the isolated QA stack. Everything here runs in the Compose project `dscc-qa`, with its own
# `.env.qa`, ports (+200), network and volumes. It never reads `.env` and never touches `dscc`.
#
#   qa.sh env              write .env.qa if it is missing (fresh secrets, never printed)
#   qa.sh up               start the stack, wait until healthy, create the e2e logins
#   qa.sh seed             the demo set, then the QA seed and the e2e setup (all safe to run again)
#   qa.sh run <target...>  run Makefile targets against the QA stack (qa.sh run ci)
#   qa.sh fresh            the first-day browser test (only right after `up` on empty volumes)
#   qa.sh compose <args>   docker compose against the QA stack
#   qa.sh down             stop it (the data stays)
#   qa.sh reset            delete the QA volumes and start again (asks; QA_YES=1 skips the question)
set -euo pipefail
cd "$(dirname "$0")/../.."

readonly PROJECT=dscc-qa
readonly ENV_FILE=.env.qa

# Docker Compose reads these, so every `docker compose` below (Makefile targets too) is the QA one.
export COMPOSE_PROJECT_NAME="$PROJECT"
export COMPOSE_ENV_FILES="$ENV_FILE"
export COMPOSE_FILE="docker-compose.yml:docker-compose.qa.yml"
export COMPOSE_PROFILES="backend,frontend"
# a port or address already exported in this shell would win over .env.qa
unset CITIZEN_PORT OFFICER_PORT KEYCLOAK_HOST_PORT NIDMOCK_PORT MAILPIT_UI_PORT \
  MINIO_CONSOLE_PORT MINIO_API_PORT DB_HOST_PORT PUBLIC_BASE_URL CITIZEN_BASE_URL \
  OFFICER_BASE_URL KEYCLOAK_PUBLIC_URL NIDMOCK_PUBLIC_URL S3_PUBLIC_ENDPOINT

secret() { openssl rand -hex "${1:-24}"; }
# meets the password policy: upper, lower, digit, 12+ characters
password() { printf 'Qa1-%s' "$(openssl rand -hex 10)"; }

set_var() { # key value
  local tmp
  tmp="$(mktemp)"
  awk -v k="$1" -v v="$2" -F= '
    $1 == k || $1 == "# " k { if (!done) { print k "=" v; done = 1 }; next }
    { print }
    END { if (!done) print k "=" v }' "$ENV_FILE" >"$tmp"
  cat "$tmp" >"$ENV_FILE"
  rm -f "$tmp"
}

make_env() {
  if [ -f "$ENV_FILE" ]; then
    # X18 B-004: the automated tests keep their files in a bucket of their own
    grep -q '^S3_TEST_BUCKET=' "$ENV_FILE" || set_var S3_TEST_BUCKET dscc-er-test
    return 0
  fi
  (umask 077 && cp .env.example "$ENV_FILE" && chmod 600 "$ENV_FILE")
  set_var COMPOSE_PROJECT_NAME "$PROJECT"
  set_var BIND_HOST 127.0.0.1
  set_var CITIZEN_PORT 8280
  set_var OFFICER_PORT 8290
  set_var KEYCLOAK_HOST_PORT 8281
  set_var NIDMOCK_PORT 8230
  set_var MAILPIT_UI_PORT 8225
  set_var MINIO_CONSOLE_PORT 9201
  set_var MINIO_API_PORT 9202
  set_var DB_HOST_PORT 5633
  set_var S3_TEST_BUCKET dscc-er-test
  local key
  for key in POSTGRES_PASSWORD KC_DB_PASSWORD KC_BOOTSTRAP_ADMIN_PASSWORD MINIO_ROOT_PASSWORD \
    S3_SECRET_KEY KEYCLOAK_ADMIN_CLIENT_SECRET DJANGO_SECRET_KEY PII_HASH_PEPPER \
    NIDMOCK_DB_PASSWORD NATIONAL_NID_PEPPER; do
    set_var "$key" "$(secret)"
  done
  set_var PII_ENCRYPTION_KEY "$(openssl rand -base64 32)"
  for key in DEV_SEED_PASSWORD DEMO_STAFF_PASSWORD SUPER_ADMIN_PASSWORD; do
    set_var "$key" "$(password)"
  done
  set_var DEMO_KEEP_PASSWORDS true
  set_var SEED_ADMIN_EMAILS ""
  # test-only TOTP secret of the QA officers (Keycloak stores these characters as the key)
  set_var QA_TOTP_SECRET "$(secret 10)"
  # nothing leaves the machine: SMS to the log, mail to Mailpit, payments to the mock
  set_var SMS_PROVIDER mock
  set_var SMS_API_KEY ""
  set_var SMS_API_SECRET ""
  set_var EMAIL_MODE mailpit
  set_var PAYMENT_MODE mock
  # the browser suites sign up many citizens from one address
  set_var OTP_MAX_PER_IP_PER_HOUR 500
  set_var SIGNUP_MAX_PER_IP_PER_HOUR 500
  echo "qa: wrote $ENV_FILE (git-ignored)"
}

# refuse to go on if anything resolves to another project (the one guard that matters)
guard() {
  local name
  name="$(docker compose config --format json | python3 -I -c 'import json,sys; print(json.load(sys.stdin)["name"])')"
  [ "$name" = "$PROJECT" ] || { echo "qa: refused, compose project is '$name', not '$PROJECT'" >&2; exit 1; }
}

# the browser suites use one officer who inspects and countersigns (frontend/e2e/README.md). Turn
# the setting off again (value=False) before the tests of W15, which check the two-officer rule.
e2e_setting() {
  docker compose exec -T backend python manage.py shell -c '
from django.conf import settings
assert settings.DEBUG
from apps.core import settings_services
settings_services.change_setting(actor=None, key="COUNTERSIGN_SAME_OFFICER_ALLOWED", value=True,
    effective_from=None, reason="QA e2e: one test officer inspects and countersigns", dry_run=False)' >/dev/null
  # B-006: the demo data leaves a committee round open; the specs that make their own committee
  # need none (infra/scripts/qa_close_rounds.py decides it through the services)
  docker compose exec -T backend python manage.py shell <infra/scripts/qa_close_rounds.py
}

up() {
  docker compose up -d
  WAIT_TIMEOUT="${WAIT_TIMEOUT:-900}" bash infra/scripts/wait-healthy.sh
  # the masters and the administrators are still being written when the services turn healthy
  docker compose wait seed-admins >/dev/null || {
    echo "qa: migrate or the masters failed; see: infra/scripts/qa.sh compose logs seed-admins" >&2
    exit 1
  }
  # the node_modules volume starts from whatever image is here, which may predate package.json
  docker compose exec -T frontend sh -c \
    'npm ls --depth=0 >/dev/null 2>&1 || npm ci --no-audit --no-fund' >/dev/null
  docker compose exec -T backend python manage.py seed_dev_users >/dev/null
  e2e_setting
  echo "qa: up (citizen http://localhost:8280, officer http://localhost:8290, mail http://localhost:8225)"
}

cmd="${1:-}"
[ $# -gt 0 ] && shift
case "$cmd" in
  env) make_env ;;
  up) make_env; guard; up ;;
  seed)
    make_env; guard
    # --no-deps: the stack is up; Compose would otherwise repeat every one-shot first
    docker compose --profile demo run --rm --no-deps demo-seed
    docker compose exec -T backend python manage.py seed_qa
    # the demo set opens a committee round again; the e2e setup closes it (B-023: a re-seeded
    # stack made licensing.spec and manufacturer.spec fail until this was run by hand)
    e2e_setting
    ;;
  run)
    make_env; guard
    [ $# -gt 0 ] || { echo "usage: qa.sh run <make target...>" >&2; exit 2; }
    make --no-print-directory "$@"
    ;;
  fresh)
    make_env; guard
    # the names only: the values stay in the environment and off the command line
    SUPER_ADMIN_EMAIL="$(sed -n 's/^SUPER_ADMIN_EMAIL=//p' "$ENV_FILE" | tail -1)"
    SUPER_ADMIN_PASSWORD="$(sed -n 's/^SUPER_ADMIN_PASSWORD=//p' "$ENV_FILE" | tail -1)"
    export SUPER_ADMIN_EMAIL SUPER_ADMIN_PASSWORD
    docker compose --profile e2e run --rm -e E2E_FRESH=1 -e SUPER_ADMIN_EMAIL \
      -e SUPER_ADMIN_PASSWORD e2e e2e/fresh-setup.spec.ts
    ;;
  e2e-setting) make_env; guard; e2e_setting ;;
  compose) make_env; guard; docker compose "$@" ;;
  down) make_env; guard; docker compose --profile demo --profile e2e down ;;
  reset)
    make_env; guard
    if [ "${QA_YES:-}" != 1 ]; then
      read -r -p "This DELETES every volume of the project $PROJECT (never of 'dscc'). Type 'yes': " answer
      [ "$answer" = yes ] || { echo "qa: aborted"; exit 1; }
    fi
    docker compose --profile demo --profile e2e down -v
    up
    ;;
  *) sed -n '2,14p' "$0"; exit 2 ;;
esac
