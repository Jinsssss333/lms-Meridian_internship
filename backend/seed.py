"""
Seed script — creates an initial Admin user for first-time setup.
Run once after: alembic upgrade head

Usage:
    cd backend
    python seed.py
"""

import asyncio
import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import select

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import settings
from app.models import User, UserRole, Team
from app.auth import get_password_hash


async def seed():
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    async with Session() as db:
        # Check if admin already exists
        result = await db.execute(select(User).where(User.role == UserRole.ADMIN))
        existing_admin = result.scalar_one_or_none()

        if existing_admin:
            print(f"✅ Admin user already exists: {existing_admin.email}")
            return

        # Create default team
        default_team = Team(
            id=uuid.uuid4(),
            name="Default Team",
            description="Default team created during initial setup",
            is_active=True,
        )
        db.add(default_team)
        await db.flush()

        # Create admin user
        admin = User(
            id=uuid.uuid4(),
            first_name="System",
            last_name="Admin",
            email="admin@lms.local",
            hashed_password=get_password_hash("Admin@123456"),
            role=UserRole.ADMIN,
            is_active=True,
            team_id=default_team.id,
            max_active_leads=9999,
        )
        db.add(admin)

        # Update team TL to admin
        default_team.tl_id = admin.id

        await db.commit()
        print("✅ Seed complete!")
        print(f"   Admin email:    admin@lms.local")
        print(f"   Admin password: Admin@123456")
        print(f"   ⚠️  Change the password immediately after first login!")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
