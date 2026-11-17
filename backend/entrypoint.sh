#!/bin/sh
set -e

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python scripts/bootstrap_db.py
    SKIP_MEDIAMTX_SYNC=1 flask --app app seed
fi

exec gunicorn \
    --bind "0.0.0.0:${FLASK_PORT:-5000}" \
    --workers "${GUNICORN_WORKERS:-1}" \
    --threads "${GUNICORN_THREADS:-4}" \
    --timeout "${GUNICORN_TIMEOUT:-60}" \
    --access-logfile - \
    --error-logfile - \
    app:app
