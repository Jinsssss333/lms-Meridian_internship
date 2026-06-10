"""
Templates Router — /api/v1/templates/

Full CRUD for EmailTemplate and WhatsAppTemplate.

Email Templates:
  GET    /templates/email             — List (paginated, all roles)
  POST   /templates/email             — Create (Sales Head+)
  GET    /templates/email/{id}        — Get single
  PUT    /templates/email/{id}        — Update (Sales Head+)
  DELETE /templates/email/{id}        — Soft deactivate (Admin)

WhatsApp Templates:
  GET    /templates/whatsapp          — List (paginated, all roles)
  POST   /templates/whatsapp          — Create (Sales Head+)
  GET    /templates/whatsapp/{id}     — Get single
  PUT    /templates/whatsapp/{id}     — Update (Sales Head+)
  DELETE /templates/whatsapp/{id}     — Soft deactivate (Admin)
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
from app.models import EmailTemplate, User, WhatsAppTemplate

router = APIRouter()


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Email Templates ──────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


def _serialize_email(t: EmailTemplate) -> dict:
    """Serialize EmailTemplate to dict."""
    return {
        "id": str(t.id),
        "title": t.title,
        "subject": t.subject,
        "body_html": t.body_html,
        "is_active": t.is_active,
        "created_by_id": str(t.created_by_id) if t.created_by_id else None,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }


@router.get(
    "/email",
    response_model=dict,
    summary="List email templates (paginated, all roles)",
    status_code=status.HTTP_200_OK,
)
async def list_email_templates(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None, description="Search by title or subject"),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return paginated email templates. Available to all authenticated roles."""
    query = select(EmailTemplate)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            EmailTemplate.title.ilike(term) | EmailTemplate.subject.ilike(term)
        )
    if is_active is not None:
        query = query.where(EmailTemplate.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(EmailTemplate.created_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_email(t) for t in items],
    }


