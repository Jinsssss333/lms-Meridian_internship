<<<<<<< HEAD
# Lead Management System

Production-grade Lead Ingestion & Staging Engine — FastAPI + PostgreSQL + React

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Vite + React 18, TypeScript, TanStack Query, Recharts |
| **Backend** | Python 3.12, FastAPI (async) |
| **ORM** | SQLAlchemy 2.0 (async) + SQLModel |
| **Migrations** | Alembic |
| **Database** | PostgreSQL 16 |
| **Queue** | Celery + Redis |
| **Auth** | JWT (python-jose) + bcrypt |
| **Fuzzy Match** | RapidFuzz (Levenshtein Distance) |
| **Email** | Resend |
| **SMS/WhatsApp** | Twilio |

---

## Quick Start (Local Dev)

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (for frontend)
- Python 3.12+ (optional — use Docker instead)

### 1. Clone & Configure

```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your credentials
```

### 2. Start Database & Redis

```bash
docker-compose up postgres redis -d
```

### 3. Run Migrations

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
```

### 4. Start Backend

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

### 5. Start Celery Worker

```bash
cd backend
celery -A celery_worker worker --loglevel=info
```

### 6. Start Celery Beat (Scheduler)

```bash
cd backend
celery -A celery_worker beat --loglevel=info
```

### 7. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173

---

## Full Docker Stack

```bash
docker-compose up --build
```

---

## Database Migrations

```bash
# Create new migration after model changes
alembic revision --autogenerate -m "description"

# Apply all pending migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1

# View migration history
alembic history
```

---

## API Documentation

When running in development mode, interactive docs are available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## Project Structure

```
Lead-Management-System/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entry point
│   │   ├── config.py            # Settings (Pydantic-settings)
│   │   ├── database.py          # SQLAlchemy async engine
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── schemas/             # Pydantic v2 schemas
│   │   ├── routers/             # API route handlers
│   │   ├── auth/                # JWT + RBAC
│   │   ├── pipeline/            # 8-step cleaning pipeline
│   │   ├── engines/             # SLA + aging timers
│   │   ├── assignment/          # Weighted Round-Robin router
│   │   ├── automation/          # Drip, opt-out, notifications
│   │   └── webhooks/            # Outbound webhook engine
│   ├── alembic/                 # Migration scripts
│   ├── celery_worker.py         # Celery tasks + beat schedule
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/               # Dashboard, Leads, Reports, etc.
│   │   ├── components/          # Reusable UI components
│   │   ├── api/                 # API client + hooks
│   │   ├── types/               # TypeScript types
│   │   └── store/               # Auth state
│   └── package.json
└── docker-compose.yml
```

---

## Key Architecture Decisions

### No Hard Deletes
Every record uses a `status` field: `Active / Archived / Blacklisted / Terminated / Recycling`. The database never executes `DELETE`.

### Dual Timer System
Each lead has two independent clocks:
- **Age Clock** (`age_clock`): resets only on *meaningful contact* (logged call outcome)
- **SLA Clock** (`sla_deadline`): time allowed in current stage per `sla_rules` table

### Weighted Round-Robin Assignment
`Team Share = Team Size / Total Active Agents` — recalculated dynamically. Agents at `max_active_leads` are skipped. Hot leads (score 70+) route to senior agents first.

### 8-Step Cleaning Pipeline (Background)
Blacklist → Exact Duplicate → Regex → Disposable Email → Fuzzy Match → Completeness → Consent → Scoring. Runs via Celery — never blocks form submission.

### Compliance
Every lead stores `consent_timestamp`, `consent_channel`, `consent_text`. Opted-out leads are immediately suppressed across all queues. Blacklisted records are never deleted.
=======
# lms-Meridian_internship
An enterprise-grade, volume-agnostic Lead Ingestion &amp; Staging Engine built with FastAPI, Celery, Redis, and React, featuring automated data cleaning, performance-weighted routing, and multi-tenant role isolation.
>>>>>>> 00b0fc4f0a57c1b1d51aeaa15f986d43f8cf5ce1
