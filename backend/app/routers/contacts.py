from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List, Any
from uuid import UUID

from app.database import get_db
from app.models import Lead, User
from app.auth.__init__ import get_current_active_user

router = APIRouter(prefix="/contacts", tags=["Contacts"])

@router.get("")
async def get_contacts(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Lead))
    leads = result.scalars().all()
    contacts = []
    for lead in leads:
        contacts.append({
            "id": lead.id,
            "contact_person": lead.name or "Unknown",
            "mobile": "",
            "email": "",
            "lead_priority": "Medium",
            "lead_type": "self_sourced",
            "lead_status": lead.current_stage,
            "created_at": lead.created_at,
            "updated_at": lead.updated_at,
            "opted_out": False,
            "is_deleted": False
        })
    return {"items": contacts, "total": len(contacts), "page": 1, "page_size": len(contacts)}

@router.get("/{contact_id}")
async def get_contact(contact_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Lead).where(Lead.id == contact_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Contact not found")
    return {
        "id": lead.id,
        "contact_person": lead.name or "Unknown",
        "mobile": "",
        "email": "",
        "lead_priority": "Medium",
        "lead_type": "self_sourced",
        "lead_status": lead.current_stage,
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
        "opted_out": False,
        "is_deleted": False
    }

@router.post("")
async def create_contact(payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    lead = Lead(
        name=payload.get("contact_person", "Unknown Contact"),
        current_stage="New",
        primary_owner_id=current_user.id
    )
    db.add(lead)
    await db.commit()
    await db.refresh(lead)
    return await get_contact(lead.id, db, current_user)

@router.put("/{contact_id}")
async def update_contact(contact_id: UUID, payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Lead).where(Lead.id == contact_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Contact not found")
    if "contact_person" in payload: lead.name = payload["contact_person"]
    if "lead_status" in payload: lead.current_stage = payload["lead_status"]
    await db.commit()
    return await get_contact(lead.id, db, current_user)

@router.delete("/{contact_id}")
async def delete_contact(contact_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    result = await db.execute(select(Lead).where(Lead.id == contact_id))
    lead = result.scalar_first()
    if not lead: raise HTTPException(status_code=404, detail="Contact not found")
    await db.delete(lead)
    await db.commit()
    return {"detail": "Deleted"}

@router.post("/bulk-delete")
async def bulk_delete_contacts(payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {"detail": "Not implemented"}

@router.get("/{contact_id}/followups")
async def get_followups(contact_id: UUID, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return []

@router.post("/{contact_id}/followups")
async def add_followup(contact_id: UUID, payload: dict, db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {}

@router.get("/fresh")
async def get_fresh_followups(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {"items": [], "total": 0}

@router.get("/repeat")
async def get_repeat_followups(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {"items": [], "total": 0}

@router.get("/today")
async def get_today_followups(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {"items": [], "total": 0}

@router.get("/bulk-followup")
async def get_bulk_followups(db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return {"items": [], "total": 0}
