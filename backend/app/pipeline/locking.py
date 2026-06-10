from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import text

from app.models import LeadLock, LockTypeEnum, Lead

async def acquire_lock(db: AsyncSession, lead_id: str, user_id: str, lock_type: LockTypeEnum) -> Dict[str, Any]:
    """
    Atomic lock acquisition using SELECT ... FOR UPDATE.
    """
    # PostgreSQL raw SQL for atomic check-and-set
    query = text("""
        SELECT locked_by_user_id, lock_type, expires_at 
        FROM lead_locks 
        WHERE lead_id = :lead_id 
        FOR UPDATE
    """)
    result = await db.execute(query, {"lead_id": lead_id})
    lock_record = result.fetchone()

    now = datetime.now()
    expiry_duration = timedelta(minutes=15) if lock_type == LockTypeEnum.VIEW else timedelta(minutes=30)
    new_expiry = now + expiry_duration

    if not lock_record or lock_record.expires_at < now or lock_record.locked_by_user_id == user_id:
        # Lock is available, expired, or already owned by this user
        upsert_query = text("""
            INSERT INTO lead_locks (id, lead_id, lock_type, locked_by_user_id, locked_at, expires_at, heartbeat_at)
            VALUES (gen_random_uuid(), :lead_id, :lock_type, :user_id, NOW(), :expires_at, NOW())
            ON CONFLICT (lead_id) DO UPDATE 
            SET locked_by_user_id = EXCLUDED.locked_by_user_id,
                lock_type = EXCLUDED.lock_type,
                locked_at = EXCLUDED.locked_at,
                expires_at = EXCLUDED.expires_at,
                heartbeat_at = EXCLUDED.heartbeat_at
        """)
        await db.execute(upsert_query, {
            "lead_id": lead_id,
            "lock_type": lock_type.value,
            "user_id": user_id,
            "expires_at": new_expiry
        })
        return {"access": "granted"}
    else:
        # Lock is held by someone else
        lead_query = text("SELECT primary_team_id, last_meaningful_contact_at FROM leads WHERE id = :lead_id")
        lead_result = await db.execute(lead_query, {"lead_id": lead_id})
        lead_info = lead_result.fetchone()

        return {
            "access": "denied",
            "locked_by": lock_record.locked_by_user_id,
            "lock_type": lock_record.lock_type,
            "expires_at": lock_record.expires_at.isoformat() if lock_record.expires_at else None,
            "owner_team": lead_info.primary_team_id if lead_info else None,
            "last_meaningful_contact": lead_info.last_meaningful_contact_at.isoformat() if lead_info and lead_info.last_meaningful_contact_at else None
        }

async def release_lock(db: AsyncSession, lead_id: str, user_id: str, force: bool = False) -> bool:
    if force:
        query = text("DELETE FROM lead_locks WHERE lead_id = :lead_id")
        await db.execute(query, {"lead_id": lead_id})
        return True
    else:
        query = text("DELETE FROM lead_locks WHERE lead_id = :lead_id AND locked_by_user_id = :user_id")
        result = await db.execute(query, {"lead_id": lead_id, "user_id": user_id})
        return result.rowcount > 0

async def heartbeat_lock(db: AsyncSession, lead_id: str, user_id: str) -> bool:
    query = text("""
        UPDATE lead_locks 
        SET heartbeat_at = NOW(), expires_at = NOW() + INTERVAL '15 minutes'
        WHERE lead_id = :lead_id AND locked_by_user_id = :user_id
    """)
    result = await db.execute(query, {"lead_id": lead_id, "user_id": user_id})
    return result.rowcount > 0
