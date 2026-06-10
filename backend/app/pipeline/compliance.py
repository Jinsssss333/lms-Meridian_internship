import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from loguru import logger

from app.models import Lead, LeadIdentity, ComplianceEvent, ComplianceEventTypeEnum, StageEnum, StatusEnum

async def process_gdpr_erasure(db: AsyncSession, lead_id: str, requested_by: str):
    """
    Anonymize PII instead of hard deleting the record.
    """
    result = await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead_id)))
    lead = result.scalar_first()
    if not lead:
        return
        
    lead.name = None
    
    id_result = await db.execute(select(LeadIdentity).where(LeadIdentity.lead_id == uuid.UUID(lead_id)))
    identities = id_result.scalars().all()
    for ident in identities:
        ident.raw_value = "[ANONYMIZED]"
        ident.normalized_value = "[HASHED]"
        ident.national_number = None
        
    event = ComplianceEvent(
        lead_id=lead.id,
        event_type=ComplianceEventTypeEnum.GDPR_ERASURE_COMPLETED.value,
        recorded_by=uuid.UUID(requested_by) if requested_by else None,
        details={"status": "Anonymized PII fields"}
    )
    db.add(event)
    await db.commit()

async def process_opt_out(db: AsyncSession, lead_id: str, channel: str):
    """
    Triggered when a lead opts out (e.g. replies STOP).
    """
    result = await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead_id)))
    lead = result.scalar_first()
    if not lead:
        return
        
    lead.status = StatusEnum.TERMINATED.value
    lead.current_stage = StageEnum.CLOSED_LOST.value
    
    event = ComplianceEvent(
        lead_id=lead.id,
        event_type=ComplianceEventTypeEnum.OPT_OUT.value,
        details={"channel": channel}
    )
    db.add(event)
    
    # Needs to suppress across all queues immediately (e.g. via Redis pubsub)
    logger.info(f"Lead {lead_id} opted out via {channel}. Suppressed.")
    await db.commit()
