#!/usr/bin/env bash
set -euo pipefail

mkdir -p data logs exports/email_outbox reports

# Seed a default .env inside the container if none was mounted
if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
fi

API_PORT="${API_PORT:-8907}"
API_HOST="${API_HOST:-0.0.0.0}"
DASHBOARD_PORT="${DASHBOARD_PORT:-8906}"

# Project root must be cwd + PYTHONPATH for streamlit_app.py / package imports
export PYTHONPATH="${PYTHONPATH:-/app}"
cd /app 2>/dev/null || cd "$(dirname "$0")/.." || true

export API_BASE_URL="${API_BASE_URL:-http://127.0.0.1:${API_PORT}/api/v1}"
export API_HEALTH_URL="${API_HEALTH_URL:-http://127.0.0.1:${API_PORT}/health}"

echo "Starting FastAPI on port ${API_PORT}..."
uvicorn app:app --host "${API_HOST}" --port "${API_PORT}" &
API_PID=$!

echo "Waiting for API health..."
for _ in $(seq 1 45); do
  if curl -sf "http://127.0.0.1:${API_PORT}/health" >/dev/null; then
    echo "API is healthy."
    break
  fi
  sleep 1
done

echo "Starting Streamlit dashboard on port ${DASHBOARD_PORT}..."
# Root entrypoint avoids ModuleNotFoundError: dashboard when script dir is dashboard/
streamlit run streamlit_app.py \
  --server.port "${DASHBOARD_PORT}" \
  --server.address 0.0.0.0 \
  --server.headless true \
  --server.enableCORS false \
  --server.enableXsrfProtection false \
  --server.enableWebsocketCompression false \
  --browser.gatherUsageStats false &
UI_PID=$!

cleanup() {
  echo "Shutting down..."
  kill "${API_PID}" "${UI_PID}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

wait -n "${API_PID}" "${UI_PID}" || true
cleanup
