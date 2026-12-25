#!/usr/bin/env bash
# DOC1: the screenshots of the proposal and the user manual (frontend/e2e/docs/README.md).
# Everything runs on a throwaway Compose project (dscc-shots) with its own ports, secrets and
# volumes, mock payment and SMS, and the mail catcher: nothing real is sent, the dev stack and
# its database are not touched.
#   stack.sh all       start, seed, prepare, capture (web, then mobile), build dist/docs-screens.zip
#   stack.sh up        start the stack (writes the env file the first time)
#   stack.sh seed      the demo data (safe to repeat)
#   stack.sh prepare   the records the shots need (safe to repeat)
#   stack.sh capture   the screenshots; SHOTS="S-05 S-14" and LANGS="en" narrow the run
#   stack.sh zip       manifest and zip
#   stack.sh down      stop; the volumes are kept
set -euo pipefail
cd "$(dirname "$0")/../../.."

HERE=frontend/e2e/docs
OUT=$HERE/out
# another name gives another, empty stack with its own volumes (a clean run beside an old one)
PROJECT=${SHOTS_PROJECT:-dscc-shots}
ENV_FILE=backups/docs-shots.env

dc() {
  docker compose -p "$PROJECT" --env-file "$ENV_FILE" -f docker-compose.yml \
    -f "$HERE/compose.shots.yml" "$@"
}
env_set() {
  sed -i "/^$1=/d" "$ENV_FILE"
  printf '%s=%s\n' "$1" "$2" >>"$ENV_FILE"
}
env_get() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -1; }
new_password() { printf 'Aa1-%s' "$(openssl rand -hex 10)"; }

make_env() {
  [ -f "$ENV_FILE" ] && return 0
  mkdir -p backups
  # from the example, never from .env: no real mail account, SMS key or administrator address
  install -m 600 .env.example "$ENV_FILE"
  infra/scripts/gen-secrets.sh | grep -E '^[A-Z0-9_]+=' | while IFS= read -r line; do
    env_set "${line%%=*}" "${line#*=}"
  done
  env_set COMPOSE_PROJECT_NAME "$PROJECT"
  env_set COMPOSE_PROFILES backend,frontend
  env_set BIND_HOST 127.0.0.1
  env_set CITIZEN_PORT 18480
  env_set OFFICER_PORT 18490
  env_set KEYCLOAK_HOST_PORT 18481
  env_set NIDMOCK_PORT 18430
  env_set MAILPIT_UI_PORT 18425
  env_set MINIO_CONSOLE_PORT 18401
  env_set MINIO_API_PORT 18402
  env_set DB_HOST_PORT 18433
  env_set EMAIL_MODE mailpit
  env_set SMS_PROVIDER mock
  env_set PAYMENT_MODE mock
  env_set NATIONAL_NID_PEPPER "$(openssl rand -hex 32)"
  env_set SEED_ADMIN_EMAILS ""
  env_set SUPER_ADMIN_EMAIL admin@demo.example
  env_set SUPER_ADMIN_PASSWORD "$(new_password)"
  env_set DEV_SEED_PASSWORD "$(new_password)"
  env_set DEMO_STAFF_PASSWORD "$(new_password)"
  env_set DEMO_KEEP_PASSWORDS true
  env_set VITE_APP_VERSION 1.0
  env_set OTP_MAX_PER_IP_PER_HOUR 500
  env_set SIGNUP_MAX_PER_IP_PER_HOUR 1000
  env_set API_RATE_USER 6000/min
  env_set API_RATE_ANON 600/min
  env_set CITIZEN_STEP_RATE 600/min
  env_set CITIZEN_NID_TRY_RATE 600/hour
}

wait_backend() {
  local i
  for i in $(seq 1 120); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$PROJECT-backend-1" 2>/dev/null)" = healthy ] \
      && [ "$(docker inspect -f '{{.State.Status}}' "$PROJECT-seed-admins-1" 2>/dev/null)" = exited ] \
      && [ "$(docker inspect -f '{{.State.Health.Status}}' "$PROJECT-frontend-1" 2>/dev/null)" = healthy ] \
      && return 0
    sleep 5
  done
  echo "docs-shots: the stack did not become ready" >&2
  return 1
}

