#!/usr/bin/env bash
# X10.6: the VM deployment rehearsed on this machine: the production build, behind a front nginx of
# the VM's version that includes infra/vm/nginx-spectrumbd.conf, on a made-up domain (.test never
# resolves on the internet, so nothing here can reach the real server). Nothing is sent: mail goes
# to the test catcher, SMS and payments are mocks.
#   scripts/vm/rehearse.sh up     build and start, then load the demo data
#   scripts/vm/rehearse.sh test   the browser checks (frontend/e2e/prefix.spec.ts)
#   scripts/vm/rehearse.sh down   stop (the volumes are kept)
set -euo pipefail
cd "$(dirname "$0")/../.."

DOMAIN=spectrumbd.test
BASE="https://$DOMAIN/erickshaw"
ENV_FILE=backups/rehearsal.env
FRONT="$PWD/backups/rehearsal-front"
FRONT_NAME=dscc-rehearsal-front

dc() { docker compose -p dscc-rehearsal --env-file "$ENV_FILE" -f docker-compose.prod.yml "$@"; }
env_set() { sed -i "/^$1=/d" "$ENV_FILE"; printf '%s=%s\n' "$1" "$2" >> "$ENV_FILE"; }
env_get() { sed -n "s/^$1=//p" "$ENV_FILE" | tail -1; }
new_password() { printf 'Aa1-%s' "$(openssl rand -hex 10)"; }

make_env() {
  [ -f "$ENV_FILE" ] && return 0
  mkdir -p backups
  install -m 600 .env.prod.example "$ENV_FILE"
  infra/scripts/gen-secrets.sh | grep -E '^[A-Z0-9_]+=' | while IFS= read -r line; do
    env_set "${line%%=*}" "${line#*=}"
  done
  env_set IMAGE_TAG rehearsal
  env_set PUBLIC_BASE_URL "$BASE"
  env_set PUBLIC_BASE_PATH /erickshaw
  env_set CITIZEN_BASE_URL ""
  env_set OFFICER_BASE_URL ""
  env_set BIND_HOST 127.0.0.1
  env_set PUBLIC_PORT 18080
  env_set PUBLIC_HTTPS_PORT 8443
  env_set OFFICER_PORT 18090
  env_set OFFICER_HTTPS_PORT 8453
  env_set TRUSTED_PROXY_COUNT 2
  env_set DJANGO_ALLOWED_HOSTS "$DOMAIN,backend,localhost"
  env_set DJANGO_SECURE_SSL_REDIRECT true
  env_set DJANGO_SECURE_COOKIES true
  env_set DJANGO_CSRF_TRUSTED_ORIGINS "https://$DOMAIN"
  env_set DJANGO_CORS_ALLOWED_ORIGINS "https://$DOMAIN"
  env_set SEED_ADMIN_EMAILS ""
  env_set BOOTSTRAP_ADMIN_EMAIL bootstrap@demo.example
  env_set BOOTSTRAP_ADMIN_PASSWORD "$(new_password)"
  env_set SUPER_ADMIN_EMAIL admin@demo.example
  env_set SUPER_ADMIN_PASSWORD "$(new_password)"
  env_set EMAIL_MODE gmail
  env_set EMAIL_HOST mailpit
  env_set EMAIL_PORT 1025
  env_set EMAIL_USE_TLS false
  env_set EMAIL_HOST_USER rehearsal@demo.example
  env_set EMAIL_HOST_PASSWORD unused
  env_set MAILPIT_UI_PASSWORD "$(new_password)"
  env_set PAYMENT_MODE mock
  env_set PAYMENT_ALLOW_MOCK true
  env_set SMS_PROVIDER mock
  env_set SMS_ALLOW_MOCK true
  env_set ALLOW_DEMO_SEED true
  env_set DEMO_STAFF_PASSWORD "$(new_password)"
  env_set DEMO_KEEP_PASSWORDS true
}

# added after the first rehearsal files were made: only what is missing is written
ensure() { grep -q "^$1=" "$ENV_FILE" && [ -n "$(env_get "$1")" ] || env_set "$1" "$2"; }
ensure_nidmock() {
  ensure COMPOSE_PROJECT_NAME dscc-rehearsal  # as on the VM, so backup.sh and restore.sh find it
  ensure COMPOSE_PROFILES mailtest,nidmock
  ensure NID_VERIFY_PROVIDER mock
  [ "$(env_get NID_VERIFY_PROVIDER)" = mock ] || env_set NID_VERIFY_PROVIDER mock
  ensure NIDMOCK_SECRET_KEY "$(openssl rand -hex 32)"
  ensure NIDMOCK_API_KEY "$(openssl rand -hex 24)"
  ensure NIDMOCK_DB_PASSWORD "$(openssl rand -hex 16)"
  ensure NIDMOCK_PORT 18030
}

