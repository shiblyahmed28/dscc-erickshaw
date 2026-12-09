#!/usr/bin/env bash
# X10.6: write .env.prod for a DEMONSTRATION server reached by its IP address and ports, with the
# demo data (X10.4) and the mock payment and NID services. Secrets are generated here, on the
# server, and are never printed.
#   scripts/vm/make-env.sh <public IP>
# Citizen portal https://IP:8443 (http://IP:8080 redirects), officer portal https://IP:8453
# (http://IP:8090 redirects), mock NID portal http://IP:8030. Gmail and SMS: scripts/vm/set-keys.sh.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."

IP="${1:?usage: scripts/vm/make-env.sh <public IP>}"
ENV_FILE=.env.prod
[ -e "$ENV_FILE" ] && { echo "make-env: $ENV_FILE exists; it is left as it is" >&2; exit 1; }

env_set() { sed -i "/^$1=/d" "$ENV_FILE"; printf '%s=%s\n' "$1" "$2" >> "$ENV_FILE"; }
new_password() { printf 'Aa1-%s' "$(openssl rand -hex 10)"; }

install -m 600 .env.prod.example "$ENV_FILE"
infra/scripts/gen-secrets.sh | grep -E '^[A-Z0-9_]+=' | while IFS= read -r line; do
  env_set "${line%%=*}" "${line#*=}"
done

# its own Docker project: volumes of an earlier installation on this server are not touched
env_set COMPOSE_PROJECT_NAME dscc-erickshaw
env_set IMAGE_TAG erickshaw
env_set COMPOSE_PROFILES nidmock

env_set BIND_HOST 0.0.0.0
env_set PUBLIC_PORT 8080
env_set PUBLIC_HTTPS_PORT 8443
env_set OFFICER_PORT 8090
env_set OFFICER_HTTPS_PORT 8453
env_set PUBLIC_BASE_URL "https://$IP:8443"
env_set CITIZEN_BASE_URL "https://$IP:8443"
env_set OFFICER_BASE_URL "https://$IP:8453"
env_set PUBLIC_BASE_PATH ""
env_set TRUSTED_PROXY_COUNT 1
env_set DJANGO_ALLOWED_HOSTS "$IP,backend,localhost,127.0.0.1"
env_set DJANGO_SECURE_SSL_REDIRECT false
env_set DJANGO_SECURE_COOKIES true
env_set DJANGO_CSRF_TRUSTED_ORIGINS "https://$IP:8443,https://$IP:8453"
env_set DJANGO_CORS_ALLOWED_ORIGINS "https://$IP:8443,https://$IP:8453"

env_set BOOTSTRAP_ADMIN_EMAIL bootstrap@demo.example
env_set BOOTSTRAP_ADMIN_PASSWORD "$(new_password)"
env_set SUPER_ADMIN_EMAIL admin@demo.example
env_set SUPER_ADMIN_PASSWORD "$(new_password)"
env_set DSCC_ADMIN_EMAIL dscc.admin@demo.example
env_set DSCC_ADMIN_PASSWORD "$(new_password)"
env_set POLICE_ADMIN_EMAIL police.admin@demo.example
env_set POLICE_ADMIN_PASSWORD "$(new_password)"

# demonstration: invented records, no real money
env_set ALLOW_DEMO_SEED true
env_set DEMO_STAFF_PASSWORD "$(new_password)"
env_set DEMO_KEEP_PASSWORDS true
env_set PAYMENT_MODE mock
env_set PAYMENT_ALLOW_MOCK true

# mail and SMS wait for scripts/vm/set-keys.sh; until then nothing is sent
env_set EMAIL_MODE gmail
env_set EMAIL_HOST smtp.gmail.com
env_set EMAIL_PORT 587
env_set EMAIL_USE_TLS true
env_set EMAIL_HOST_USER not-set@demo.example
env_set EMAIL_HOST_PASSWORD not-set
env_set SMS_PROVIDER mock
env_set SMS_ALLOW_MOCK true

# the mock NID portal, public on 8030 (its own login)
env_set NID_VERIFY_PROVIDER mock
env_set NIDMOCK_BIND_HOST 0.0.0.0
env_set NIDMOCK_PUBLIC_HOST "$IP"
env_set NIDMOCK_PORT 8030
env_set NIDMOCK_ADMIN_PASSWORD "$(new_password)"

echo "make-env: $ENV_FILE written (mode 600). Keep a copy of it off the server."
