#!/bin/sh
set -e

# Wait for PostgreSQL when DATABASE_URL points at one.
case "${DATABASE_URL:-}" in
  postgres://*|postgresql://*)
    python - <<'PY'
import os
import sys
import time

import psycopg

url = os.environ["DATABASE_URL"]
for attempt in range(1, 61):
    try:
        psycopg.connect(url, connect_timeout=3).close()
        break
    except psycopg.OperationalError as error:
        print(f"Waiting for the database ({attempt}/60): {error}", flush=True)
        time.sleep(2)
else:
    sys.exit("The database did not become ready.")
PY
    ;;
esac

python manage.py migrate --noinput
python manage.py ensure_superuser

exec gunicorn map_explorer.wsgi:application --no-control-socket \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --timeout 120