front_up() {
  mkdir -p "$FRONT"
  [ -f "$FRONT/tls.crt" ] || openssl req -x509 -newkey rsa:2048 -nodes -days 30 \
    -keyout "$FRONT/tls.key" -out "$FRONT/tls.crt" -subj "/CN=$DOMAIN" \
    -addext "subjectAltName=DNS:$DOMAIN" 2>/dev/null
  cat > "$FRONT/default.conf" <<CONF
server { listen 127.0.0.1:80; server_name $DOMAIN; return 301 https://\$host\$request_uri; }
server {
    listen 127.0.0.1:443 ssl;
    server_name $DOMAIN;
    ssl_certificate /etc/rehearsal/tls.crt;
    ssl_certificate_key /etc/rehearsal/tls.key;
    include /etc/nginx/snippets/dscc-erickshaw.conf;
    location / { default_type text/plain; return 200 "existing site"; }
}
CONF
  docker rm -f "$FRONT_NAME" >/dev/null 2>&1 || true
  docker run -d --name "$FRONT_NAME" --network host \
    -v "$FRONT/default.conf:/etc/nginx/conf.d/default.conf:ro" \
    -v "$PWD/infra/vm/nginx-spectrumbd.conf:/etc/nginx/snippets/dscc-erickshaw.conf:ro" \
    -v "$FRONT:/etc/rehearsal:ro" \
    nginx:1.18-alpine >/dev/null
}

up() {
  make_env
  ensure_nidmock
  dc up -d db
  dc exec -T db sh -c 'until pg_isready -q; do sleep 1; done; sh /docker-entrypoint-initdb.d/02-nidmock.sh'
  dc up -d --build
  dc exec -T nidmock python manage.py seed_records
  front_up
  dc --profile demo run --rm -T demo-seed
}

# the browser test enrols the administrator's authenticator: remove an earlier one first
forget_authenticator() {
  dc exec -T backend python manage.py shell -v 0 <<'PY'
from apps.iam import keycloak_admin as ka

user = ka.find_user_by_email("admin@demo.example")
for credential in ka._request("GET", f"/users/{user['id']}/credentials").json():
    if credential["type"] == "otp":
        ka._request("DELETE", f"/users/{user['id']}/credentials/{credential['id']}")
ka._request("PUT", f"/users/{user['id']}", json={"requiredActions": ["CONFIGURE_TOTP"]})
PY
}

browser() {
  forget_authenticator
  local image
  image="$(sed -n 's/^ *image: \(mcr.microsoft.com\/playwright:.*\)$/\1/p' docker-compose.yml)"
  PREFIX_QR="$(grep -m1 -oE "$BASE/q/[A-Za-z0-9_-]+" backups/demo-sheet.md)" \
    || { echo "the demo sheet has no QR address under $BASE (run: make up-rehearsal)"; exit 1; }
  PREFIX_CITIZEN="$(grep -m1 -oE '013000[0-9]{5}' backups/demo-sheet.md)"
  PREFIX_PASSWORD="$(env_get DEMO_STAFF_PASSWORD)"
  PREFIX_ADMIN_PASSWORD="$(env_get SUPER_ADMIN_PASSWORD)"
  PREFIX_MAILPIT_PASSWORD="$(env_get MAILPIT_UI_PASSWORD)"
  export PREFIX_QR PREFIX_CITIZEN PREFIX_PASSWORD PREFIX_ADMIN_PASSWORD PREFIX_MAILPIT_PASSWORD
  docker run --rm --network host --add-host "$DOMAIN:127.0.0.1" --shm-size 2g \
    -v "$PWD/frontend:/app" -v dscc_e2e_node_modules:/app/node_modules -w /app \
    -e CI=1 -e PW_OUTPUT_DIR=/tmp/pw-results -e "PREFIX_BASE=$BASE" \
    -e PREFIX_QR -e PREFIX_CITIZEN -e PREFIX_PASSWORD -e PREFIX_ADMIN_PASSWORD \
    -e PREFIX_MAILPIT_PASSWORD "$image" npx playwright test -c playwright.prefix.config.ts
}

case "${1:-}" in
  up) up ;;
  test) browser ;;
  down)
    docker rm -f "$FRONT_NAME" >/dev/null 2>&1 || true
    dc down
    ;;
  *) echo "usage: $0 up|test|down" >&2; exit 2 ;;
esac
