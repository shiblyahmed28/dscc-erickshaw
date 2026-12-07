#!/usr/bin/env bash
# X10.2 (`make e2e-ports`): restart the stack on other ports, run the specs that prove logins, QR
# links, homepage links and the mock NID address, then put the stack back on the ports of .env.
# Containers are recreated, never volumes. Override a port by setting it before the command:
#   CITIZEN_PORT=9080 OFFICER_PORT=9090 NIDMOCK_PORT=9030 make e2e-ports
set -euo pipefail
cd "$(dirname "$0")/../.."

SPECS=("${@:-}")
[ -n "${SPECS[0]}" ] || SPECS=(ports two-ports homepage auth-guard auth-staff auth-citizen enforcement-qr files-audit)
ALT_CITIZEN="${CITIZEN_PORT:-9080}"
ALT_OFFICER="${OFFICER_PORT:-9090}"
ALT_NIDMOCK="${NIDMOCK_PORT:-9030}"
ALT_KEYCLOAK="${KEYCLOAK_HOST_PORT:-9081}"
PORT_VARS=(CITIZEN_PORT OFFICER_PORT NIDMOCK_PORT KEYCLOAK_HOST_PORT)

restore() {
  echo "e2e-ports: putting the stack back on the ports of .env"
  env "${PORT_VARS[@]/#/--unset=}" docker compose up -d
  bash infra/scripts/wait-healthy.sh
}

# the subshell keeps the other ports (and the addresses built from them) away from the restore
run_on_other_ports() (
  export CITIZEN_PORT="$ALT_CITIZEN" OFFICER_PORT="$ALT_OFFICER" NIDMOCK_PORT="$ALT_NIDMOCK" \
    KEYCLOAK_HOST_PORT="$ALT_KEYCLOAK"
  # set here, because a line in .env would otherwise win over the port
  export CITIZEN_BASE_URL="http://localhost:${CITIZEN_PORT}"
  export OFFICER_BASE_URL="http://localhost:${OFFICER_PORT}"
  export PUBLIC_BASE_URL="$CITIZEN_BASE_URL"
  export KEYCLOAK_PUBLIC_URL="http://localhost:${KEYCLOAK_HOST_PORT}"
  export VITE_KEYCLOAK_URL="$KEYCLOAK_PUBLIC_URL"
  export NIDMOCK_PUBLIC_URL="http://localhost:${NIDMOCK_PORT}"
  export HOME_CITIZEN_URL="${CITIZEN_BASE_URL}/citizen/"
  export HOME_OFFICER_URL="${OFFICER_BASE_URL}/officer/"
  docker compose up -d
  bash infra/scripts/wait-healthy.sh
  curl -fsS --retry 30 --retry-delay 2 --retry-all-errors -o /dev/null "${NIDMOCK_PUBLIC_URL}/login/"
  docker compose --profile e2e run --rm e2e "${SPECS[@]/%/.spec.ts}"
)

trap restore EXIT
run_on_other_ports
