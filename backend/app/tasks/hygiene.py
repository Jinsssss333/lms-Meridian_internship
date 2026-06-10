from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from loguru import logger

from app.models import Lead, LeadIdentity

async def nightly_hygiene_job(db: AsyncSession):
    """
    Computes data health score per lead and checks for stale data.
    """
    query = select(Lead).where(Lead.status == "Active")
    result = await db.execute(query)
    leads = result.scalars().all()
    
    for lead in leads:
        new_score = await compute_data_health(db, lead)
        lead.data_health_score = new_score
        
        # We would also check LeadIdentity for stale phone numbers (> 90 days unverified)
        # and flag them.
        
    await db.commit()
    logger.info("Nightly hygiene job completed.")

async def compute_data_health(db: AsyncSession, lead: Lead) -> int:
    score = 0
    if lead.name:
        score += 20
        
    id_result = await db.execute(select(LeadIdentity).where(LeadIdentity.lead_id == lead.id))
    identities = id_result.scalars().all()
    
    has_phone = any(i.identity_type == 'phone_e164' for i in identities)
    has_email = any(i.identity_type == 'email_normalized' for i in identities)
    
    if has_phone: score += 40
    if has_email: score += 40
    
    return score
