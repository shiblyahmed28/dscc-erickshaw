#!/bin/sh
# Waits for the database (max 60 s), then runs the command. Migrations are NOT run here: `make migrate`.
set -e
python - <<'PY'
import os, sys, time
import psycopg

dsn = "host={h} port={p} dbname={d} user={u} password={pw}".format(
    h=os.environ.get("POSTGRES_HOST", "db"), p=os.environ.get("POSTGRES_PORT", "5432"),
    d=os.environ["POSTGRES_DB"], u=os.environ["POSTGRES_USER"], pw=os.environ["POSTGRES_PASSWORD"])
deadline = time.time() + 60
while True:
    try:
        psycopg.connect(dsn, connect_timeout=3).close()
        break
    except Exception as exc:  # noqa: BLE001
        if time.time() > deadline:
            print(f"entrypoint: database not reachable after 60 s: {exc}", file=sys.stderr)
            sys.exit(1)
        time.sleep(2)
PY
exec "$@"
