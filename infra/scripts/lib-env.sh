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
