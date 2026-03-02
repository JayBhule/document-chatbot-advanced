#!/usr/bin/env bash
# scripts/run-local-backend.sh
# Safe script to run the FastAPI backend locally using the existing venv.
#
# WARNING: Make sure your .env file exists with GOOGLE_API_KEY before running.
# WARNING: Qdrant must be running (via docker-compose or docker run).
#
# Usage:
#   chmod +x scripts/run-local-backend.sh
#   ./scripts/run-local-backend.sh

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "======================================================"
echo "  AI Knowledge Assistant — Local Backend"
echo "======================================================"
echo ""

# Check for .env
if [ ! -f "$REPO_ROOT/.env" ]; then
  echo "ERROR: .env file not found in $REPO_ROOT"
  echo "       Copy .env.example to .env and fill in your values."
  exit 1
fi

# Check for venv or install deps
VENV="$REPO_ROOT/venv"
if [ -d "$VENV" ]; then
  echo "Using existing venv..."
  source "$VENV/bin/activate"
else
  echo "Creating virtual environment..."
  python3.12 -m venv "$VENV"
  source "$VENV/bin/activate"
fi

echo "Installing backend requirements..."
pip install -q -r "$REPO_ROOT/backend/requirements.txt"

echo ""
echo "Starting FastAPI backend on http://localhost:8000 ..."
echo "API docs at http://localhost:8000/docs"
echo "Press Ctrl+C to stop."
echo ""

cd "$REPO_ROOT"
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
