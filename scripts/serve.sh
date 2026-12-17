#!/usr/bin/env bash
# Start the Drishti API (+ built frontend) on port ${PORT:-8765}; PID is written to data/server.pid
cd "$(dirname "$0")/.."
nohup .venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port "${PORT:-8765}" --no-access-log > data/server.log 2>&1 &
echo $! > data/server.pid
echo "started pid $(cat data/server.pid) on port ${PORT:-8765}"
