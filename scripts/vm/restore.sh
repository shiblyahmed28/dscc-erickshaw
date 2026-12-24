#!/usr/bin/env bash
# Put a backup made by backup.sh back (X10.6). THIS REPLACES the databases and the stored files.
#   scripts/vm/restore.sh backups/vm/20261210_023000
# It asks for the word "yes" first. Use the same .env.prod (the same encryption keys) as when the
# backup was made.
set -euo pipefail

cd "$(dirname "$0")/../.."
ENV_FILE="${ENV_FILE:-.env.prod}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
dc() { docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"; }

SRC="${1:?usage: scripts/vm/restore.sh <backup folder>}"
for part in app.sql.gz keycloak.sql.gz files.tar.gz; do
  [ -f "$SRC/$part" ] || { echo "restore: $SRC/$part is missing" >&2; exit 1; }
  gzip -t "$SRC/$part"
done
SRC="$(cd "$SRC" && pwd)"

project="$(dc config | sed -n 's/^name: //p')"
echo "This DELETES the current databases and files of the Docker project '$project'"
echo "and loads $SRC."
read -r -p "Type yes to continue: " answer
[ "$answer" = "yes" ] || { echo "restore: nothing was changed"; exit 1; }

dc stop web backend worker beat keycloak minio

recreate='psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE)" -c "CREATE DATABASE \"$POSTGRES_DB\""'
load='psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -q'
for pair in "db app.sql.gz" "keycloak-db keycloak.sql.gz"; do
  read -r service file <<< "$pair"
  dc exec -T "$service" sh -c "$recreate"
  gunzip -c "$SRC/$file" | dc exec -T "$service" sh -c "$load" > /dev/null
done

minio="$(dc ps -a -q minio)"
docker run --rm --volumes-from "$minio" -v "$SRC:/in:ro" postgres:16-alpine \
  sh -c 'find /data -mindepth 1 -delete && tar xzf /in/files.tar.gz -C /data'

# --build: after a rollback the checked-out code is older than the images, and the old images
# would migrate the restored database forward again
dc up -d --build
echo "restore: done"
