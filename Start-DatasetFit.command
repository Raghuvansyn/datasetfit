#!/bin/zsh
set -eu
PROJECT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
DATASETFIT_PYTHON="$PROJECT_DIR/.venv/bin/python"
if [[ ! -x "$DATASETFIT_PYTHON" ]]; then
  DATASETFIT_PYTHON="$(command -v python3 || true)"
fi
cd "$PROJECT_DIR"
if [[ -z "$DATASETFIT_PYTHON" ]] || ! "$DATASETFIT_PYTHON" -c 'import fastapi, mcp, uvicorn' 2>/dev/null; then
  print 'Install the dependencies using README.md, then run this launcher again.'
  exit 1
fi
print 'Live mode uses the credentials and model backend explicitly set in your environment.'
print 'DatasetFit: http://127.0.0.1:8765 — press Ctrl+C to stop.'
exec "$DATASETFIT_PYTHON" -m uvicorn app:app --host 127.0.0.1 --port 8765 --workers 1
