#!/usr/bin/env sh
set -e

alembic upgrade head
python -m app.scripts.sync_markets
if [ "${AUTO_SEED_DEMO:-false}" = "true" ]; then
  python -m app.scripts.seed_demo
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
