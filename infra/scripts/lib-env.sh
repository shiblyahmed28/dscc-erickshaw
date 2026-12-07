#!/usr/bin/env bash
# Safe .env reader: parses KEY=VALUE lines WITHOUT executing them as shell code
# (an unquoted app password with spaces would otherwise break `. ./.env`).
# Usage: source infra/scripts/lib-env.sh; load_env [.env]
load_env() {
  local file="${1:-.env}" line key val
  [ -f "$file" ] || { echo "missing $file" >&2; return 1; }
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"; val="${line#*=}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    if [[ "$val" =~ ^\"(.*)\"$ ]]; then val="${BASH_REMATCH[1]}"
    elif [[ "$val" =~ ^\'(.*)\'$ ]]; then val="${BASH_REMATCH[1]}"; fi
    export "$key=$val"
  done < "$file"
}

# X10.2: the published ports, with their defaults (the older *_HOST_PORT names still work).
# Call after load_env.
resolve_ports() {
  CITIZEN_PORT="${CITIZEN_PORT:-8080}"
  OFFICER_PORT="${OFFICER_PORT:-8090}"
  KEYCLOAK_HOST_PORT="${KEYCLOAK_HOST_PORT:-8081}"
  NIDMOCK_PORT="${NIDMOCK_PORT:-8030}"
  MAILPIT_UI_PORT="${MAILPIT_UI_PORT:-${MAILPIT_UI_HOST_PORT:-8025}}"
  MINIO_CONSOLE_PORT="${MINIO_CONSOLE_PORT:-${MINIO_CONSOLE_HOST_PORT:-9001}}"
  MINIO_API_PORT="${MINIO_API_PORT:-${MINIO_API_HOST_PORT:-9002}}"
  DB_HOST_PORT="${DB_HOST_PORT:-${POSTGRES_HOST_PORT:-5433}}"
}
