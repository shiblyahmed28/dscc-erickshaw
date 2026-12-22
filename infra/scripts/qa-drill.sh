#!/usr/bin/env bash
# X18-T8: the backup and restore drill on the QA stack (project `dscc-qa` only; never `dscc`).
#   qa-drill.sh backup <folder>     both databases and the stored files, plus facts.txt (row counts
#                                   and the SHA-256 of a few stored files)
#   qa-drill.sh restore <folder>    load them back into the running stack (replaces its data)
#   qa-drill.sh facts               print the facts of the running stack
# The drill itself: backup, `make qa-reset` (deletes the QA volumes), restore, then compare facts and
# run check_integrity. It prints no password, token or key. Nothing here reads .env or touches `dscc`.
set -euo pipefail
cd "$(dirname "$0")/../.."
QA="bash infra/scripts/qa.sh compose"
export QA_DRILL=1

facts() {
  $QA exec -T backend python manage.py shell -c '
from apps.core.models import File
from apps.core import storage
import hashlib
from apps.workflow.models import Application
from apps.finance.models import Invoice
from apps.person.models import Person
from apps.fleet.models import Vehicle, Registration
from apps.iam.models import User
print("applications", Application.objects.count())
print("invoices", Invoice.objects.count())
print("persons", Person.objects.count())
print("vehicles", Vehicle.objects.count())
print("registrations", Registration.objects.count())
print("users", User.objects.count())
print("files", File.objects.count())
for f in File.objects.order_by("created_at", "id")[:3]:
    data = storage.read_object(f.object_key, max_bytes=50_000_000)
    print("file", str(f.pk)[:8], hashlib.sha256(data).hexdigest() == f.sha256, len(data))
' 2>/dev/null | grep -v "objects imported"
}

backup() {
  dest="${1:?folder}"; mkdir -p "$dest"; umask 077
  $QA exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$dest/app.sql.gz"
  $QA exec -T keycloak-db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$dest/keycloak.sql.gz"
  minio="$($QA ps -q minio)"
  docker run --rm --volumes-from "$minio:ro" -v "$(cd "$dest" && pwd):/out" alpine \
    tar czf /out/files.tar.gz -C /data .
  for part in app.sql.gz keycloak.sql.gz files.tar.gz; do gzip -t "$dest/$part"; done
  facts > "$dest/facts.txt"
  echo "backup: $dest ($(du -sh "$dest" | cut -f1))"
}

restore() {
  src="${1:?folder}"
  for part in app.sql.gz keycloak.sql.gz files.tar.gz; do gzip -t "$src/$part"; done
  src="$(cd "$src" && pwd)"
  $QA stop backend worker beat keycloak minio nginx >/dev/null
  recreate='psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -q -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE)" -c "CREATE DATABASE \"$POSTGRES_DB\""'
  load='psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -q'
  for pair in "db app.sql.gz" "keycloak-db keycloak.sql.gz"; do
    read -r service file <<< "$pair"
    $QA exec -T "$service" sh -c "$recreate"
    gunzip -c "$src/$file" | $QA exec -T "$service" sh -c "$load" > /dev/null
  done
  minio="$($QA ps -a -q minio)"
  docker run --rm --volumes-from "$minio" -v "$src:/in:ro" alpine \
    sh -c 'find /data -mindepth 1 -delete && tar xzf /in/files.tar.gz -C /data'
  bash infra/scripts/qa.sh up  # starts what was stopped and waits until healthy
  echo "restore: done"
}

case "${1:-}" in
  backup) shift; backup "$@" ;;
  restore) shift; restore "$@" ;;
  facts) facts ;;
  *) sed -n '2,9p' "$0"; exit 2 ;;
esac
