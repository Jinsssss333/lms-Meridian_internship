"""
Lead Management System — FastAPI Application Entry Point

Architecture:
- All routes versioned under /api/v1/
- Lifespan context manager handles DB + Redis startup checks
- CORS configured for React frontend
- OpenAPI docs available at /docs (disable in production)
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from loguru import logger

from app.config import settings
from app.database import check_db_connection

# Import all routers
from app.routers import auth, users, teams, leads, master, contacts # , reports, webhooks, imports, pipeline_review
# from app.routers import tasks, templates #, permissions, messages


# ─── Lifespan ─────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle."""
    logger.info(f"🚀 Starting {settings.APP_NAME} [{settings.ENVIRONMENT}]")

    # Verify DB connection
    db_ok = await check_db_connection()
    if not db_ok:
        logger.warning("⚠️  Database not reachable on startup — check your DATABASE_URL")

    logger.info("✅ Application ready")
    yield

    logger.info("🛑 Shutting down...")


# ─── FastAPI App ──────────────────────────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    description="Production-grade Lead Ingestion & Staging Engine with CRM-agnostic routing",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)


# ─── Middleware ───────────────────────────────────────────────────────────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Routers ──────────────────────────────────────────────────────────────────────

API_PREFIX = "/api/v1"

app.include_router(auth.router,            prefix=f"{API_PREFIX}/auth",            tags=["Authentication"])
app.include_router(users.router,           prefix=f"{API_PREFIX}/users",           tags=["Users"])
app.include_router(teams.router,           prefix=f"{API_PREFIX}/teams",           tags=["Teams"])
app.include_router(leads.router,           prefix=f"{API_PREFIX}/leads",           tags=["Leads"])
# app.include_router(reports.router,         prefix=f"{API_PREFIX}/reports",         tags=["Reports"])
# app.include_router(webhooks.router,        prefix=f"{API_PREFIX}/webhooks",        tags=["Webhooks"])
# app.include_router(imports.router,         prefix=f"{API_PREFIX}/imports",         tags=["Bulk Import"])
# app.include_router(pipeline_review.router, prefix=f"{API_PREFIX}/pipeline",       tags=["Pipeline Review"])
app.include_router(master.router,      prefix=f"{API_PREFIX}/master",      tags=["Master Data"])
app.include_router(contacts.router,    prefix=f"{API_PREFIX}/contacts",    tags=["Contacts"])
# app.include_router(tasks.router,       prefix=f"{API_PREFIX}/tasks",       tags=["Tasks"])
# app.include_router(templates.router,   prefix=f"{API_PREFIX}/templates",   tags=["Templates"])
# app.include_router(permissions.router, prefix=f"{API_PREFIX}/permissions", tags=["Permissions"])
# app.include_router(messages.router,    prefix=f"{API_PREFIX}/messages",    tags=["Messages"])


# ─── Health Check ─────────────────────────────────────────────────────────────────

@app.get("/health", tags=["Health"])
async def health_check():
    db_ok = await check_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database": "connected" if db_ok else "unreachable",
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "docs": "/docs",
        "version": "1.0.0",
    }
