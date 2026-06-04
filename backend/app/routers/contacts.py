"""
Contacts Router — /api/v1/contacts/

IMPORTANT: Static-path routes are declared BEFORE parametric /{id} routes
to avoid routing conflicts in FastAPI.

Route order:
  1.  GET  /contacts/fresh             — Contacts with no prior follow-up
  2.  GET  /contacts/repeat            — Contacts with 1+ follow-ups
  3.  GET  /contacts/today             — Follow-ups due today
  4.  GET  /contacts/bulk-followup     — Contacts with next_followup_date overdue
  5.  GET  /contacts                   — Paginated list (agents see own)
  6.  POST /contacts                   — Create contact
  7.  GET  /contacts/{id}              — Get single contact
  8.  PUT  /contacts/{id}              — Update contact
  9.  DELETE /contacts/{id}            — Soft delete (TL+)
  10. POST /contacts/bulk-delete       — Bulk soft delete (TL+)
  11. POST /contacts/import            — CSV import (stub)
  12. GET  /contacts/{id}/followups    — Get followups for contact
  13. POST /contacts/{id}/followups    — Log a new follow-up
"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from loguru import logger
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    get_current_active_user,
    require_tl_plus,
)
from app.database import get_db
from app.models import Contact, EmailTemplate, FollowUp, User, UserRole, WhatsAppTemplate

router = APIRouter()


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _serialize_contact(c: Contact) -> dict:
    """Serialize a Contact ORM object to a response dict."""
    return {
        "id": str(c.id),
        "contact_person": c.contact_person,
        "company_name": c.company_name,
        "mobile": c.mobile,
        "whatsapp": c.whatsapp,
        "email": c.email,
        "lead_priority": c.lead_priority,
        "lead_type": c.lead_type,
        "lead_status": c.lead_status,
        "lead_source_id": str(c.lead_source_id) if c.lead_source_id else None,
        "lead_for_id": str(c.lead_for_id) if c.lead_for_id else None,
        "address": c.address,
        "country": c.country,
        "state": c.state,
        "city": c.city,
        "pincode": c.pincode,
        "reference_person": c.reference_person,
        "reference_mobile": c.reference_mobile,
        "business_card_path": c.business_card_path,
        "email_template_id": str(c.email_template_id) if c.email_template_id else None,
        "whatsapp_template_id": str(c.whatsapp_template_id) if c.whatsapp_template_id else None,
        "allocated_to_id": str(c.allocated_to_id) if c.allocated_to_id else None,
        "added_by_id": str(c.added_by_id) if c.added_by_id else None,
        "opted_out": c.opted_out,
        "timezone": c.timezone,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


def _serialize_followup(f: FollowUp) -> dict:
    """Serialize a FollowUp ORM object to a response dict."""
    return {
        "id": str(f.id),
        "contact_id": str(f.contact_id),
        "reporting_details": f.reporting_details,
        "status": f.status,
        "lead_status": f.lead_status,
        "next_followup_date": f.next_followup_date.isoformat() if f.next_followup_date else None,
        "email_template_id": str(f.email_template_id) if f.email_template_id else None,
        "whatsapp_template_id": str(f.whatsapp_template_id) if f.whatsapp_template_id else None,
        "performed_by_id": str(f.performed_by_id),
        "is_overdue": f.is_overdue,
        "created_at": f.created_at.isoformat() if f.created_at else None,
    }


def _apply_role_scope(query, current_user: User):
    """
    Apply data-scope filter based on user role.
    Sales Executives can only see contacts allocated to them.
    TL+ sees all.
    """
    if current_user.role == "Sales Executive":
        query = query.where(Contact.allocated_to_id == current_user.id)
    return query


async def _get_contact_or_404(contact_id: UUID, db: AsyncSession) -> Contact:
    """Fetch a contact by ID or raise 404."""
    result = await db.execute(
        select(Contact).where(
            Contact.id == contact_id,
            Contact.is_deleted == False,  # noqa: E712
        )
    )
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contact {contact_id} not found",
        )
    return contact


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 1. GET /contacts/fresh — MUST come before /{id} ─────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/fresh",
    response_model=dict,
    summary="Fresh contacts (no follow-up logged yet)",
    status_code=status.HTTP_200_OK,
)
async def list_fresh_contacts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Return contacts that have never had a follow-up logged (no rows in followups table).
    Scoped by role: Sales Executives see only their allocated contacts.
    """
    # Subquery: contact IDs that DO have at least one follow-up
    has_followup_sq = select(FollowUp.contact_id).distinct().scalar_subquery()

    query = select(Contact).where(
        Contact.is_deleted == False,  # noqa: E712
        Contact.id.not_in(has_followup_sq),
    )
    query = _apply_role_scope(query, current_user)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Contact.created_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_contact(c) for c in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 2. GET /contacts/repeat ──────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/repeat",
    response_model=dict,
    summary="Repeat contacts (1+ follow-ups already logged)",
    status_code=status.HTTP_200_OK,
)
async def list_repeat_contacts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Return contacts that have had at least one follow-up logged.
    Scoped by role.
    """
    has_followup_sq = select(FollowUp.contact_id).distinct().scalar_subquery()

    query = select(Contact).where(
        Contact.is_deleted == False,  # noqa: E712
        Contact.id.in_(has_followup_sq),
    )
    query = _apply_role_scope(query, current_user)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Contact.updated_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_contact(c) for c in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 3. GET /contacts/today ───────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/today",
    response_model=dict,
    summary="Contacts with follow-ups scheduled for today",
    status_code=status.HTTP_200_OK,
)
async def list_todays_followup_contacts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Return contacts whose latest follow-up has a next_followup_date falling on today
    (UTC date). Scoped by role.
    """
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = now.replace(hour=23, minute=59, second=59, microsecond=999999)

    # Contact IDs that have a follow-up due today
    due_today_sq = (
        select(FollowUp.contact_id)
        .where(
            FollowUp.next_followup_date >= today_start,
            FollowUp.next_followup_date <= today_end,
        )
        .distinct()
        .scalar_subquery()
    )

    query = select(Contact).where(
        Contact.is_deleted == False,  # noqa: E712
        Contact.id.in_(due_today_sq),
    )
    query = _apply_role_scope(query, current_user)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Contact.updated_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_contact(c) for c in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 4. GET /contacts/bulk-followup ───────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/bulk-followup",
    response_model=dict,
    summary="Contacts with overdue next-follow-up date (bulk follow-up view)",
    status_code=status.HTTP_200_OK,
)
async def list_bulk_followup_contacts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Return contacts whose most recent follow-up has a next_followup_date in the past.
    These contacts are overdue for action. Scoped by role.
    """
    now = datetime.now(timezone.utc)

    overdue_sq = (
        select(FollowUp.contact_id)
        .where(
            FollowUp.next_followup_date < now,
            FollowUp.next_followup_date.isnot(None),
        )
        .distinct()
        .scalar_subquery()
    )

    query = select(Contact).where(
        Contact.is_deleted == False,  # noqa: E712
        Contact.id.in_(overdue_sq),
    )
    query = _apply_role_scope(query, current_user)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Contact.updated_at.asc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_contact(c) for c in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 5. GET /contacts — Paginated list ───────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "",
    response_model=dict,
    summary="List contacts (paginated, scoped by role)",
    status_code=status.HTTP_200_OK,
)
async def list_contacts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(
        default=None, description="Search by name, mobile, email, or company"
    ),
    lead_status: Optional[str] = Query(default=None, description="Filter by lead_status"),
    lead_priority: Optional[str] = Query(default=None, description="Filter by priority"),
    lead_source_id: Optional[UUID] = Query(default=None),
    allocated_to_id: Optional[UUID] = Query(default=None),
    sort_by: str = Query(default="created_at", description="Sort field"),
    sort_order: str = Query(default="desc", description="asc or desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Paginated, filtered list of contacts.

    Role-based scoping:
    - Sales Executive: sees only their own allocated contacts
    - TL / Sales Head / Admin: sees all contacts
    """
    query = select(Contact).where(Contact.is_deleted == False)  # noqa: E712
    query = _apply_role_scope(query, current_user)

    # Filters
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Contact.contact_person.ilike(term),
                Contact.mobile.ilike(term),
                Contact.email.ilike(term),
                Contact.company_name.ilike(term),
            )
        )
    if lead_status:
        query = query.where(Contact.lead_status == lead_status)
    if lead_priority:
        query = query.where(Contact.lead_priority == lead_priority)
    if lead_source_id:
        query = query.where(Contact.lead_source_id == lead_source_id)
    if allocated_to_id:
        query = query.where(Contact.allocated_to_id == allocated_to_id)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Sorting
    sort_map = {
        "created_at": Contact.created_at,
        "updated_at": Contact.updated_at,
        "contact_person": Contact.contact_person,
        "lead_priority": Contact.lead_priority,
        "lead_status": Contact.lead_status,
    }
    sort_col = sort_map.get(sort_by, Contact.created_at)
    query = query.order_by(
        sort_col.asc() if sort_order == "asc" else sort_col.desc()
    )

    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_contact(c) for c in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 6. POST /contacts — Create ───────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "",
    response_model=dict,
    summary="Create a new contact",
    status_code=status.HTTP_201_CREATED,
)
async def create_contact(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Create a new contact record.
    The creating user is recorded as added_by_id.
    Validates optional FK references (email_template_id, whatsapp_template_id).

    Required body fields:
      - contact_person (str)
      - mobile (str)
    """
    contact_person = (payload.get("contact_person") or "").strip()
    mobile = (payload.get("mobile") or "").strip()

    if not contact_person:
        raise HTTPException(status_code=422, detail="'contact_person' is required")
    if not mobile:
        raise HTTPException(status_code=422, detail="'mobile' is required")

    # Validate optional FK — email template
    email_template_id = payload.get("email_template_id")
    if email_template_id:
        et = await db.execute(
            select(EmailTemplate).where(EmailTemplate.id == UUID(str(email_template_id)))
        )
        if not et.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="email_template_id not found")

    # Validate optional FK — whatsapp template
    wa_template_id = payload.get("whatsapp_template_id")
    if wa_template_id:
        wt = await db.execute(
            select(WhatsAppTemplate).where(
                WhatsAppTemplate.id == UUID(str(wa_template_id))
            )
        )
        if not wt.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="whatsapp_template_id not found")

    contact = Contact(
        contact_person=contact_person,
        mobile=mobile,
        company_name=payload.get("company_name"),
        whatsapp=payload.get("whatsapp"),
        email=payload.get("email", "").lower() or None,
        lead_priority=payload.get("lead_priority", "Medium"),
        lead_type=payload.get("lead_type", "self_sourced"),
        lead_status=payload.get("lead_status", "Open"),
        lead_source_id=UUID(str(payload["lead_source_id"])) if payload.get("lead_source_id") else None,
        lead_for_id=UUID(str(payload["lead_for_id"])) if payload.get("lead_for_id") else None,
        address=payload.get("address"),
        country=payload.get("country"),
        state=payload.get("state"),
        city=payload.get("city"),
        pincode=payload.get("pincode"),
        reference_person=payload.get("reference_person"),
        reference_mobile=payload.get("reference_mobile"),
        business_card_path=payload.get("business_card_path"),
        email_template_id=UUID(str(email_template_id)) if email_template_id else None,
        whatsapp_template_id=UUID(str(wa_template_id)) if wa_template_id else None,
        allocated_to_id=UUID(str(payload["allocated_to_id"])) if payload.get("allocated_to_id") else None,
        timezone=payload.get("timezone"),
        added_by_id=current_user.id,
    )
    db.add(contact)
    await db.commit()
    await db.refresh(contact)

    logger.info(f"✅ Contact created: {contact_person} by {current_user.email}")
    return _serialize_contact(contact)


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 7. GET /contacts/{id} ────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/{contact_id}",
    response_model=dict,
    summary="Get a single contact by ID",
    status_code=status.HTTP_200_OK,
)
async def get_contact(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Retrieve a single contact by UUID.
    Sales Executives can only access contacts allocated to them.
    """
    contact = await _get_contact_or_404(contact_id, db)

    # Role-scope check
    if (
        current_user.role == "Sales Executive"
        and str(contact.allocated_to_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this contact",
        )

    return _serialize_contact(contact)


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 8. PUT /contacts/{id} ────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.put(
    "/{contact_id}",
    response_model=dict,
    summary="Update a contact",
    status_code=status.HTTP_200_OK,
)
async def update_contact(
    contact_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Partial update of a contact.
    Sales Executives can only update contacts allocated to them.
    """
    contact = await _get_contact_or_404(contact_id, db)

    if (
        current_user.role == "Sales Executive"
        and str(contact.allocated_to_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update contacts allocated to you",
        )

    # Updatable fields
    simple_fields = (
        "contact_person", "company_name", "mobile", "whatsapp", "email",
        "lead_priority", "lead_type", "lead_status", "address", "country",
        "state", "city", "pincode", "reference_person", "reference_mobile",
        "business_card_path", "timezone", "opted_out",
    )
    for field in simple_fields:
        if field in payload:
            setattr(contact, field, payload[field])

    # UUID FK fields
    uuid_fields = (
        "lead_source_id", "lead_for_id", "email_template_id",
        "whatsapp_template_id", "allocated_to_id",
    )
    for field in uuid_fields:
        if field in payload:
            val = payload[field]
            setattr(contact, field, UUID(str(val)) if val else None)

    await db.commit()
    await db.refresh(contact)

    logger.info(f"✏️  Contact updated: {contact_id} by {current_user.email}")
    return _serialize_contact(contact)


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 9. DELETE /contacts/{id} — Soft delete (TL+) ────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.delete(
    "/{contact_id}",
    summary="Soft-delete a contact (TL+ only)",
    status_code=status.HTTP_200_OK,
)
async def delete_contact(
    contact_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Soft-delete a contact by setting is_deleted=True. TL+ only.
    The record is never physically removed.
    """
    contact = await _get_contact_or_404(contact_id, db)
    contact.is_deleted = True
    await db.commit()

    logger.info(f"🗑️  Contact soft-deleted: {contact_id} by {current_user.email}")
    return {"detail": f"Contact {contact_id} has been deleted"}


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 10. POST /contacts/bulk-delete — Bulk soft delete (TL+) ─────────────────
# NOTE: Must be declared BEFORE /{contact_id} to avoid routing conflicts — but
#       since it's a POST this is fine alongside GET /{contact_id}.
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/bulk-delete",
    summary="Bulk soft-delete contacts (TL+ only)",
    status_code=status.HTTP_200_OK,
)
async def bulk_delete_contacts(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Soft-delete multiple contacts in a single request.
    Payload: { "contact_ids": ["uuid1", "uuid2", ...] }
    Limited to 200 contacts per request.
    """
    contact_ids = payload.get("contact_ids") or []
    if not contact_ids:
        raise HTTPException(status_code=422, detail="'contact_ids' list is required")
    if len(contact_ids) > 200:
        raise HTTPException(
            status_code=400, detail="Bulk delete is limited to 200 contacts per request"
        )

    deleted_ids = []
    not_found_ids = []

    for cid_str in contact_ids:
        try:
            cid = UUID(str(cid_str))
        except (ValueError, TypeError):
            not_found_ids.append(str(cid_str))
            continue

        result = await db.execute(
            select(Contact).where(Contact.id == cid, Contact.is_deleted == False)  # noqa: E712
        )
        contact = result.scalar_one_or_none()
        if not contact:
            not_found_ids.append(str(cid))
            continue

        contact.is_deleted = True
        deleted_ids.append(str(cid))

    await db.commit()

    logger.info(
        f"🗑️  Bulk delete: {len(deleted_ids)} contacts by {current_user.email}"
    )
    return {
        "deleted": len(deleted_ids),
        "deleted_ids": deleted_ids,
        "not_found": len(not_found_ids),
        "not_found_ids": not_found_ids,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 11. POST /contacts/import — CSV import ───────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/import",
    summary="Import contacts from CSV (stub — enqueues to Celery)",
    status_code=status.HTTP_202_ACCEPTED,
)
async def import_contacts(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Accept a CSV file upload for bulk contact import.
    Validates the file extension, then enqueues a Celery task for async processing.
    Returns a batch_id that the caller can use to poll for status.

    Expected CSV columns (first row = header):
      contact_person, mobile, email, company_name, lead_priority, lead_status, ...
    """
    if not file.filename or not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=422,
            detail="Only CSV files are accepted (.csv extension required)",
        )

    # Read the raw bytes (limit to 50 MB)
    MAX_BYTES = 50 * 1024 * 1024  # 50 MB
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit")

    # In production, persist file to S3/local and enqueue a Celery task.
    # Here we return a stub accepted response.
    import uuid as _uuid
    batch_id = str(_uuid.uuid4())

    logger.info(
        f"📦 Contact import received: file={file.filename}, size={len(content)} bytes "
        f"by {current_user.email} — batch_id={batch_id}"
    )

    return {
        "status": "accepted",
        "batch_id": batch_id,
        "filename": file.filename,
        "size_bytes": len(content),
        "message": "Import enqueued. Poll /imports/{batch_id} for status.",
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 12. GET /contacts/{id}/followups ────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/{contact_id}/followups",
    response_model=dict,
    summary="Get all follow-ups for a contact",
    status_code=status.HTTP_200_OK,
)
async def get_contact_followups(
    contact_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Paginated list of follow-ups for a given contact.
    Sales Executives can only access follow-ups for their allocated contacts.
    """
    contact = await _get_contact_or_404(contact_id, db)

    # Role-scope check
    if (
        current_user.role == "Sales Executive"
        and str(contact.allocated_to_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this contact's follow-ups",
        )

    query = select(FollowUp).where(FollowUp.contact_id == contact_id)
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(FollowUp.created_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "contact_id": str(contact_id),
        "items": [_serialize_followup(f) for f in items],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── 13. POST /contacts/{id}/followups ───────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.post(
    "/{contact_id}/followups",
    response_model=dict,
    summary="Log a new follow-up for a contact",
    status_code=status.HTTP_201_CREATED,
)
async def create_contact_followup(
    contact_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Append a follow-up log entry for a contact.
    Also updates the contact's lead_status if 'lead_status' is provided in payload.
    Sales Executives can only log follow-ups for their allocated contacts.

    Required body:
      - reporting_details (str): What happened during the follow-up
      - status (str): Follow-up outcome status (e.g. 'Connected', 'No Answer')
      - lead_status (str): Updated lead status (e.g. 'Open', 'Interested', 'Closed')

    Optional:
      - next_followup_date (ISO datetime): When to follow up next
      - email_template_id (UUID)
      - whatsapp_template_id (UUID)
    """
    contact = await _get_contact_or_404(contact_id, db)

    # Role-scope check
    if (
        current_user.role == "Sales Executive"
        and str(contact.allocated_to_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only log follow-ups for contacts allocated to you",
        )

    reporting_details = (payload.get("reporting_details") or "").strip()
    fu_status = (payload.get("status") or "").strip()
    lead_status = (payload.get("lead_status") or "").strip()

    if not reporting_details:
        raise HTTPException(status_code=422, detail="'reporting_details' is required")
    if not fu_status:
        raise HTTPException(status_code=422, detail="'status' is required")
    if not lead_status:
        raise HTTPException(status_code=422, detail="'lead_status' is required")

    # Parse next_followup_date if provided
    next_followup_date = None
    nfd_raw = payload.get("next_followup_date")
    if nfd_raw:
        try:
            next_followup_date = datetime.fromisoformat(str(nfd_raw))
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail="Invalid next_followup_date format. Use ISO 8601.",
            )

    # Determine if this follow-up is overdue (scheduled in the past)
    is_overdue = bool(
        next_followup_date and next_followup_date < datetime.now(timezone.utc)
    )

    followup = FollowUp(
        contact_id=contact_id,
        reporting_details=reporting_details,
        status=fu_status,
        lead_status=lead_status,
        next_followup_date=next_followup_date,
        email_template_id=UUID(str(payload["email_template_id"])) if payload.get("email_template_id") else None,
        whatsapp_template_id=UUID(str(payload["whatsapp_template_id"])) if payload.get("whatsapp_template_id") else None,
        performed_by_id=current_user.id,
        is_overdue=is_overdue,
    )
    db.add(followup)

    # Update the contact's current lead_status
    contact.lead_status = lead_status

    await db.commit()
    await db.refresh(followup)

    logger.info(
        f"📝 FollowUp logged: contact={contact_id}, status={fu_status} "
        f"by {current_user.email}"
    )
    return _serialize_followup(followup)
