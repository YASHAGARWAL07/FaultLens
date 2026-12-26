#!/usr/bin/env bash
# One-time local setup. Changes only this project folder. Run from anywhere: bash scripts/setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ -x .venv/bin/python ] && .venv/bin/python -c "" 2>/dev/null || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
(cd frontend && npm ci)

if [ ! -f .env ]; then
  token() { .venv/bin/python -c "import secrets; print(secrets.token_urlsafe(32))"; }
  sed -e "s|^ADMIN_TOKEN=.*|ADMIN_TOKEN=$(token)|" \
      -e "s|^VIEWER_TOKEN=.*|VIEWER_TOKEN=$(token)|" \
      -e "s|^AGENT_TOKEN=.*|AGENT_TOKEN=$(token)|" .env.example > .env
  chmod 600 .env
  echo "Created .env with new random tokens."
else
  echo ".env already exists; left unchanged."
fi
echo "Done. Sign-in token:  grep ADMIN_TOKEN .env"