@router.post(
    "/email",
    response_model=dict,
    summary="Create an email template (Sales Head+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_email_template(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Create a new EmailTemplate.
    Requires Sales Head or higher.

    Body:
      - title (str, required)
      - subject (str, required)
      - body_html (str, required): Full HTML body
    """
    title = (payload.get("title") or "").strip()
    subject = (payload.get("subject") or "").strip()
    body_html = (payload.get("body_html") or "").strip()

    if not title:
        raise HTTPException(status_code=422, detail="'title' is required")
    if not subject:
        raise HTTPException(status_code=422, detail="'subject' is required")
    if not body_html:
        raise HTTPException(status_code=422, detail="'body_html' is required")

    record = EmailTemplate(
        title=title,
        subject=subject,
        body_html=body_html,
        is_active=True,
        created_by_id=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ EmailTemplate created: '{title}' by {current_user.email}")
    return _serialize_email(record)


@router.get(
    "/email/{template_id}",
    response_model=dict,
    summary="Get a single email template",
    status_code=status.HTTP_200_OK,
)
async def get_email_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Retrieve a single EmailTemplate by ID. Available to all authenticated roles."""
    result = await db.execute(
        select(EmailTemplate).where(EmailTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Email template {template_id} not found",
        )
    return _serialize_email(record)


@router.put(
    "/email/{template_id}",
    response_model=dict,
    summary="Update an email template (Sales Head+)",
    status_code=status.HTTP_200_OK,
)
async def update_email_template(
    template_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """Partial update of an EmailTemplate. Requires Sales Head or higher."""
    result = await db.execute(
        select(EmailTemplate).where(EmailTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Email template {template_id} not found",
        )

    for field in ("title", "subject", "body_html"):
        if field in payload and payload[field] is not None:
            setattr(record, field, payload[field].strip())

    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)

    logger.info(f"✏️  EmailTemplate updated: {template_id} by {current_user.email}")
    return _serialize_email(record)


@router.delete(
    "/email/{template_id}",
    summary="Soft-deactivate an email template (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_email_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Soft-deactivate an EmailTemplate (is_active=False). Admin only."""
    result = await db.execute(
        select(EmailTemplate).where(EmailTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Email template {template_id} not found",
        )

    if not record.is_active:
        return {"detail": f"Email template '{record.title}' is already inactive"}

    record.is_active = False
    await db.commit()

    logger.info(f"🗑️  EmailTemplate deactivated: {template_id} by {current_user.email}")
    return {"detail": f"Email template '{record.title}' has been deactivated"}


# ═══════════════════════════════════════════════════════════════════════════════
# ─── WhatsApp Templates ───────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


def _serialize_whatsapp(t: WhatsAppTemplate) -> dict:
    """Serialize WhatsAppTemplate to dict."""
    return {
        "id": str(t.id),
        "category": t.category,
        "title": t.title,
        "message": t.message,
        "is_active": t.is_active,
        "created_by_id": str(t.created_by_id) if t.created_by_id else None,
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }


@router.get(
    "/whatsapp",
    response_model=dict,
    summary="List WhatsApp templates (paginated, all roles)",
    status_code=status.HTTP_200_OK,
)
async def list_whatsapp_templates(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None, description="Search by title or category"),
    category: Optional[str] = Query(default=None, description="Filter by category"),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Return paginated WhatsApp templates. Available to all authenticated roles."""
    query = select(WhatsAppTemplate)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            WhatsAppTemplate.title.ilike(term) | WhatsAppTemplate.category.ilike(term)
        )
    if category:
        query = query.where(WhatsAppTemplate.category.ilike(f"%{category.strip()}%"))
    if is_active is not None:
        query = query.where(WhatsAppTemplate.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(WhatsAppTemplate.created_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_whatsapp(t) for t in items],
    }


@router.post(
    "/whatsapp",
    response_model=dict,
    summary="Create a WhatsApp template (Sales Head+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_whatsapp_template(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Create a new WhatsAppTemplate.
    Requires Sales Head or higher.

    Body:
      - category (str, required)
      - title (str, required)
      - message (str, required): Template message text
    """
    category = (payload.get("category") or "").strip()
    title = (payload.get("title") or "").strip()
    message = (payload.get("message") or "").strip()

    if not category:
        raise HTTPException(status_code=422, detail="'category' is required")
    if not title:
        raise HTTPException(status_code=422, detail="'title' is required")
    if not message:
        raise HTTPException(status_code=422, detail="'message' is required")

    record = WhatsAppTemplate(
        category=category,
        title=title,
        message=message,
        is_active=True,
        created_by_id=current_user.id,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ WhatsAppTemplate created: '{title}' by {current_user.email}")
    return _serialize_whatsapp(record)


@router.get(
    "/whatsapp/{template_id}",
    response_model=dict,
    summary="Get a single WhatsApp template",
    status_code=status.HTTP_200_OK,
)
async def get_whatsapp_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """Retrieve a single WhatsAppTemplate by ID. Available to all authenticated roles."""
    result = await db.execute(
        select(WhatsAppTemplate).where(WhatsAppTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WhatsApp template {template_id} not found",
        )
    return _serialize_whatsapp(record)


@router.put(
    "/whatsapp/{template_id}",
    response_model=dict,
    summary="Update a WhatsApp template (Sales Head+)",
    status_code=status.HTTP_200_OK,
)
async def update_whatsapp_template(
    template_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """Partial update of a WhatsAppTemplate. Requires Sales Head or higher."""
    result = await db.execute(
        select(WhatsAppTemplate).where(WhatsAppTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WhatsApp template {template_id} not found",
        )

    for field in ("category", "title", "message"):
        if field in payload and payload[field] is not None:
            setattr(record, field, payload[field].strip())

    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)

    logger.info(f"✏️  WhatsAppTemplate updated: {template_id} by {current_user.email}")
    return _serialize_whatsapp(record)


@router.delete(
    "/whatsapp/{template_id}",
    summary="Soft-deactivate a WhatsApp template (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_whatsapp_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Soft-deactivate a WhatsAppTemplate (is_active=False). Admin only."""
    result = await db.execute(
        select(WhatsAppTemplate).where(WhatsAppTemplate.id == template_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"WhatsApp template {template_id} not found",
        )

    if not record.is_active:
        return {"detail": f"WhatsApp template '{record.title}' is already inactive"}

    record.is_active = False
    await db.commit()

    logger.info(f"🗑️  WhatsAppTemplate deactivated: {template_id} by {current_user.email}")
    return {"detail": f"WhatsApp template '{record.title}' has been deactivated"}
