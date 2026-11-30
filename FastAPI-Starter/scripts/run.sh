#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example"
fi

echo "Starting MySQL..."
docker compose up -d --wait

echo "Installing dependencies..."
uv sync

echo "Running migrations..."
uv run alembic upgrade head

echo "Starting server at http://localhost:8000"
echo "API docs at http://localhost:8000/docs"
uv run uvicorn app.main:app --reload
