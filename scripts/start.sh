#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -f .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -r backend/requirements.lock.txt
fi
if [ ! -f frontend/dist/index.html ] || [ "${1:-}" = "--rebuild" ]; then
  (cd frontend && npm ci --no-audit --no-fund && npm run build)
fi
printf '\n请在浏览器打开 http://127.0.0.1:8765 ，按 Ctrl+C 停止。\n\n'
exec .venv/bin/python -m uvicorn backend.app:create_app --factory --host 127.0.0.1 --port 8765 --workers 1
