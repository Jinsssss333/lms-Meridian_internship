"""
Master Data Router — /api/v1/master/

Endpoints for managing lookup/master data tables.

Lead Sources:
  GET    /master/lead-sources          — List (paginated + search, all roles)
  POST   /master/lead-sources          — Create (Sales Head+)
  PUT    /master/lead-sources/{id}     — Update (Sales Head+)
  DELETE /master/lead-sources/{id}     — Soft-deactivate (Admin only)

Lead For:
  GET    /master/lead-for              — List (paginated + search, all roles)
  POST   /master/lead-for             — Create (Sales Head+)
  PUT    /master/lead-for/{id}         — Update (Sales Head+)
  DELETE /master/lead-for/{id}         — Soft-deactivate (Admin only)
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    get_current_active_user,
    require_admin,
    require_sales_head_plus,
)
from app.database import get_db
from app.models import LeadForMaster, LeadSourceMaster, User

router = APIRouter()


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Lead Source Master ───────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/lead-sources",
    response_model=dict,
    summary="List all lead sources (paginated)",
    status_code=status.HTTP_200_OK,
)
async def list_lead_sources(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=25, ge=1, le=200, description="Items per page"),
    search: Optional[str] = Query(default=None, description="Search by name"),
    is_active: Optional[bool] = Query(default=None, description="Filter by active status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Paginated list of lead source master records.
    Available to all authenticated roles. Supports name search and active filter.
    """
    query = select(LeadSourceMaster)

    if search:
        query = query.where(LeadSourceMaster.name.ilike(f"%{search.strip()}%"))
    if is_active is not None:
        query = query.where(LeadSourceMaster.is_active == is_active)

    # Total count before pagination
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(LeadSourceMaster.name.asc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(item.id),
                "name": item.name,
                "default_followup_channel": item.default_followup_channel,
                "daily_intake_cap": item.daily_intake_cap,
                "weekly_intake_cap": item.weekly_intake_cap,
                "is_active": item.is_active,
                "created_at": item.created_at.isoformat() if item.created_at else None,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item in items
        ],
    }


@router.post(
    "/lead-sources",
    response_model=dict,
    summary="Create a new lead source (Sales Head+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_lead_source(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Create a new LeadSourceMaster entry.
    Enforces unique name constraint at application layer before DB insert.
    Requires Sales Head or higher role.

    Body fields:
      - name (str, required): Unique source name
      - default_followup_channel (str, optional): call/whatsapp/email
      - daily_intake_cap (int, optional)
      - weekly_intake_cap (int, optional)
    """
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'name' is required",
        )

    # Enforce unique name
    existing = await db.execute(
        select(LeadSourceMaster).where(LeadSourceMaster.name == name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Lead source '{name}' already exists",
        )

    channel = payload.get("default_followup_channel")
    if channel and channel not in ("call", "whatsapp", "email"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="default_followup_channel must be one of: call, whatsapp, email",
        )

    record = LeadSourceMaster(
        name=name,
        default_followup_channel=channel,
        daily_intake_cap=payload.get("daily_intake_cap"),
        weekly_intake_cap=payload.get("weekly_intake_cap"),
        is_active=True,
        created_by_id=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ LeadSource created: '{name}' by {current_user.email}")
    return {
        "id": str(record.id),
        "name": record.name,
        "default_followup_channel": record.default_followup_channel,
        "daily_intake_cap": record.daily_intake_cap,
        "weekly_intake_cap": record.weekly_intake_cap,
        "is_active": record.is_active,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.put(
    "/lead-sources/{source_id}",
    response_model=dict,
    summary="Update a lead source (Sales Head+)",
    status_code=status.HTTP_200_OK,
)
async def update_lead_source(
    source_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Partial update of LeadSourceMaster.
    Only provided fields are updated (all fields optional).
    Requires Sales Head or higher role.
    """
    result = await db.execute(
        select(LeadSourceMaster).where(LeadSourceMaster.id == source_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead source {source_id} not found",
        )

    # Apply updates for each supported field
    if "name" in payload:
        new_name = (payload["name"] or "").strip()
        if not new_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="'name' cannot be empty",
            )
        # Ensure uniqueness if name is being changed
        if new_name != record.name:
            dup = await db.execute(
                select(LeadSourceMaster).where(LeadSourceMaster.name == new_name)
            )
            if dup.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Lead source '{new_name}' already exists",
                )
        record.name = new_name

    if "default_followup_channel" in payload:
        channel = payload["default_followup_channel"]
        if channel and channel not in ("call", "whatsapp", "email"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="default_followup_channel must be one of: call, whatsapp, email",
            )
        record.default_followup_channel = channel

    if "daily_intake_cap" in payload:
        record.daily_intake_cap = payload["daily_intake_cap"]
    if "weekly_intake_cap" in payload:
        record.weekly_intake_cap = payload["weekly_intake_cap"]
    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)

    logger.info(f"✏️  LeadSource updated: '{record.name}' by {current_user.email}")
    return {
        "id": str(record.id),
        "name": record.name,
        "default_followup_channel": record.default_followup_channel,
        "daily_intake_cap": record.daily_intake_cap,
        "weekly_intake_cap": record.weekly_intake_cap,
        "is_active": record.is_active,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }


