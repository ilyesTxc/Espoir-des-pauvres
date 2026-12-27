#!/usr/bin/env bash
# Start the whole app on a throw-away SQLite database with demo data (development only).
# Usage: ./run_demo.sh [--reset] [--items N]
# Then open http://localhost:8000/app/ (web application) or http://localhost:8000 (Django pages).
# PORT changes the port; SKIP_BUILD=1 keeps the Frontend/dist/ already built.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] && source .venv/bin/activate
port="${PORT:-8000}"
export DEBUG=1 DB_ENGINE=sqlite   # real environment variables win over .env (which says MySQL)
export CONFIRMATION_LINK_BASE_URL="${CONFIRMATION_LINK_BASE_URL:-http://localhost:$port/confirm/}"
if [ "${SKIP_BUILD:-}" != 1 ]; then
  if command -v npm >/dev/null; then
    (cd ../Frontend && { [ -d node_modules ] || npm ci; } && npm run build)
  else
    echo "npm not found: the web application is not built (the Django pages still work)." >&2
  fi
fi
python manage.py migrate --noinput
python manage.py seed_demo "$@"
exec python manage.py runserver "$port"
