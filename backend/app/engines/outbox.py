import json
import uuid
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from loguru import logger

from app.models import OutboxMessage, OutboxStatusEnum

async def write_outbox(db: AsyncSession, event_type: str, payload: dict):
    """
    Writes to the outbox message table. Should be called within an existing transaction!
    """
    msg = OutboxMessage(
        id=uuid.uuid4(),
        event_type=event_type,
        payload=payload,
        status=OutboxStatusEnum.PENDING.value,
        attempts=0,
        next_retry_at=datetime.now()
    )
    db.add(msg)


async def process_outbox(db: AsyncSession):
    """
    Background worker that polls every 5 seconds.
    """
    now = datetime.now()
    query = select(OutboxMessage).where(
        OutboxMessage.status == OutboxStatusEnum.PENDING.value,
        OutboxMessage.next_retry_at <= now
    ).limit(50)
    
    result = await db.execute(query)
    messages = result.scalars().all()
    
    for msg in messages:
        try:
            # Simulated webhook delivery
            await deliver_webhook(msg)
            msg.status = OutboxStatusEnum.SENT.value
            logger.info(f"Delivered webhook for event {msg.event_type}")
        except Exception as e:
            msg.attempts += 1
            backoff_seconds = min(2 ** msg.attempts * 30, 3600)
            msg.next_retry_at = datetime.now() + timedelta(seconds=backoff_seconds)
            if msg.attempts >= 10:
                msg.status = OutboxStatusEnum.FAILED.value
            logger.error(f"Failed to deliver webhook for event {msg.event_type}: {e}")
            
    await db.commit()


async def deliver_webhook(msg: OutboxMessage):
    # E.g. httpx.post(url, json=msg.payload)
    pass
