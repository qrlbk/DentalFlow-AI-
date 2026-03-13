# Запуск сервисов DentalFlow

## Окружение

В папке `backend` создано виртуальное окружение `.venv` со всеми зависимостями (включая Celery).

## Как запустить всё

1. **Redis** (если ещё не запущен):
   ```bash
   redis-server --daemonize yes
   ```

2. **Бэкенд** (из папки `backend`):
   ```bash
   cd backend
   .venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. **Celery worker** (в отдельном терминале):
   ```bash
   cd backend
   .venv/bin/celery -A app.workers.celery_app worker --loglevel=info
   ```

4. **Celery beat** (в отдельном терминале):
   ```bash
   cd backend
   .venv/bin/celery -A app.workers.celery_app beat --loglevel=info
   ```

5. **Фронтенд** (в отдельном терминале):
   ```bash
   cd frontend
   npm run dev
   ```

## Порты

- Бэкенд: http://localhost:8000  
- Фронтенд: http://localhost:3000  
- Redis: localhost:6379  

## Первый запуск

Если `.venv` ещё нет:
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

После этого используйте команды выше.
