import asyncio
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import text
from app.models import Lead, StageEnum

async def compute_lead_score_decay(db: AsyncSession):
    """
    Decay job: Runs hourly.
    Subtracts points from lead score based on stage and time since last contact.
    New/Contacted: -2 points per hour after 4 hours
    Interested: -5 points per day after 2 days
    Negotiating: -10 points per week after 1 week
    """
    query = select(Lead).where(Lead.status == "Active").where(
        Lead.current_stage.in_([StageEnum.NEW.value, StageEnum.CONTACTED.value, StageEnum.INTERESTED.value, StageEnum.NEGOTIATING.value])
    )
    result = await db.execute(query)
    leads = result.scalars().all()
    
    now = datetime.now()
    
    for lead in leads:
        if not lead.last_meaningful_contact_at:
            continue
            
        elapsed = now - lead.last_meaningful_contact_at
        decay_amount = 0
        
        if lead.current_stage in [StageEnum.NEW.value, StageEnum.CONTACTED.value]:
            if elapsed > timedelta(hours=4):
                hours_past = (elapsed - timedelta(hours=4)).total_seconds() / 3600
                decay_amount = int(hours_past) * 2
                
        elif lead.current_stage == StageEnum.INTERESTED.value:
            if elapsed > timedelta(days=2):
                days_past = (elapsed - timedelta(days=2)).days
                decay_amount = days_past * 5
                
        elif lead.current_stage == StageEnum.NEGOTIATING.value:
            if elapsed > timedelta(days=7):
                weeks_past = (elapsed - timedelta(days=7)).days // 7
                decay_amount = weeks_past * 10
                
        if decay_amount > 0:
            lead.lead_score = max(0, lead.lead_score - decay_amount)
            # Recompute data health score if needed, or wait for nightly job
            
    await db.commit()
