from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from loguru import logger
from fastapi import HTTPException
import uuid

from app.models import Lead, LeadStageHistory, StageEnum

# Valid transitions matrix
TRANSITIONS = {
    StageEnum.NEW: [StageEnum.CONTACTED, StageEnum.CLOSED_LOST],
    StageEnum.CONTACTED: [StageEnum.INTERESTED, StageEnum.CLOSED_LOST],
    StageEnum.INTERESTED: [StageEnum.NEGOTIATING, StageEnum.CLOSED_LOST],
    StageEnum.NEGOTIATING: [StageEnum.CLOSED_WON, StageEnum.CLOSED_LOST],
    StageEnum.RECYCLING: [StageEnum.NEW, StageEnum.CONTACTED],
    StageEnum.CLOSED_LOST: [StageEnum.RECYCLING],
    StageEnum.CLOSED_WON: [],
    StageEnum.ARCHIVED: [],
    StageEnum.BLACKLISTED: []
}

async def transition_lead_stage(
    db: AsyncSession, 
    lead_id: str, 
    to_stage: StageEnum, 
    user_id: str, 
    reason_code: str = None
) -> Lead:
    # 1. Fetch Lead
    result = await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead_id)))
    lead = result.scalar_first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    from_stage = StageEnum(lead.current_stage)
    
    # 2. Check Validity
    if to_stage not in TRANSITIONS.get(from_stage, []):
        logger.warning(f"Invalid transition attempted: {from_stage} -> {to_stage} for lead {lead_id}")
        raise HTTPException(status_code=400, detail=f"Invalid transition from {from_stage} to {to_stage}")
        
    # 3. Apply Transition
    lead.current_stage = to_stage.value
    
    # 4. Write History
    history = LeadStageHistory(
        lead_id=lead.id,
        from_stage=from_stage.value,
        to_stage=to_stage.value,
        changed_by=uuid.UUID(user_id),
        reason_code=reason_code
    )
    db.add(history)
    
    # Commit is left to the caller transaction
    return lead
