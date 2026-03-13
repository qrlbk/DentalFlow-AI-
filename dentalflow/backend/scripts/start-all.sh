#!/bin/bash
# Запуск всех сервисов DentalFlow (из корня backend: ./scripts/start-all.sh)
set -e
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
VENV="${ROOT}/.venv"

if [[ ! -d "$VENV" ]]; then
  echo "Создаём venv и устанавливаем зависимости..."
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -r requirements.txt -q
fi

# Redis
if ! redis-cli ping &>/dev/null; then
  echo "Запуск Redis..."
  redis-server --daemonize yes 2>/dev/null || true
  sleep 1
fi

echo "Бэкенд: http://localhost:8000"
echo "Celery worker и beat запускаются в фоне (venv)."
echo "Фронтенд запустите отдельно: cd ../frontend && npm run dev"
echo ""

# Backend
"$VENV/bin/uvicorn" app.main:app --reload --host 0.0.0.0 --port 8000
