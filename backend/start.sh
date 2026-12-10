#!/usr/bin/env sh
set -e

alembic upgrade head
if [ "${AUTO_SEED_DEMO:-false}" = "true" ]; then
  python -m app.scripts.seed_demo
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
