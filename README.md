# Hilite LMS

An enterprise-grade, volume-agnostic Lead Management System built with FastAPI, PostgreSQL, Redis, and React. Featuring a highly scalable 16-table architecture, automated data cleaning, performance-weighted routing, and multi-tenant role isolation.

## 🚀 Key Features & Architectural Overhaul

### 1. 16-Table Unified Architecture
We migrated from a fragmented data model to a highly scalable **16-table PostgreSQL schema**.
- **Unified Lead Model**: `Contacts` and `Leads` have been merged into a single centralized `Lead` engine.
- **Data Normalization**: `LeadIdentity` securely stores PII (Email, Phone), while `LeadTouchpoint` tracks marketing attributions (UTM sources, campaigns).
- **Extensible Master Data**: Flexible tables for Lead Sources, Task Categories, and Lead Priorities ensure the platform can scale to any custom business logic.

### 2. Advanced Role-Based Access Control (RBAC)
Robust API and UI-level isolation tailored for different organizational tiers:
- **Admin**: Full system configuration, user provisioning, and destructive overrides.
- **Manager**: Cross-team visibility, SLA breach monitoring, and bulk re-assignment.
- **Team Lead (TL)**: Isolated view of their specific team's performance and pipeline.
- **Sales Executive**: Focused, distraction-free view restricted only to assigned leads.

### 3. Glassmorphic React UI
A complete frontend overhaul leveraging modern web design principles:
- **Aesthetics**: Premium dark-mode ready glassmorphic panels, mesh gradients, and micro-animations.
- **Data Visualization**: Interactive Recharts integration for Pipeline Funnels, Source Performance, and SLA Breach metrics.
- **State Management**: Robust TanStack Query integration with centralized Axios interceptors for seamless JWT token refreshing.

### 4. Zero-Data-Loss Processing Pipeline
- **No Hard Deletes**: The system utilizes a strictly append-only/soft-delete methodology (`status: Active / Archived / Blacklisted / Terminated / Recycling`).
- **Data Harmonization**: Complex Pydantic `model_validators` dynamically map deeply nested backend relational data into flat, lightning-fast JSON objects for the frontend UI.
- **Contacts Compatibility Layer**: Legacy contacts APIs are dynamically aliased and routed directly into the new Unified Leads Engine.

### 5. Automated Routing & SLAs
- **Weighted Round-Robin**: Leads are dynamically assigned to agents based on their `performance_score` and current workload capacity (`max_active_leads`).
- **Dual Timer System**: Real-time `age_clock` tracks overall lead latency, while strict `sla_deadline` timers monitor stage-specific delays.

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Vite + React 18, TypeScript, TanStack Query, Recharts, Lucide Icons |
| **Backend** | Python 3.12, FastAPI (async), Pydantic v2 |
| **Database** | PostgreSQL 16 (asyncpg), SQLAlchemy 2.0 |
| **Migrations** | Alembic |
| **Caching/Queue** | Redis + Celery |
| **Auth** | JWT (python-jose), bcrypt |
| **Infrastructure** | Docker, Docker Compose |

---

## 💻 Quick Start (Dockerized Development)

The entire application is completely containerized. You do not need to install Node.js or Python locally.

### 1. Configure Environment
```bash
cp backend/.env.example backend/.env
# Edit backend/.env to configure database and JWT secrets
```

### 2. Launch the Stack
```bash
docker-compose up --build -d
```

This will instantly spin up:
- **LMS Backend** (`fastapi` on port `8000`)
- **LMS Frontend** (`vite` on port `5173`)
- **PostgreSQL Database** (`postgres` on port `5432`)
- **Redis Cache** (`redis` on port `6379`)

### 3. Access the Application
- **Web App**: http://localhost:5173
- **API Swagger Docs**: http://localhost:8000/docs
- **API ReDoc**: http://localhost:8000/redoc

---

## 📂 Project Structure

```text
Hilite-LMS/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application core
│   │   ├── database.py          # SQLAlchemy async session manager
│   │   ├── models/              # Unified 16-table ORM definitions
│   │   ├── schemas/             # Pydantic data harmonization validators
│   │   ├── routers/             # Business logic (leads, master, users, auth, contacts)
│   │   ├── auth/                # JWT lifecycle & RBAC middleware
│   │   └── pipeline/            # Async lead ingestion & processing
│   ├── alembic/                 # Database schema migrations
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/                 # Axios clients & endpoint mappers
│   │   ├── components/          # Glassmorphic UI components
│   │   ├── pages/               # Dashboards & CRUD Views
│   │   ├── types/               # TypeScript interfaces
│   │   └── store/               # Auth state management
│   ├── Dockerfile
│   └── package.json
└── docker-compose.yml           # Unified orchestration
```
