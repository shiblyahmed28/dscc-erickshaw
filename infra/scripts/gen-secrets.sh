#!/usr/bin/env bash
# Prints fresh random values for every secret in .env.example. Paste into .env.
set -euo pipefail
r() { openssl rand -base64 "$1" | tr -d '\n=+/' | cut -c1-"${2:-$1}"; }
cat <<OUT
POSTGRES_PASSWORD=$(r 24 24)
KC_DB_PASSWORD=$(r 24 24)
KC_BOOTSTRAP_ADMIN_PASSWORD=$(r 24 24)
KEYCLOAK_ADMIN_CLIENT_SECRET=$(r 32 32)
MINIO_ROOT_PASSWORD=$(r 24 24)
S3_SECRET_KEY=$(r 32 32)
DJANGO_SECRET_KEY=$(r 64 64)
PII_ENCRYPTION_KEY=$(openssl rand -base64 32)
PII_HASH_PEPPER=$(r 48 48)
RIDE_JWT_SIGNING_KEY=$(openssl rand -hex 32)
NIDMOCK_SECRET_KEY=$(r 48 48)
NIDMOCK_API_KEY=$(r 32 32)
NIDMOCK_DB_PASSWORD=$(r 24 24)
OUT
