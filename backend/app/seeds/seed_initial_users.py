"""
Seed Script: Initial User Provisioning
=======================================
Seeds the database with:
  1. One master "Sales Head" account (supervisor)
  2. Two baseline "TL" (Team Leader) accounts

Run with:  python -m app.seeds.seed_initial_users

This script is IDEMPOTENT — safe to run multiple times.
It checks email existence before inserting, so re-runs produce no duplicates.

SECURITY:
  - Passwords are bcrypt-hashed at rest.
  - Change the default passwords on first login in production.
  - No public sign-up endpoint exists. All subsequent accounts are
    provisioned by the Sales Head via the /api/v1/auth/invite endpoint.
"""

import asyncio
import sys
import os

# Allow running from the backend/ root directory
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from loguru import logger

from app.config import settings
from app.auth import get_password_hash
from app.models import User, Team, Base


# ─── Seed Data ────────────────────────────────────────────────────────────────
#   ⚠️  CHANGE THESE PASSWORDS before deploying to production!

SEED_USERS = [
    {
        "first_name": "Arjun",
        "last_name":  "Mehta",
        "email":      "arjun.mehta@company.com",
        "password":   "SalesHead@2026!",   # ← Change this
        "role":       "Sales Head",
        "is_eligible_for_routing": False,  # Head does not receive leads directly
        "max_active_leads_cap":    0,
    },
    {
        "first_name": "Priya",
        "last_name":  "Sharma",
        "email":      "priya.sharma@company.com",
        "password":   "TeamLead@Alpha1!",  # ← Change this
        "role":       "TL",
        "is_eligible_for_routing": True,   # TL can receive routed leads
        "max_active_leads_cap":    30,
    },
    {
        "first_name": "Rohan",
        "last_name":  "Gupta",
        "email":      "rohan.gupta@company.com",
        "password":   "TeamLead@Beta2!",   # ← Change this
        "role":       "TL",
        "is_eligible_for_routing": True,
        "max_active_leads_cap":    30,
    },
]


# ─── Seeder ───────────────────────────────────────────────────────────────────

async def seed(db: AsyncSession) -> None:
    created = 0
    skipped = 0

    for user_data in SEED_USERS:
        result = await db.execute(
            select(User).where(User.email == user_data["email"])
        )
        existing = result.scalar_one_or_none()

        if existing:
            logger.info(f"  ⏭  Skipping (already exists): {user_data['email']}")
            skipped += 1
            continue

        user = User(
            first_name=user_data["first_name"],
            last_name=user_data["last_name"],
            email=user_data["email"],
            hashed_password=get_password_hash(user_data["password"]),
            role=user_data["role"],
            is_active=True,
            is_pending_activation=False,     # Pre-seeded accounts are active
            is_eligible_for_routing=user_data["is_eligible_for_routing"],
            max_active_leads_cap=user_data["max_active_leads_cap"],
        )
        db.add(user)
        logger.info(f"  ✅ Seeded: {user.email} [{user.role}]")
        created += 1

    await db.commit()
    logger.info(f"\n📊 Seed complete — Created: {created}, Skipped (already exist): {skipped}")


async def main() -> None:
    logger.info("🌱 Starting LeadPulse initial user seed...")
    logger.info(f"   Database: {settings.DATABASE_URL[:40]}...")

    engine = create_async_engine(settings.DATABASE_URL, echo=False)

    # Ensure tables exist (for first-time setup)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with SessionLocal() as db:
        await seed(db)

    await engine.dispose()
    logger.info("✅ Seed script finished.")


if __name__ == "__main__":
    asyncio.run(main())
