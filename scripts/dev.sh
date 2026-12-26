#!/usr/bin/env bash
# Start backend (:8000) and frontend (:5173) together. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Run: bash scripts/setup.sh"; exit 1; }
.venv/bin/python -m uvicorn backend.app.main:app --port 8000 &
backend=$!
trap 'kill $backend 2>/dev/null || true' EXIT
cd frontend && npm run dev
