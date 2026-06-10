from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import Lead, LeadIdentity, User, UserRoleEnum
from app.schemas.leads import LeadCreate, LeadUpdate, LeadResponse, RawIngestionPayload
from app.auth.__init__ import get_current_active_user
from app.pipeline.ingestion import process_incoming_lead
from app.auth.rbac import mask_lead_data

router = APIRouter()

@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def ingest_lead(payload: RawIngestionPayload, db: AsyncSession = Depends(get_db)):
    """
    Public webhook endpoint for lead ingestion. Passes data to the background pipeline.
    """
    # In a real setup, this would dispatch a Celery task.
    # Here we run it inline for simplicity, passing raw_data dict.
    result = await process_incoming_lead(payload.model_dump())
    return {"message": "Lead ingested", "result": result}

@router.get("", response_model=List[LeadResponse])
async def read_leads(
    skip: int = 0, 
    limit: int = 100, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Get all leads. Applies RBAC scoping:
    - Admin/Manager: sees all
    - TL: sees own team
    - Exec: sees only own leads
    """
    query = select(Lead).offset(skip).limit(limit)
    
    if current_user.role == UserRoleEnum.EXECUTIVE.value:
        query = query.where(Lead.primary_owner_id == current_user.id)
    elif current_user.role == UserRoleEnum.TEAM_LEAD.value:
        query = query.where(Lead.primary_team_id == current_user.team_id)
        
    result = await db.execute(query)
    leads = result.scalars().all()
    
    # We apply the field masking middleware if needed before returning.
    # Note: Pydantic schemas will serialize it directly. For true field masking,
    # we would return a list of dicts. For now, we return ORM objects.
    return leads

@router.get("/{lead_id}", response_model=LeadResponse)
async def read_lead(
    lead_id: UUID, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    query = select(Lead).options(selectinload(Lead.identities)).where(Lead.id == lead_id)
    result = await db.execute(query)
    lead = result.scalar_first()
    
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    # Security check
    if current_user.role == UserRoleEnum.EXECUTIVE.value and lead.primary_owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to view this lead")
        
    return lead

@router.patch("/{lead_id}", response_model=LeadResponse)
async def update_lead(
    lead_id: UUID, 
    lead_in: LeadUpdate, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    query = select(Lead).options(selectinload(Lead.identities)).where(Lead.id == lead_id)
    result = await db.execute(query)
    lead = result.scalar_first()
    
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    if current_user.role == UserRoleEnum.EXECUTIVE.value and lead.primary_owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to edit this lead")

    update_data = lead_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if hasattr(value, "value"):  # Enums
            setattr(lead, field, value.value)
        else:
            setattr(lead, field, value)

    await db.commit()
    await db.refresh(lead)
    return lead

@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead(
    lead_id: UUID, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Hard deletion is prohibited by LMS rules. We use GDPR anonymization or archiving instead.
    Only Admins can do a hard delete, but even then it's discouraged.
    """
    if current_user.role != UserRoleEnum.ADMIN.value:
        raise HTTPException(status_code=403, detail="Hard deletion strictly forbidden for non-admins. Use Archive or Anonymize.")
        
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    await db.delete(lead)
    await db.commit()
    return None


from pydantic import BaseModel

class StageUpdate(BaseModel):
    stage: str

class AssignUpdate(BaseModel):
    agent_id: UUID

@router.post("/{lead_id}/stage", response_model=LeadResponse)
async def change_stage(
    lead_id: UUID, 
    payload: StageUpdate, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Lead not found")
    lead.current_stage = payload.stage
    await db.commit()
    await db.refresh(lead)
    return lead

@router.post("/{lead_id}/archive", response_model=LeadResponse)
async def archive_lead(
    lead_id: UUID, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Lead not found")
    lead.status = "Archived"
    await db.commit()
    await db.refresh(lead)
    return lead

@router.post("/{lead_id}/assign", response_model=LeadResponse)
async def assign_lead(
    lead_id: UUID, 
    payload: AssignUpdate, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Lead not found")
    lead.primary_owner_id = payload.agent_id
    await db.commit()
    await db.refresh(lead)
    return lead

@router.post("/{lead_id}/unassign", response_model=LeadResponse)
async def unassign_lead(
    lead_id: UUID, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Lead not found")
    lead.primary_owner_id = None
    await db.commit()
    await db.refresh(lead)
    return lead
