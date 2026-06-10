from datetime import datetime, timedelta
from typing import Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import uuid

from app.models import Lead, StageEnum, LeadAssignment

def calculate_protection_window(stage: str, last_contact_date: datetime) -> datetime:
    """Returns the expiration date of the ownership protection."""
    now = datetime.now()
    if not last_contact_date:
        return now - timedelta(days=1) # Expired immediately
        
    windows = {
        StageEnum.NEW.value: 7,
        StageEnum.CONTACTED.value: 7,
        StageEnum.INTERESTED.value: 30,
        StageEnum.NEGOTIATING.value: 90
    }
    days = windows.get(stage, 0)
    return last_contact_date + timedelta(days=days)


async def check_ownership(db: AsyncSession, lead_id: str, requesting_user_id: str) -> Tuple[bool, str]:
    """Check if the requesting user can access or claim the lead."""
    result = await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead_id)))
    lead = result.scalar_first()
    
    if not lead:
        return False, "Lead not found"
        
    if str(lead.primary_owner_id) == requesting_user_id:
        return True, "Owner"
        
    if not lead.primary_owner_id:
        # First-touch ownership rules apply
        return True, "Unowned"
        
    # Check protection window
    expires_at = calculate_protection_window(lead.current_stage, lead.last_meaningful_contact_at)
    if datetime.now() > expires_at:
        return True, "Protection Expired"
        
    return False, "Protected by another user"


async def assign_owner(db: AsyncSession, lead_id: str, new_owner_id: str, assigned_by: str, reason: str):
    """Assigns the lead and records the history."""
    result = await db.execute(select(Lead).where(Lead.id == uuid.UUID(lead_id)))
    lead = result.scalar_first()
    
    lead.primary_owner_id = uuid.UUID(new_owner_id)
    lead.assigned_at = datetime.now()
    
    assignment = LeadAssignment(
        lead_id=lead.id,
        assigned_to_user_id=uuid.UUID(new_owner_id),
        assigned_by_user_id=uuid.UUID(assigned_by),
        assignment_reason=reason
    )
    db.add(assignment)
