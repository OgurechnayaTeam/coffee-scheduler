#!/bin/sh
set -eu
: "${DATABASE_URL:?Set the Neon connection string}"
python manage.py migrate --noinput
if [ -n "${DEMO_PASSWORD:-}" ]; then
    python manage.py seed_demo
fi
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 4
