#!/bin/sh
# The mock NID portal (R3.3, dev/demo only) keeps its own database and user on this server.
# Idempotent: runs on a fresh volume, and `make nidmock-up` runs it again on an existing one.
set -e
PW="${NIDMOCK_DB_PASSWORD:-nidmock-dev}"
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'nidmock') THEN
    CREATE ROLE nidmock LOGIN PASSWORD '$PW' CREATEDB;
  END IF;
END \$\$;
SELECT 'CREATE DATABASE nidmock OWNER nidmock'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'nidmock')\gexec
SQL
