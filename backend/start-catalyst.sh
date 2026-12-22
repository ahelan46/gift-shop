#!/usr/bin/env bash
set -o errexit

PORT_TO_USE="${X_ZOHO_CATALYST_LISTEN_PORT:-${PORT:-8000}}"

if [ -d "lib" ]; then
  export PYTHONPATH="$(pwd)/lib:${PYTHONPATH:-}"
fi

# Catalyst AppSail kills instances that do not bind the listening port within 10s.
# Pre-run collectstatic and migrations before deploy; opt in here only when needed.
if [ "${RUN_COLLECTSTATIC_ON_BOOT:-False}" = "True" ]; then
  python3 manage.py collectstatic --noinput
fi

if [ "${RUN_MIGRATIONS_ON_BOOT:-False}" = "True" ]; then
  python3 manage.py migrate --noinput
  python3 manage.py reset_db_sequences
fi

exec python3 -m gunicorn gf.wsgi:application \
  --bind "0.0.0.0:${PORT_TO_USE}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 120
