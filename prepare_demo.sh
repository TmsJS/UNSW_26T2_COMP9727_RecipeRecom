#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -x "$SCRIPT_DIR/backend/.venv/bin/python" ]]; then
  PYTHON_BIN="$SCRIPT_DIR/backend/.venv/bin/python"
elif [[ -x "$SCRIPT_DIR/venv/bin/python" ]]; then
  PYTHON_BIN="$SCRIPT_DIR/venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="$(command -v python3)"
else
  echo "error: Python was not found. Create the backend virtual environment first." >&2
  exit 1
fi

cd "$SCRIPT_DIR/backend"
export PYTHONUNBUFFERED=1
exec "$PYTHON_BIN" -m demo.setup_demo
