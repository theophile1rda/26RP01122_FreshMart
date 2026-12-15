#!/usr/bin/env bash
set -euo pipefail

# Automated zero-downtime-oriented Docker Compose deployment for FreshMart branch servers
export API_IMAGE="${API_IMAGE:-freshmart-api:latest}"
export WEB_IMAGE="${WEB_IMAGE:-freshmart-web:latest}"
export APP_VERSION="${APP_VERSION:-1.0.0}"

echo "[deploy] Ensuring PostgreSQL database is running and healthy..."
docker compose up -d db

echo "[deploy] Rolling update for API container (${API_IMAGE})..."
docker compose up -d --no-deps --build api

echo "[deploy] Waiting for API readiness..."
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/ready >/dev/null 2>&1; then
    echo "[deploy] API is ready."
    break
  fi
  if [ "$i" -eq 30 ]; then
    echo "[deploy] ERROR: API failed readiness check." >&2
    exit 1
  fi
  sleep 2
done

echo "[deploy] Rolling update for Web container (${WEB_IMAGE})..."
docker compose up -d --no-deps --build web

echo "[deploy] Smoke check on http://127.0.0.1:8080/health ..."
curl -fsS http://127.0.0.1:8080/health
echo ""
echo "[deploy] FreshMart ${APP_VERSION} deployed successfully."
