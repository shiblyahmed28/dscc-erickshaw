#!/usr/bin/env bash
# DOC1: the screenshots of the proposal and the user manual (frontend/e2e/docs/README.md).
# Everything runs on a throwaway Compose project (dscc-shots) with its own ports, secrets and
# volumes, mock payment and SMS, and the mail catcher: nothing real is sent, the dev stack and
# its database are not touched.
#   stack.sh all       start, seed, prepare, capture, build dist/docs-screens.zip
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
ENV_FILE=backups/docs-shots.env

dc() {
  docker compose -p dscc-shots --env-file "$ENV_FILE" -f docker-compose.yml \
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
  env_set COMPOSE_PROJECT_NAME dscc-shots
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
    [ "$(docker inspect -f '{{.State.Health.Status}}' dscc-shots-backend-1 2>/dev/null)" = healthy ] \
      && [ "$(docker inspect -f '{{.State.Status}}' dscc-shots-seed-admins-1 2>/dev/null)" = exited ] \
      && [ "$(docker inspect -f '{{.State.Health.Status}}' dscc-shots-frontend-1 2>/dev/null)" = healthy ] \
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

prepare() {
  dc exec -T backend python manage.py shell -v 0 <"$HERE/prepare.py"
}

# the browser runs in the Playwright image of the compose file, on the host network
capture() {
  local status=0
  dc --profile e2e run --rm -T --no-deps -e "SHOTS=${SHOTS:-}" -e "SHOT_LANGS=${LANGS:-en bn}" \
    -e "SHOT_UID=$(id -u):$(id -g)" --entrypoint sh e2e -c '
      (npm ls @playwright/test >/dev/null 2>&1 || npm ci --no-audit --no-fund) || exit 1
      npx playwright test -c playwright.docs.config.ts
      status=$?
      chown -R "$SHOT_UID" /app/e2e/docs/out
      exit $status' || status=$?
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
    capture
    pack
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
