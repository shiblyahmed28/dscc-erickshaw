#!/usr/bin/env bash
# Daily backup of the running stack (X10.6): both databases and the stored files.
#   scripts/vm/backup.sh [folder]          default folder: <project>/backups/vm
# Cron (root), 02:30 every night:
#   30 2 * * * /opt/dscc-erickshaw/scripts/vm/backup.sh >> /var/log/dscc-backup.log 2>&1
# Backups older than KEEP_DAYS (14) are removed. .env.prod is NOT copied: keep a copy of it
# somewhere else; without PII_ENCRYPTION_KEY and PII_HASH_PEPPER the stored NIDs cannot be read.
set -euo pipefail
umask 077

cd "$(dirname "$0")/../.."
ENV_FILE="${ENV_FILE:-.env.prod}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
KEEP_DAYS="${KEEP_DAYS:-14}"
ROOT="${1:-$PWD/backups/vm}"
DEST="$ROOT/$(date +%Y%m%d_%H%M%S)"
dc() { docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"; }

# which installation this is (a VM can hold more than one)
project="$(dc config | sed -n 's/^name: //p')"
echo "backup: Docker project $project"
mkdir -p "$DEST"

dc exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$DEST/app.sql.gz"
dc exec -T keycloak-db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$DEST/keycloak.sql.gz"

minio="$(dc ps -q minio)"
[ -n "$minio" ] || { echo "backup: minio is not running" >&2; exit 1; }
docker run --rm --volumes-from "$minio:ro" -v "$DEST:/out" postgres:16-alpine \
  tar czf /out/files.tar.gz -C /data .

for part in app.sql.gz keycloak.sql.gz files.tar.gz; do
  gzip -t "$DEST/$part"
done

# only folders this script made (their name is a date) are ever removed
find "$ROOT" -mindepth 1 -maxdepth 1 -type d -name '20??????_??????' -mtime "+$KEEP_DAYS" \
  -exec rm -rf {} +

echo "backup: $DEST ($(du -sh "$DEST" | cut -f1))"
