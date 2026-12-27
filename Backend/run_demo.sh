#!/usr/bin/env bash
# Start the app on a throw-away SQLite database with demo data (development only).
# Usage: ./run_demo.sh [--reset]      then open http://localhost:8000
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] && source .venv/bin/activate
export DEBUG=1 DB_ENGINE=sqlite   # real environment variables win over .env (which says MySQL)
python manage.py migrate --noinput
python manage.py seed_demo "$@"
exec python manage.py runserver 8000
