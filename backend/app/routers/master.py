from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import User, UserRoleEnum, LeadSource, LeadFor, LeadPriorityMaster, TaskCategoryMaster, TaskLabelMaster
from app.schemas.master import (
    LeadSourceCreate, LeadSourceUpdate, LeadSourceResponse,
    LeadForCreate, LeadForUpdate, LeadForResponse,
    LeadPriorityCreate, LeadPriorityUpdate, LeadPriorityResponse,
    TaskCategoryCreate, TaskCategoryUpdate, TaskCategoryResponse,
    TaskLabelCreate, TaskLabelUpdate, TaskLabelResponse
)
from app.auth.__init__ import get_current_active_user

router = APIRouter(prefix="/master", tags=["Master Data"])

def verify_admin_or_manager(user: User):
    if user.role not in [UserRoleEnum.ADMIN.value, UserRoleEnum.MANAGER.value]:
        raise HTTPException(status_code=403, detail="Not authorized to modify master data")

# --- Lead Source ---
@router.post("/lead-sources", response_model=LeadSourceResponse)
async def create_lead_source(item_in: LeadSourceCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    db_item = LeadSource(**item_in.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.get("/lead-sources", response_model=List[LeadSourceResponse])
async def read_lead_sources(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    result = await db.execute(select(LeadSource))
    return result.scalars().all()

@router.patch("/lead-sources/{item_id}", response_model=LeadSourceResponse)
async def update_lead_source(item_id: UUID, item_in: LeadSourceUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    result = await db.execute(select(LeadSource).where(LeadSource.id == item_id))
    db_item = result.scalar_first()
    if not db_item: raise HTTPException(status_code=404, detail="Not found")
    for k, v in item_in.model_dump(exclude_unset=True).items(): setattr(db_item, k, v)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.delete("/lead-sources/{item_id}")
async def delete_lead_source(item_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    result = await db.execute(select(LeadSource).where(LeadSource.id == item_id))
    db_item = result.scalar_first()
    if not db_item: raise HTTPException(status_code=404, detail="Not found")
    await db.delete(db_item)
    await db.commit()
    return {"detail": "Deleted successfully"}

# --- Lead For ---
@router.post("/lead-fors", response_model=LeadForResponse)
async def create_lead_for(item_in: LeadForCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    db_item = LeadFor(**item_in.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.get("/lead-fors", response_model=List[LeadForResponse])
async def read_lead_fors(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    result = await db.execute(select(LeadFor))
    return result.scalars().all()

@router.patch("/lead-fors/{item_id}", response_model=LeadForResponse)
async def update_lead_for(item_id: UUID, item_in: LeadForUpdate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    result = await db.execute(select(LeadFor).where(LeadFor.id == item_id))
    db_item = result.scalar_first()
    if not db_item: raise HTTPException(status_code=404, detail="Not found")
    for k, v in item_in.model_dump(exclude_unset=True).items(): setattr(db_item, k, v)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.delete("/lead-fors/{item_id}")
async def delete_lead_for(item_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    result = await db.execute(select(LeadFor).where(LeadFor.id == item_id))
    db_item = result.scalar_first()
    if not db_item: raise HTTPException(status_code=404, detail="Not found")
    await db.delete(db_item)
    await db.commit()
    return {"detail": "Deleted successfully"}

# --- Lead Priority ---
@router.post("/lead-priorities", response_model=LeadPriorityResponse)
async def create_lead_priority(item_in: LeadPriorityCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    if user.role != UserRoleEnum.ADMIN.value: raise HTTPException(status_code=403, detail="Admin only")
    db_item = LeadPriorityMaster(**item_in.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.get("/lead-priorities", response_model=List[LeadPriorityResponse])
async def read_lead_priorities(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    result = await db.execute(select(LeadPriorityMaster))
    return result.scalars().all()

# --- Task Category ---
@router.post("/task-categories", response_model=TaskCategoryResponse)
async def create_task_category(item_in: TaskCategoryCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    db_item = TaskCategoryMaster(**item_in.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.get("/task-categories", response_model=List[TaskCategoryResponse])
async def read_task_categories(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    result = await db.execute(select(TaskCategoryMaster))
    return result.scalars().all()

# --- Task Label ---
@router.post("/task-labels", response_model=TaskLabelResponse)
async def create_task_label(item_in: TaskLabelCreate, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    verify_admin_or_manager(user)
    db_item = TaskLabelMaster(**item_in.model_dump())
    db.add(db_item)
    await db.commit()
    await db.refresh(db_item)
    return db_item

@router.get("/task-labels", response_model=List[TaskLabelResponse])
async def read_task_labels(db: AsyncSession = Depends(get_db), user: User = Depends(get_current_active_user)):
    result = await db.execute(select(TaskLabelMaster))
    return result.scalars().all()
