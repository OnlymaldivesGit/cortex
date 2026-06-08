#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 1. Check and activate venv
VENV="$SCRIPT_DIR/venv"
if [ ! -d "$VENV" ]; then
    echo "ERROR: venv not found at $VENV"
    echo "Run: python -m venv venv && pip install -r requirements.txt"
    exit 1
fi
source "$VENV/bin/activate"

# 2. Start Docker services
docker-compose up -d
sleep 3

# 3. Init DB
python -c "import asyncio; from db.session import init_db; asyncio.run(init_db())"

# 4. Build React frontend
cd frontend && npm install --silent && npm run build && cd ..

# 6. Trap for clean shutdown
_pids=()
cleanup() {
    echo ""
    echo "Shutting down..."
    for pid in "${_pids[@]}"; do
        kill "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
    exit 0
}
trap cleanup SIGINT SIGTERM

# 7. Startup banner
echo "🚀 CORTEX is running"
echo "   Dashboard  → http://localhost:5173"
echo "   API        → http://localhost:8000"
echo "   API Docs   → http://localhost:8000/docs"

# 5. Start services concurrently
uvicorn api.main:app --port 8000 &
_pids+=($!)

PYTHONPATH=/workspaces/cortex/cortex celery -A workers.celery_app worker --loglevel=warning &
_pids+=($!)

PYTHONPATH=/workspaces/cortex/cortex celery -A workers.celery_app beat --loglevel=warning &
_pids+=($!)

wait
