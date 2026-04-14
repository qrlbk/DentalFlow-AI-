# DentalFlow AI

Multi-tenant Vertical AI SaaS for dental clinics. Automates leads, bookings, confirmations, reminders, and follow-ups.

## Stack

- **Backend**: FastAPI, Python 3.12, SQLAlchemy (async), Pydantic, Celery, Redis
- **Frontend**: Next.js 14, TypeScript, Tailwind CSS, React Query, Zustand, shadcn/ui-style components
- **Data**: PostgreSQL 16, Redis 7
- **AI**: LLM abstraction (OpenAI-compatible), intent classification, entity extraction, summaries

## Project structure

```
dentalflow/
├── backend/          # FastAPI modular monolith
│   ├── app/
│   │   ├── core/     # config, db, security, deps, events
│   │   ├── models/   # SQLAlchemy models
│   │   ├── schemas/  # Pydantic schemas
│   │   ├── api/v1/   # REST routers
│   │   ├── modules/  # auth, tenant, client, conversation, scheduling, etc.
│   │   └── workers/  # Celery tasks
│   └── alembic/      # migrations
├── frontend/         # Next.js App Router
│   └── src/
│       ├── app/      # pages, layouts, providers
│       ├── components/
│       ├── lib/      # API client, utils
│       └── stores/   # Zustand
├── docker-compose.yml
└── .env.example
```

## Setup

### Local (without Docker)

1. **Backend**
   - Python 3.12+, PostgreSQL 16, Redis
   - Copy `.env.example` to `backend/.env` and set `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET_KEY`
   - From `backend/`: `pip install -r requirements.txt`
   - Run migrations: `alembic upgrade head`
   - Start API: `uvicorn app.main:app --reload`
   - Optional: start Celery worker and beat (see below)

2. **Frontend**
   - Node 20+
   - From `frontend/`: `npm install && npm run dev`
   - Set `NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1` in `.env.local` if needed

### Docker

```bash
cp .env.example backend/.env
# Edit backend/.env if needed
docker compose up --build -d
```

**Build fails with `docker-credential-desktop: executable file not found`?**  
Docker is trying to use a credential helper that is not on your `PATH`. Either fix `~/.docker/config.json` (remove `"credsStore": "desktop"`), or run Compose through the repo helper (uses a minimal config without that helper):

```bash
chmod +x scripts/dc
./scripts/dc up -d --build
```

- API: http://localhost:8000  
- Docs: http://localhost:8000/docs  
- Frontend: http://localhost:3000  
- PostgreSQL: localhost:5432 (postgres/postgres, db: dentalflow)  
- Redis: localhost:6379  

After first start, run migrations inside the backend container:

```bash
docker compose exec backend alembic upgrade head
```

### Celery (local)

From `backend/`:

```bash
# Worker
celery -A app.workers.celery_app worker --loglevel=info

# Beat (scheduled tasks)
celery -A app.workers.celery_app beat --loglevel=info
```

## API overview

- `POST /api/v1/auth/register` — register clinic + owner
- `POST /api/v1/auth/login` — login (returns JWT)
- `GET /api/v1/auth/me` — current user (Bearer token)
- `GET/POST /api/v1/clinics`, `branches`, `doctors`, `services` — tenant setup
- `GET/POST /api/v1/clients` — client base, search, deduplication
- `GET/POST /api/v1/conversations`, `POST /api/v1/conversations/{id}/reply` — inbox
- `GET /api/v1/appointments/slots`, `POST /api/v1/appointments` — scheduling
- `GET /api/v1/analytics/dashboard` — dashboard metrics
- `POST /api/v1/integrations/webhook/whatsapp` — WhatsApp webhook
- `GET /api/v1/admin/tenants`, `GET /api/v1/admin/health` — superadmin (superadmin role required)

Создание учётной записи владельца и правила доступа см. **[docs/OWNER_ADMIN.md](docs/OWNER_ADMIN.md)**.

## MVP scope

- Multi-tenant auth and RBAC (Owner, Admin, Senior Admin, Doctor, Superadmin)
- Clinic, branches, doctors, services, working hours, holidays
- Client CRUD, search, tags, duplicate detection
- Conversations and messages (status, assignment, AI summary stubs)
- Appointments with idempotency and slot stubs
- Reminders and follow-up automation (Celery tasks)
- AI classification and summary stubs
- Analytics event model and dashboard stub
- WhatsApp webhook stub
- Audit and tenant isolation

See project technical specification (ТЗ) for full MVP and NFR details.
