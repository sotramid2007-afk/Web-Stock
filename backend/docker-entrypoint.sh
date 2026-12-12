#!/bin/sh
set -eu

echo "[VoltStock] Running Alembic database migrations..."
alembic upgrade head

if [ -n "${INITIAL_ADMIN_EMAIL:-}" ] && [ -n "${INITIAL_ADMIN_PASSWORD:-}" ]; then
  echo "[VoltStock] Checking initial production Admin account..."
  python create_admin.py
fi

echo "[VoltStock] Starting Gunicorn with Uvicorn workers on port ${PORT:-8000}..."
exec gunicorn -c gunicorn.conf.py app.main:app
