#!/bin/sh
set -eu
cd "$(dirname "$0")"
python manage.py bootstrap
if [ "$#" -eq 0 ]; then
    set -- python manage.py runserver 127.0.0.1:8000
fi
exec "$@"
