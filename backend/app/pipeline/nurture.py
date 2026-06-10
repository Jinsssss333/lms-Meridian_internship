from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.models import Lead, LeadTouchpoint, StageEnum, Activity, ActivityTypeEnum
from app.engines.assignment_engine import route_lead

async def handle_reengagement(db: AsyncSession, lead: Lead, source: str):
    """
    Triggered when a lead replies to an email, fills a form, or calls back.
    """
    lead.current_stage = StageEnum.RECYCLING.value
    lead.reengagement_source = source
    lead.reengagement_date = datetime.now()
    lead.reengagement_count = (lead.reengagement_count or 0) + 1
    
    # Cancel pending drip sequences (scheduled_tasks)
    # ... query scheduled tasks for this lead and mark cancelled
    
    # Attempt to route back to original agent
    if lead.primary_owner_id:
        # Check if agent is still active, else route using engine
        pass
    else:
        new_agent = await route_lead(db, str(lead.id))
        if new_agent:
            lead.primary_owner_id = new_agent.id
            
    # Restart SLA timer
    lead.stage_entered_at = datetime.now()
    
    # Log reengagement event
    activity = Activity(
        lead_id=lead.id,
        activity_type=ActivityTypeEnum.STAGE_CHANGE.value,
        outcome=f"Re-engaged via {source}"
    )
    db.add(activity)
    
    # Also log to compliance_events if necessary