@router.delete(
    "/lead-sources/{source_id}",
    summary="Soft-deactivate a lead source (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_lead_source(
    source_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Soft-deactivate a LeadSourceMaster entry (sets is_active=False).
    Hard deletion is never performed — Admin only.
    """
    result = await db.execute(
        select(LeadSourceMaster).where(LeadSourceMaster.id == source_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead source {source_id} not found",
        )

    if not record.is_active:
        return {"detail": f"Lead source '{record.name}' is already inactive"}

    record.is_active = False
    await db.commit()

    logger.info(f"🗑️  LeadSource deactivated: '{record.name}' by {current_user.email}")
    return {"detail": f"Lead source '{record.name}' has been deactivated"}


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Lead For Master ──────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/lead-for",
    response_model=dict,
    summary="List all lead-for entries (paginated)",
    status_code=status.HTTP_200_OK,
)
async def list_lead_for(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None, description="Search by name"),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Paginated list of LeadForMaster records.
    Available to all authenticated roles.
    """
    query = select(LeadForMaster)

    if search:
        query = query.where(LeadForMaster.name.ilike(f"%{search.strip()}%"))
    if is_active is not None:
        query = query.where(LeadForMaster.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(LeadForMaster.name.asc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(item.id),
                "name": item.name,
                "is_active": item.is_active,
                "created_at": item.created_at.isoformat() if item.created_at else None,
                "updated_at": item.updated_at.isoformat() if item.updated_at else None,
            }
            for item in items
        ],
    }


@router.post(
    "/lead-for",
    response_model=dict,
    summary="Create a new lead-for entry (Sales Head+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_lead_for(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Create a new LeadForMaster entry.
    Requires Sales Head or higher role.

    Body fields:
      - name (str, required): Unique name for the lead-for category
    """
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="'name' is required",
        )

    # Enforce unique name
    existing = await db.execute(
        select(LeadForMaster).where(LeadForMaster.name == name)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Lead-for entry '{name}' already exists",
        )

    record = LeadForMaster(
        name=name,
        is_active=True,
        created_by_id=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ LeadFor created: '{name}' by {current_user.email}")
    return {
        "id": str(record.id),
        "name": record.name,
        "is_active": record.is_active,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.put(
    "/lead-for/{leadfor_id}",
    response_model=dict,
    summary="Update a lead-for entry (Sales Head+)",
    status_code=status.HTTP_200_OK,
)
async def update_lead_for(
    leadfor_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Partial update of LeadForMaster entry.
    Requires Sales Head or higher role.
    """
    result = await db.execute(
        select(LeadForMaster).where(LeadForMaster.id == leadfor_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead-for entry {leadfor_id} not found",
        )

    if "name" in payload:
        new_name = (payload["name"] or "").strip()
        if not new_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="'name' cannot be empty",
            )
        if new_name != record.name:
            dup = await db.execute(
                select(LeadForMaster).where(LeadForMaster.name == new_name)
            )
            if dup.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Lead-for entry '{new_name}' already exists",
                )
        record.name = new_name

    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)

    logger.info(f"✏️  LeadFor updated: '{record.name}' by {current_user.email}")
    return {
        "id": str(record.id),
        "name": record.name,
        "is_active": record.is_active,
        "updated_at": record.updated_at.isoformat() if record.updated_at else None,
    }


@router.delete(
    "/lead-for/{leadfor_id}",
    summary="Soft-deactivate a lead-for entry (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_lead_for(
    leadfor_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Soft-deactivate (is_active=False) a LeadForMaster entry. Admin only.
    """
    result = await db.execute(
        select(LeadForMaster).where(LeadForMaster.id == leadfor_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead-for entry {leadfor_id} not found",
        )

    if not record.is_active:
        return {"detail": f"Lead-for entry '{record.name}' is already inactive"}

    record.is_active = False
    await db.commit()

    logger.info(f"🗑️  LeadFor deactivated: '{record.name}' by {current_user.email}")
    return {"detail": f"Lead-for entry '{record.name}' has been deactivated"}
