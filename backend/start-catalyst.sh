#!/usr/bin/env bash
set -o errexit

PORT_TO_USE="${X_ZOHO_CATALYST_LISTEN_PORT:-${PORT:-8000}}"

if [ -d "lib" ]; then
  export PYTHONPATH="$(pwd)/lib:${PYTHONPATH:-}"
fi

python3 manage.py collectstatic --noinput
python3 manage.py migrate --noinput
python3 manage.py reset_db_sequences

exec python3 -m gunicorn gf.wsgi:application \
  --bind "0.0.0.0:${PORT_TO_USE}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 120
