"""
Alembic environment configuration.
Uses async SQLAlchemy engine to match the application's async stack.
DATABASE_URL is pulled from app settings — no hardcoding of credentials.
"""

import asyncio
from logging.config import fileConfig
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context
import sys
import os

# Add the backend root to sys.path so app modules resolve
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.database import Base

# Import ALL models so Alembic's autogenerate can detect them
from app.models import (
    Team, User, Lead, Blacklist, LeadActivityLog, PipelineEvent,
    EnrichmentQueue, FuzzyMatchReview, CommissionSplit, SLARule,
    GracePeriodLog, AssignmentEvent, WebhookEndpoint, WebhookDeliveryLog,
    ImportBatch, DisposableDomain, LeadSourceMaster, LeadForMaster,
    EmailTemplate, WhatsAppTemplate, RolePermission, MenuAssignment,
    Contact, FollowUp, CallbackSchedule, TaskCategory, TaskLabel, Task,
    ScoreOverrideLog, MergeAuditLog, AgentPerformanceScore, LeaveCalendar
)

# ─── Alembic Config ───────────────────────────────────────────────────────────────

config = context.config

# Provide the async URL to Alembic for async_engine_from_config
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


# ─── Offline Mode ────────────────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode — generates SQL without connecting to DB.
    Useful for generating migration scripts to review before applying.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# ─── Online Mode ─────────────────────────────────────────────────────────────────

def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Run migrations using async engine — matches app's async SQLAlchemy setup."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


# ─── Entry Point ─────────────────────────────────────────────────────────────────

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