up() {
  make_env
  mkdir -p "$OUT/sheet"
  dc up -d
  dc exec -T db sh /docker-entrypoint-initdb.d/02-nidmock.sh >/dev/null
  dc up -d
  wait_backend
}

seed() {
  mkdir -p "$OUT/sheet"
  dc --profile demo run --rm -T demo-seed
}

# prepare.py prints one line, "DOCSHOTS {json}": the ids and logins the spec reads
prepare() {
  local log
  mkdir -p "$OUT"
  log="$(dc exec -T backend python manage.py shell -v 0 <"$HERE/prepare.py" 2>&1)" ||
    { printf '%s\n' "$log" | tail -40 >&2; return 1; }
  printf '%s\n' "$log" | sed -n 's/^DOCSHOTS //p' >"$OUT/context.json"
  [ -s "$OUT/context.json" ] || { printf '%s\n' "$log" | tail -40 >&2; return 1; }
}

# the browser runs in the Playwright image of the compose file; forward.mjs passes the localhost ports on
browse() {
  local only="$1" not="$2" status=0
  dc --profile e2e run --rm -T --no-deps -e "SHOTS=$only" -e "SHOT_NOT=$not" \
    -e "SHOT_LANGS=${LANGS:-en bn}" -e "SHOT_UID=$(id -u):$(id -g)" --entrypoint sh e2e -c '
      (npm ls @playwright/test >/dev/null 2>&1 || npm ci --no-audit --no-fund) || exit 1
      node /e2e/forward.mjs &
      npx playwright test -c e2e/docs/playwright.config.ts
      status=$?
      chown -R "$SHOT_UID" /app/e2e/docs/out
      exit $status' || status=$?
  return $status
}

# S-07 shows the refusal of the per-NID limit. By default the rule only warns and flags the
# application, so for that one shot an administrator's other choice, BLOCK, is set on this stack;
# the other screens (the settings page among them) show the default.
limit_mode() {
  dc exec -T backend python manage.py shell -v 0 <<PY
from apps.core.models import RegulatoryRule

for rule in RegulatoryRule.objects.filter(code="MAX_REG_PER_NID", effective_to__isnull=True):
    rule.value = {**rule.value, "mode": "$1"}
    rule.save(update_fields=["value", "updated_at"])
PY
}

# page 1 of each downloaded PDF as an image (poppler-utils on this machine)
pdf_pages() {
  local file
  for file in "$OUT"/pdf/*.pdf; do
    [ -e "$file" ] || continue
    pdftoppm -r 110 -png -singlefile "$file" "${file%.pdf}"
  done
}

capture() {
  local status=0
  if [ -z "${SHOTS:-}" ] || [[ " $SHOTS " == *" S-07 "* ]]; then
    limit_mode BLOCK
    browse S-07 "" || status=1
    limit_mode WARN
  fi
  if [ "${SHOTS:-}" != S-07 ]; then
    browse "${SHOTS:-}" S-07 || status=1
  fi
  pdf_pages
  return $status
}

pack() {
  python3 -I "$HERE/build_manifest.py" "$OUT" dist/docs-screens.zip
}

case "${1:-}" in
  up) up ;;
  seed) seed ;;
  prepare) prepare ;;
  capture) capture ;;
  zip) pack ;;
  down) dc --profile demo --profile e2e down ;;
  all)
    up
    seed
    prepare
    status=0
    capture || status=1
    bash scripts/docs/mobile_shots.sh || status=1 # records why when there is no emulator
    pack
    exit $status
    ;;
  dc)
    shift
    dc "$@"
    ;;
  *)
    echo "usage: $0 all|up|seed|prepare|capture|zip|down" >&2
    exit 2
    ;;
esac
