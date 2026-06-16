#!/usr/bin/env bash
# Launch the GitOfThoughts UI.  Open http://localhost:8400
set -e
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  ./.venv/bin/pip install -q -e ".[dev]"
fi
PORT="${PORT:-8400}"
echo "GitOfThoughts UI -> http://localhost:${PORT}"
PYTHONPATH=. ./.venv/bin/python -m uvicorn got.server:app --host 0.0.0.0 --port "${PORT}"
