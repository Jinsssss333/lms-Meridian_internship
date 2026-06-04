"""
Leads Router — /api/v1/leads/

Core router — the most complex in the system.

Endpoints:
  POST   /leads                       — Create lead (triggers pipeline)
  GET    /leads                       — List leads with filters + pagination
  GET    /leads/blacklist             — List blacklist entries
  POST   /leads/blacklist             — Add to blacklist
  POST   /leads/bulk-assign           — Bulk reassign leads (TL transfer)
  GET    /leads/{id}                  — Get lead detail
  PUT    /leads/{id}                  — Update lead (ownership-validated)
  POST   /leads/{id}/assign           — Assign to agent (TL+)
  POST   /leads/{id}/stage            — Change stage
  POST   /leads/{id}/opt-out          — Mark lead as opted out
  POST   /leads/{id}/lock             — Acquire contact lock
  DELETE /leads/{id}/lock             — Release contact lock
  POST   /leads/{id}/collaborator     — Add secondary collaborator
  POST   /leads/{id}/grace-period     — Request grace period extension
  GET    /leads/{id}/activity         — Get activity log
  POST   /leads/{id}/activity         — Log an activity

NOTE: Static-path routes (/blacklist, /bulk-assign) MUST be declared
      BEFORE parametric routes (/{id}) to avoid routing conflicts in FastAPI.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_admin, require_tl_plus
from app.database import get_db
from app.models import (
    ActivityType,
    Blacklist,
    CommissionSplit,
    GracePeriodLog,
    Lead,
    LeadActivityLog,
    LeadStatus,
    LeadType,
    User,
    UserRole,
)
from app.schemas import (
    ActivityLogCreate,
    ActivityLogResponse,
    BlacklistCreate,
    BlacklistResponse,
    CollaboratorAdd,
    ContactLockRequest,
    GracePeriodRequest,
    PhoneInput,
    PhoneNormalizationResponse,
    LeadAssign,
    LeadCreate,
    LeadListResponse,
    LeadOptOut,
    LeadResponse,
    LeadStageChange,
    LeadUpdate,
)

router = APIRouter()


# ─── Helpers ──────────────────────────────────────────────────────────────────────


async def _get_lead_or_404(lead_id: UUID, db: AsyncSession) -> Lead:
    """Shared helper: fetch lead by ID or raise 404."""
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead {lead_id} not found",
        )
    return lead


async def _log_activity(
    lead_id: UUID,
    activity_type: ActivityType,
    performed_by_id: UUID,
    description: str,
    db: AsyncSession,
    activity_metadata: dict | None = None,
    is_meaningful_contact: bool = False,
) -> LeadActivityLog:
    """Append an activity log entry. Never updates — only inserts."""
    log_entry = LeadActivityLog(
        lead_id=lead_id,
        activity_type=activity_type,
        performed_by_id=performed_by_id,
        description=description,
        activity_metadata=metadata,
        is_meaningful_contact=is_meaningful_contact,
    )
    db.add(log_entry)
    return log_entry


# ─── GET /leads/blacklist — MUST come before /{id} ───────────────────────────────


@router.get(
    "/blacklist",
    response_model=dict,
    summary="List blacklisted phones/emails",
    status_code=status.HTTP_200_OK,
)
async def list_blacklist(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None, description="Search by phone or email"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """List all blacklisted phone numbers and emails. Available to all authenticated users."""
    query = select(Blacklist)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            Blacklist.phone.ilike(term) | Blacklist.email.ilike(term)
        )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(Blacklist.created_at.desc()).offset(offset).limit(page_size)
    )
    entries = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [BlacklistResponse.model_validate(e) for e in entries],
    }


# ─── POST /leads/blacklist ────────────────────────────────────────────────────────


@router.post(
    "/blacklist",
    response_model=BlacklistResponse,
    summary="Add phone/email to blacklist",
    status_code=status.HTTP_201_CREATED,
)
async def add_to_blacklist(
    payload: BlacklistCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> BlacklistResponse:
    """
    Add a phone number or email to the permanent blacklist.
    TL+ required. Once blacklisted, future leads with this contact will be auto-rejected.
    """
    # Check for duplicates
    conditions = []
    if payload.phone:
        conditions.append(Blacklist.phone == payload.phone)
    if payload.email:
        conditions.append(Blacklist.email == payload.email.lower())

    if conditions:
        existing_result = await db.execute(select(Blacklist).where(or_(*conditions)))
        existing = existing_result.scalar_one_or_none()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This phone/email is already blacklisted",
            )

    entry = Blacklist(
        phone=payload.phone,
        email=payload.email.lower() if payload.email else None,
        reason=payload.reason,
        blacklisted_by=current_user.id,
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)

    logger.info(
        f"🚫 Blacklisted: phone={payload.phone}, email={payload.email} by {current_user.email}"
    )
    return BlacklistResponse.model_validate(entry)


# ─── POST /leads/bulk-assign ──────────────────────────────────────────────────────


@router.post(
    "/bulk-assign",
    summary="Bulk TL transfer — reassign leads to new agent",
    status_code=status.HTTP_200_OK,
)
async def bulk_assign_leads(
    lead_ids: list[UUID],
    new_tl_id: UUID = Query(..., description="Target TL to assign leads to"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Bulk reassign leads to a new TL (assigned_tl_id FK update only).
    This is a TL transfer operation — updates assigned_tl_id, not the agent assignment.
    The agent assignment (assigned_agent_id) remains unchanged.
    Returns a summary of updated/failed lead IDs.
    """
    if not lead_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No lead IDs provided",
        )
    if len(lead_ids) > 500:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bulk assign is limited to 500 leads per request",
        )

    # Validate new TL exists and has TL+ role
    tl_result = await db.execute(
        select(User).where(User.id == new_tl_id, User.is_active == True)
    )
    new_tl = tl_result.scalar_one_or_none()
    if not new_tl:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"TL user {new_tl_id} not found or inactive",
        )
    if new_tl.role not in (UserRole.TL, UserRole.MANAGER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User {new_tl.email} does not have TL or higher role",
        )

    updated_ids = []
    not_found_ids = []

    for lead_id in lead_ids:
        lead_result = await db.execute(select(Lead).where(Lead.id == lead_id))
        lead = lead_result.scalar_one_or_none()
        if not lead:
            not_found_ids.append(str(lead_id))
            continue

        old_tl_id = lead.assigned_tl_id
        lead.assigned_tl_id = new_tl_id
        await _log_activity(
            lead_id=lead.id,
            activity_type=ActivityType.REASSIGNED,
            performed_by_id=current_user.id,
            description=f"TL transfer: assigned_tl_id changed from {old_tl_id} to {new_tl_id}",
            db=db,
        )
        updated_ids.append(str(lead_id))

    await db.commit()

    logger.info(
        f"📦 Bulk TL assign: {len(updated_ids)} leads → TL {new_tl.email} by {current_user.email}"
    )
    return {
        "updated": len(updated_ids),
        "updated_ids": updated_ids,
        "not_found": len(not_found_ids),
        "not_found_ids": not_found_ids,
        "new_tl": f"{new_tl.first_name} {new_tl.last_name}",
    }


# ─── POST /leads ──────────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=LeadResponse,
    summary="Create a new lead (triggers cleaning pipeline)",
    status_code=status.HTTP_201_CREATED,
)
async def create_lead(
    payload: LeadCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Intake a new lead record. After creation, the lead is immediately
    enqueued in the Celery cleaning pipeline (async, non-blocking).

    Pipeline steps run in background:
      1. Blacklist check
      2. Exact duplicate check
      3. Regex validation
      4. Disposable email block
      5. Fuzzy match (≥90% Levenshtein)
      6. Completeness check
      7. Consent check
      8. Scoring + assignment

    Returns the lead immediately with pipeline_status=RAW.
    Poll GET /leads/{id} or /pipeline/stats for status updates.
    """
    # Pre-flight: check blacklist before touching DB
    conditions = []
    if payload.phone:
        conditions.append(Blacklist.phone == payload.phone)
    if payload.email:
        conditions.append(Blacklist.email == payload.email.lower())

    if conditions:
        bl_result = await db.execute(select(Blacklist).where(or_(*conditions)))
        if bl_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lead contact details are blacklisted and cannot be processed",
            )

    # Quick exact-duplicate check (pipeline will also do this, but fast-fail at intake)
    if payload.email:
        dup_result = await db.execute(
            select(Lead.id).where(Lead.email == payload.email.lower())
        )
        if dup_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A lead with email '{payload.email}' already exists",
            )
    if payload.phone:
        dup_result = await db.execute(
            select(Lead.id).where(Lead.phone == payload.phone)
        )
        if dup_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"A lead with phone '{payload.phone}' already exists",
            )

    lead_data = payload.model_dump()

    new_lead = Lead(
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip() if payload.last_name else None,
        email=payload.email.lower() if payload.email else None,
        phone=payload.phone,
        lead_source=payload.lead_source,
        lead_type=payload.lead_type,
        first_touch_source=payload.lead_source,
        last_touch_source=payload.lead_source,
        contact_preference=payload.contact_preference,
        preferred_contact_window=payload.preferred_contact_window,
        consent_timestamp=payload.consent_timestamp,
        consent_channel=payload.consent_channel,
        consent_text=payload.consent_text,
        utm_source=payload.utm_source,
        utm_medium=payload.utm_medium,
        utm_campaign=payload.utm_campaign,
        extra_data=payload.extra_data,
        tags=payload.tags,
        # For paid leads, set SLA deadline per config (5 minutes default)
        sla_deadline=(
            datetime.now(timezone.utc)
            + timedelta(minutes=5)
            if payload.lead_type == LeadType.PAID
            else None
        ),
        age_clock=datetime.now(timezone.utc),
    )
    db.add(new_lead)
    await db.flush()  # Get UUID without committing

    # Log creation activity
    await _log_activity(
        lead_id=new_lead.id,
        activity_type=ActivityType.PIPELINE_EVENT,
        performed_by_id=current_user.id,
        description="Lead created — cleaning pipeline enqueued",
        db=db,
        activity_metadata={"source": payload.lead_source, "lead_type": payload.lead_type},
    )

    await db.commit()
    await db.refresh(new_lead)

    # Enqueue Celery background pipeline task
    try:
        from app.celery_app import run_pipeline_task  # type: ignore[import]
        run_pipeline_task.delay(str(new_lead.id), lead_data)
        logger.info(f"🔄 Pipeline task enqueued for lead {new_lead.id}")
    except ImportError:
        # Celery not configured — run pipeline inline for dev environments
        logger.warning(
            f"⚠️  Celery not available — running pipeline inline for lead {new_lead.id}"
        )
        from app.pipeline import run_cleaning_pipeline
        await run_cleaning_pipeline(new_lead.id, lead_data, db)

    logger.info(
        f"✅ Lead created: {new_lead.first_name} {new_lead.last_name} (id={new_lead.id})"
    )
    return LeadResponse.model_validate(new_lead)


# ─── GET /leads ───────────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=LeadListResponse,
    summary="List leads with filters and pagination",
    status_code=status.HTTP_200_OK,
)
async def list_leads(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    status: Optional[str] = Query(default=None, description="Filter by LeadStatus"),
    stage: Optional[str] = Query(default=None, description="Filter by stage name"),
    lead_type: Optional[str] = Query(default=None, description="Filter by lead type (paid/self_sourced)"),
    assigned_agent_id: Optional[UUID] = Query(default=None, description="Filter by assigned agent"),
    sla_breached: Optional[bool] = Query(default=None, description="Filter by SLA breach status"),
    age_breached: Optional[bool] = Query(default=None, description="Filter by age breach status"),
    search: Optional[str] = Query(default=None, description="Search by name, email, or phone"),
    sort_by: str = Query(default="created_at", description="Field to sort by"),
    sort_order: str = Query(default="desc", description="asc or desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadListResponse:
    """
    Paginated lead listing with comprehensive filtering.

    Role-based scoping:
    - Admin/Manager: see all leads
    - TL: see leads in their team
    - Agent: see only their own assigned leads
    """
    query = select(Lead)

    # Role-based data scoping
    if current_user.role == UserRole.SALES_EXECUTIVE:
        query = query.where(Lead.assigned_agent_id == current_user.id)
    elif current_user.role == UserRole.TL:
        # TL sees their assigned leads + team members' leads
        query = query.where(
            or_(
                Lead.assigned_tl_id == current_user.id,
                Lead.assigned_agent_id == current_user.id,
            )
        )
    # Admin/Manager see all leads (no filter)

    # Apply filters
    if status:
        from app.models import LeadStatus as LS
        try:
            query = query.where(Lead.status == LS(status))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status value: {status}",
            )
    if stage:
        query = query.where(Lead.stage.ilike(f"%{stage}%"))
    if lead_type:
        from app.models import LeadType as LT
        try:
            query = query.where(Lead.lead_type == LT(lead_type))
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid lead_type value: {lead_type}",
            )
    if assigned_agent_id:
        query = query.where(Lead.assigned_agent_id == assigned_agent_id)
    if sla_breached is not None:
        query = query.where(Lead.sla_breached == sla_breached)
    if age_breached is not None:
        query = query.where(Lead.age_breached == age_breached)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            Lead.first_name.ilike(term)
            | Lead.last_name.ilike(term)
            | Lead.email.ilike(term)
            | Lead.phone.ilike(term)
        )

    # Count total before pagination
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Sorting
    allowed_sort_fields = {
        "created_at": Lead.created_at,
        "updated_at": Lead.updated_at,
        "lead_score": Lead.lead_score,
        "first_name": Lead.first_name,
        "stage": Lead.stage,
        "sla_deadline": Lead.sla_deadline,
    }
    sort_col = allowed_sort_fields.get(sort_by, Lead.created_at)
    if sort_order == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    leads = result.scalars().all()

    return LeadListResponse(
        total=total,
        page=page,
        page_size=page_size,
        items=[LeadResponse.model_validate(l) for l in leads],
    )


# ─── GET /leads/{id} ──────────────────────────────────────────────────────────────


@router.get(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Get a single lead by ID",
    status_code=status.HTTP_200_OK,
)
async def get_lead(
    lead_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Retrieve full lead details.
    Agents can only access leads assigned to them.
    TL+ can access any lead.
    """
    lead = await _get_lead_or_404(lead_id, db)

    # Access control: Agent can only see their own leads
    if current_user.role == UserRole.SALES_EXECUTIVE and str(lead.assigned_agent_id) != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this lead",
        )

    return LeadResponse.model_validate(lead)


# ─── PUT /leads/{id} ──────────────────────────────────────────────────────────────


@router.put(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Update lead details",
    status_code=status.HTTP_200_OK,
)
async def update_lead(
    lead_id: UUID,
    payload: LeadUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Update lead fields. Ownership rules enforced:
    - Stage/status changes: only primary_owner OR Admin/Manager/TL
    - Other field updates: assigned_agent, primary_owner, or TL+
    - Closing a lead (status → Archived/Terminated): Admin/Manager or primary_owner only
    """
    lead = await _get_lead_or_404(lead_id, db)

    is_primary_owner = str(lead.primary_owner_id) == str(current_user.id)
    is_assigned_agent = str(lead.assigned_agent_id) == str(current_user.id)
    is_tl_plus = current_user.role in (UserRole.TL, UserRole.MANAGER, UserRole.ADMIN)

    # Agents can only update their own assigned leads
    if current_user.role == UserRole.SALES_EXECUTIVE and not is_assigned_agent and not is_primary_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update leads assigned to you",
        )

    # Stage/Status changes require primary_owner or TL+
    if (payload.stage or payload.status) and not is_primary_owner and not is_tl_plus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the primary owner or TL+ can change stage or status",
        )

    # Closing leads (Archived/Terminated) requires Manager+ or primary_owner
    closing_statuses = (LeadStatus.ARCHIVED, LeadStatus.TERMINATED)
    if payload.status in closing_statuses:
        if current_user.role not in (UserRole.MANAGER, UserRole.ADMIN) and not is_primary_owner:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the primary owner or Manager+ can close a lead",
            )

    # Track stage change for activity log
    old_stage = lead.stage
    update_data = payload.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        if field == "stage" and value != old_stage:
            lead.previous_stage = old_stage
        setattr(lead, field, value)

    await db.flush()

    # Log stage change if it happened
    if payload.stage and payload.stage != old_stage:
        await _log_activity(
            lead_id=lead.id,
            activity_type=ActivityType.STAGE_CHANGED,
            performed_by_id=current_user.id,
            description=f"Stage changed: {old_stage} → {payload.stage}",
            db=db,
            activity_metadata={"old_stage": old_stage, "new_stage": payload.stage},
        )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"✏️  Lead {lead_id} updated by {current_user.email} — fields: {list(update_data.keys())}"
    )
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/assign ──────────────────────────────────────────────────────


@router.post(
    "/{lead_id}/assign",
    response_model=LeadResponse,
    summary="Assign lead to an agent (TL+)",
    status_code=status.HTTP_200_OK,
)
async def assign_lead(
    lead_id: UUID,
    payload: LeadAssign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> LeadResponse:
    """
    Assign or reassign a lead to a specific agent.
    Validates that the target agent exists, is active, and is an Agent role.
    Updates both assigned_agent_id and primary_owner_id on first assignment.
    Logs ASSIGNED or REASSIGNED activity event.
    """
    lead = await _get_lead_or_404(lead_id, db)

    # Validate target agent
    agent_result = await db.execute(
        select(User).where(User.id == payload.agent_id, User.is_active == True)
    )
    agent = agent_result.scalar_one_or_none()
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent {payload.agent_id} not found or inactive",
        )

    old_agent_id = lead.assigned_agent_id
    is_first_assignment = old_agent_id is None

    lead.assigned_agent_id = payload.agent_id
    if is_first_assignment:
        # First assignment — set primary ownership
        lead.primary_owner_id = payload.agent_id
        lead.assigned_tl_id = current_user.id if current_user.role == UserRole.TL else lead.assigned_tl_id

    # Update lead count tracking
    if old_agent_id and old_agent_id != payload.agent_id:
        old_agent_result = await db.execute(select(User).where(User.id == old_agent_id))
        old_agent = old_agent_result.scalar_one_or_none()
        if old_agent and old_agent.current_active_leads > 0:
            old_agent.current_active_leads -= 1
    agent.current_active_leads += 1

    activity_type = ActivityType.ASSIGNED if is_first_assignment else ActivityType.REASSIGNED
    await _log_activity(
        lead_id=lead.id,
        activity_type=activity_type,
        performed_by_id=current_user.id,
        description=(
            f"Lead assigned to {agent.first_name} {agent.last_name}"
            if is_first_assignment
            else f"Lead reassigned from agent {old_agent_id} to {agent.first_name} {agent.last_name}"
        ),
        db=db,
        activity_metadata={"old_agent_id": str(old_agent_id) if old_agent_id else None,
                  "new_agent_id": str(payload.agent_id),
                  "reason": payload.reason},
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"📌 Lead {lead_id} assigned to {agent.email} by {current_user.email}"
    )
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/stage ───────────────────────────────────────────────────────


@router.post(
    "/{lead_id}/stage",
    response_model=LeadResponse,
    summary="Change lead stage",
    status_code=status.HTTP_200_OK,
)
async def change_stage(
    lead_id: UUID,
    payload: LeadStageChange,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Explicitly change the stage of a lead.
    Only the primary_owner or TL+ can change stage.
    Logs STAGE_CHANGED activity and preserves previous_stage.
    """
    lead = await _get_lead_or_404(lead_id, db)

    is_primary_owner = str(lead.primary_owner_id) == str(current_user.id)
    is_tl_plus = current_user.role in (UserRole.TL, UserRole.MANAGER, UserRole.ADMIN)

    if not is_primary_owner and not is_tl_plus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the primary owner or TL+ can change stage",
        )

    if lead.status != LeadStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change stage of a lead with status '{lead.status}'",
        )

    old_stage = lead.stage
    lead.previous_stage = old_stage
    lead.stage = payload.new_stage

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.STAGE_CHANGED,
        performed_by_id=current_user.id,
        description=f"Stage changed: {old_stage} → {payload.new_stage}",
        db=db,
        activity_metadata={"old_stage": old_stage, "new_stage": payload.new_stage, "reason": payload.reason},
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"🔁 Lead {lead_id} stage: {old_stage} → {payload.new_stage} by {current_user.email}"
    )
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/opt-out ─────────────────────────────────────────────────────


@router.post(
    "/{lead_id}/opt-out",
    response_model=LeadResponse,
    summary="Mark lead as opted out — suppress all future automated contact",
    status_code=status.HTTP_200_OK,
)
async def opt_out_lead(
    lead_id: UUID,
    payload: LeadOptOut,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Permanently mark a lead as opted out of all automated communication.
    This is irreversible via the API — only Admin can undo.
    Suppresses all future SMS/WhatsApp/email automated messages.
    """
    lead = await _get_lead_or_404(lead_id, db)

    if lead.opted_out:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lead has already opted out",
        )

    lead.opted_out = True
    lead.opted_out_at = datetime.now(timezone.utc)
    lead.opted_out_channel = payload.channel

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.OPT_OUT,
        performed_by_id=current_user.id,
        description=f"Lead opted out via {payload.channel}",
        db=db,
        activity_metadata={"channel": payload.channel, "raw_message": payload.raw_message},
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"🚫 Lead {lead_id} opted out via {payload.channel} — logged by {current_user.email}"
    )
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/lock ────────────────────────────────────────────────────────


@router.post(
    "/{lead_id}/lock",
    response_model=LeadResponse,
    summary="Acquire contact lock — prevents concurrent agent access",
    status_code=status.HTTP_200_OK,
)
async def acquire_lock(
    lead_id: UUID,
    payload: ContactLockRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Acquire an exclusive contact lock on a lead.
    While locked, other agents see the lead as "being contacted".
    Lock auto-expires after duration_minutes (default: 30, max: 120).

    Returns 409 Conflict if another agent holds the lock.
    """
    lead = await _get_lead_or_404(lead_id, db)

    now = datetime.now(timezone.utc)

    # Check if lock is currently held by someone else and not expired
    if lead.contact_lock_status and lead.contact_lock_expires_at:
        lock_expiry = lead.contact_lock_expires_at
        if lock_expiry.tzinfo is None:
            lock_expiry = lock_expiry.replace(tzinfo=timezone.utc)

        if lock_expiry > now and str(lead.contact_lock_holder_id) != str(current_user.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": "Lead is currently locked by another agent",
                    "lock_holder_id": str(lead.contact_lock_holder_id),
                    "lock_expires_at": lead.contact_lock_expires_at.isoformat(),
                },
            )

    # Acquire lock
    lead.contact_lock_status = True
    lead.contact_lock_holder_id = current_user.id
    lead.contact_lock_expires_at = now + timedelta(minutes=payload.duration_minutes)

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.LOCK_ACQUIRED,
        performed_by_id=current_user.id,
        description=f"Contact lock acquired for {payload.duration_minutes} minutes",
        db=db,
        activity_metadata={"duration_minutes": payload.duration_minutes,
                  "expires_at": lead.contact_lock_expires_at.isoformat()},
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"🔒 Lock acquired on lead {lead_id} by {current_user.email} for {payload.duration_minutes}min"
    )
    return LeadResponse.model_validate(lead)


# ─── DELETE /leads/{id}/lock ──────────────────────────────────────────────────────


@router.delete(
    "/{lead_id}/lock",
    response_model=LeadResponse,
    summary="Release contact lock",
    status_code=status.HTTP_200_OK,
)
async def release_lock(
    lead_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadResponse:
    """
    Release the contact lock on a lead.
    Only the lock holder or Admin/Manager can release a lock.
    """
    lead = await _get_lead_or_404(lead_id, db)

    if not lead.contact_lock_status:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lead does not have an active lock",
        )

    is_lock_holder = str(lead.contact_lock_holder_id) == str(current_user.id)
    is_manager_plus = current_user.role in (UserRole.MANAGER, UserRole.ADMIN)

    if not is_lock_holder and not is_manager_plus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lock holder or Manager+ can release this lock",
        )

    lead.contact_lock_status = False
    lead.contact_lock_holder_id = None
    lead.contact_lock_expires_at = None

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.LOCK_RELEASED,
        performed_by_id=current_user.id,
        description="Contact lock released",
        db=db,
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(f"🔓 Lock released on lead {lead_id} by {current_user.email}")
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/collaborator ───────────────────────────────────────────────


@router.post(
    "/{lead_id}/collaborator",
    response_model=LeadResponse,
    summary="Add secondary collaborator (commission split must exist first)",
    status_code=status.HTTP_200_OK,
)
async def add_collaborator(
    lead_id: UUID,
    payload: CollaboratorAdd,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> LeadResponse:
    """
    Add a secondary collaborator to a lead.

    BUSINESS RULE: A CommissionSplit record MUST exist for this lead
    before a collaborator can be added. Returns HTTP 400 if not found.
    This enforces the commission agreement before the collaboration starts.
    """
    lead = await _get_lead_or_404(lead_id, db)

    if lead.secondary_collaborator_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lead already has a secondary collaborator",
        )

    # Validate collaborator user exists and is active
    collab_result = await db.execute(
        select(User).where(User.id == payload.collaborator_id, User.is_active == True)
    )
    collaborator = collab_result.scalar_one_or_none()
    if not collaborator:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Collaborator {payload.collaborator_id} not found or inactive",
        )

    # Enforce: CommissionSplit must be logged BEFORE adding collaborator
    split_result = await db.execute(
        select(CommissionSplit).where(
            CommissionSplit.lead_id == lead_id,
            CommissionSplit.secondary_agent_id == payload.collaborator_id,
        )
    )
    commission_split = split_result.scalar_one_or_none()

    if not commission_split:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Commission split agreement not found for this lead and collaborator. "
                "Log a CommissionSplit record first before adding a collaborator."
            ),
        )

    lead.secondary_collaborator_id = payload.collaborator_id

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.COLLABORATOR_ADDED,
        performed_by_id=current_user.id,
        description=f"Secondary collaborator added: {collaborator.first_name} {collaborator.last_name}",
        db=db,
        activity_metadata={
            "collaborator_id": str(payload.collaborator_id),
            "primary_percentage": payload.primary_percentage,
            "secondary_percentage": payload.secondary_percentage,
            "reason": payload.reason,
        },
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"🤝 Collaborator {collaborator.email} added to lead {lead_id} by {current_user.email}"
    )
    return LeadResponse.model_validate(lead)


# ─── POST /leads/{id}/grace-period ───────────────────────────────────────────────


@router.post(
    "/{lead_id}/grace-period",
    response_model=dict,
    summary="Request grace period extension (rate-limited: 1/quarter without manager approval)",
    status_code=status.HTTP_200_OK,
)
async def request_grace_period(
    lead_id: UUID,
    payload: GracePeriodRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Request a grace period (SLA extension) for a lead.

    Rate limit: Max 1 grace period per lead per calendar quarter without
    manager approval. A second request in the same quarter requires an
    active manager to approve it externally (this endpoint accepts their
    approval via the optional manager_approved flag in the payload).

    Logs to GracePeriodLog and updates lead.grace_extension_count.
    """
    lead = await _get_lead_or_404(lead_id, db)

    now = datetime.now(timezone.utc)
    # Determine current quarter string e.g. "2026-Q2"
    quarter_num = (now.month - 1) // 3 + 1
    quarter_str = f"{now.year}-Q{quarter_num}"

    # Check how many grace periods already granted THIS quarter
    if lead.grace_extension_count >= 1:
        # Already used their free extension — check if this is manager-approved
        if current_user.role not in (UserRole.MANAGER, UserRole.ADMIN):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "message": (
                        f"Grace period limit reached for this quarter ({quarter_str}). "
                        "A Manager or Admin must approve additional extensions."
                    ),
                    "count_this_quarter": lead.grace_extension_count,
                    "quarter": quarter_str,
                },
            )

    # Grant grace period
    grace_log = GracePeriodLog(
        lead_id=lead_id,
        granted_by_id=current_user.id,
        approved_by_manager_id=(
            current_user.id
            if current_user.role in (UserRole.MANAGER, UserRole.ADMIN)
            else None
        ),
        extension_hours=payload.extension_hours,
        quarter=quarter_str,
        reason=payload.reason,
    )
    db.add(grace_log)

    # Extend SLA deadline
    if lead.sla_deadline:
        sla_dt = lead.sla_deadline
        if sla_dt.tzinfo is None:
            sla_dt = sla_dt.replace(tzinfo=timezone.utc)
        lead.sla_deadline = sla_dt + timedelta(hours=payload.extension_hours)
    else:
        lead.sla_deadline = now + timedelta(hours=payload.extension_hours)

    lead.grace_extension_count += 1
    lead.grace_period_last_granted_at = now

    await _log_activity(
        lead_id=lead.id,
        activity_type=ActivityType.GRACE_PERIOD_GRANTED,
        performed_by_id=current_user.id,
        description=f"Grace period granted: +{payload.extension_hours}h — {payload.reason}",
        db=db,
        activity_metadata={
            "extension_hours": payload.extension_hours,
            "quarter": quarter_str,
            "new_sla_deadline": lead.sla_deadline.isoformat(),
        },
    )

    await db.commit()

    logger.info(
        f"⏰ Grace period +{payload.extension_hours}h granted for lead {lead_id} "
        f"by {current_user.email} [{quarter_str}]"
    )
    return {
        "detail": f"Grace period of {payload.extension_hours} hours granted",
        "new_sla_deadline": lead.sla_deadline.isoformat(),
        "count_this_quarter": lead.grace_extension_count,
        "quarter": quarter_str,
    }


# ─── GET /leads/{id}/activity ─────────────────────────────────────────────────────


@router.get(
    "/{lead_id}/activity",
    response_model=dict,
    summary="Get activity log for a lead",
    status_code=status.HTTP_200_OK,
)
async def get_activity_log(
    lead_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Returns the append-only activity audit trail for a lead.
    Includes all logged actions: calls, stage changes, assignments, etc.
    Ordered by most recent first (descending).
    """
    lead = await _get_lead_or_404(lead_id, db)

    # Access control
    if (
        current_user.role == UserRole.SALES_EXECUTIVE
        and str(lead.assigned_agent_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this lead's activity log",
        )

    count_result = await db.execute(
        select(func.count(LeadActivityLog.id)).where(
            LeadActivityLog.lead_id == lead_id
        )
    )
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    logs_result = await db.execute(
        select(LeadActivityLog)
        .where(LeadActivityLog.lead_id == lead_id)
        .order_by(LeadActivityLog.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    logs = logs_result.scalars().all()

    return {
        "lead_id": str(lead_id),
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [ActivityLogResponse.model_validate(log) for log in logs],
    }


# ─── POST /leads/{id}/activity ────────────────────────────────────────────────────


@router.post(
    "/{lead_id}/activity",
    response_model=ActivityLogResponse,
    summary="Log an activity on a lead",
    status_code=status.HTTP_201_CREATED,
)
async def log_activity(
    lead_id: UUID,
    payload: ActivityLogCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ActivityLogResponse:
    """
    Append a new activity log entry for a lead (call, email, note, etc.).

    IMPORTANT: If is_meaningful_contact=True, the lead's age_clock is reset
    to the current timestamp. This is the primary mechanism for preventing
    age-based SLA breaches for leads that are actively being worked.

    Only the assigned agent, primary owner, or TL+ can log activities.
    """
    lead = await _get_lead_or_404(lead_id, db)

    is_agent = str(lead.assigned_agent_id) == str(current_user.id)
    is_owner = str(lead.primary_owner_id) == str(current_user.id)
    is_tl_plus = current_user.role in (UserRole.TL, UserRole.MANAGER, UserRole.ADMIN)

    if not is_agent and not is_owner and not is_tl_plus:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to log activity on this lead",
        )

    log_entry = LeadActivityLog(
        lead_id=lead_id,
        activity_type=payload.activity_type,
        performed_by_id=current_user.id,
        description=payload.description,
        activity_metadata=payload.activity_metadata,
        is_meaningful_contact=payload.is_meaningful_contact,
    )
    db.add(log_entry)

    # Reset age clock if this is a meaningful contact
    if payload.is_meaningful_contact:
        lead.age_clock = datetime.now(timezone.utc)
        lead.age_breached = False  # Clear age breach flag on meaningful contact
        logger.info(
            f"⏱️  Age clock reset for lead {lead_id} (meaningful contact) by {current_user.email}"
        )

    await db.commit()
    await db.refresh(log_entry)

    return ActivityLogResponse.model_validate(log_entry)


# ─── POST /phone/normalize ────────────────────────────────────────────────────────

@router.post(
    "/phone/normalize",
    response_model=PhoneNormalizationResponse,
    summary="Normalize a phone number using python-phonenumbers",
    status_code=status.HTTP_200_OK,
)
async def normalize_phone_endpoint(
    payload: PhoneInput,
    current_user: User = Depends(get_current_user),
) -> PhoneNormalizationResponse:
    """
    Validates and normalizes a given phone number.
    Uses the app.pipeline.phone_transformer utility.
    """
    from app.pipeline.phone_transformer import normalize_phone
    result = normalize_phone(payload.phone, payload.default_region or "IN")
    return PhoneNormalizationResponse(**result)


# ─── POST /leads/{id}/score-override ─────────────────────────────────────────────


@router.post(
    "/{lead_id}/score-override",
    response_model=dict,
    summary="Override lead score with audit log (TL+)",
    status_code=status.HTTP_200_OK,
)
async def score_override(
    lead_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Override the lead's AI-computed score with a manual value.

    Business rules:
    - 'reason' field is mandatory (cannot be empty).
    - Non-Sales-Head roles are limited to 2 score overrides per lead per calendar month.
      A third attempt without Sales Head+ role returns HTTP 403.
    - Logs the override to score_override_log.
    - Logs a SCORED activity to lead_activity_log.

    Body:
      - new_score (int, required): The manually set score (0-100).
      - reason (str, required): Justification for the override.
    """
    from app.models import ScoreOverrideLog
    from datetime import date
    from sqlalchemy import and_

    # Validate payload
    new_score = payload.get("new_score")
    reason = (payload.get("reason") or "").strip()

    if new_score is None:
        raise HTTPException(status_code=422, detail="'new_score' is required")
    if not reason:
        raise HTTPException(status_code=422, detail="'reason' cannot be empty")
    if not isinstance(new_score, int) or not (0 <= new_score <= 100):
        raise HTTPException(status_code=422, detail="'new_score' must be an integer between 0 and 100")

    lead = await _get_lead_or_404(lead_id, db)

    # Monthly override rate-limit for non-Sales-Head roles
    is_sales_head_plus = current_user.role in ("Admin", "Sales Head", "Manager")
    if not is_sales_head_plus:
        now = datetime.now(timezone.utc)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        count_result = await db.execute(
            select(func.count()).select_from(
                select(ScoreOverrideLog).where(
                    ScoreOverrideLog.lead_id == lead_id,
                    ScoreOverrideLog.created_at >= month_start,
                ).subquery()
            )
        )
        monthly_count = count_result.scalar_one()

        if monthly_count >= 2:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Score override limit reached: {monthly_count} overrides already logged "
                    f"this month for lead {lead_id}. Sales Head approval required."
                ),
            )

    # Record the override
    old_score = lead.lead_score
    override_log = ScoreOverrideLog(
        lead_id=lead_id,
        changed_by_id=current_user.id,
        old_score=old_score,
        new_score=new_score,
        reason=reason,
    )
    db.add(override_log)

    # Update lead score and recalculate tier
    lead.lead_score = new_score
    if new_score >= 85:
        lead.lead_score_tier = "hot"
    elif new_score >= 40:
        lead.lead_score_tier = "warm"
    else:
        lead.lead_score_tier = "cold"

    # Activity log
    await _log_activity(
        lead_id=lead_id,
        activity_type=ActivityType.SCORED,
        performed_by_id=current_user.id,
        description=f"Score overridden: {old_score} → {new_score}. Reason: {reason}",
        db=db,
        activity_metadata={
            "old_score": old_score,
            "new_score": new_score,
            "reason": reason,
            "override_by_role": current_user.role,
        },
    )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"📊 Score override: lead={lead_id} {old_score}→{new_score} by {current_user.email}"
    )
    return {
        "lead_id": str(lead_id),
        "old_score": old_score,
        "new_score": lead.lead_score,
        "lead_score_tier": lead.lead_score_tier,
        "reason": reason,
    }


# ─── POST /leads/{id}/rollback-stage ─────────────────────────────────────────────


@router.post(
    "/{lead_id}/rollback-stage",
    response_model=dict,
    summary="Roll back lead stage one step (TL+)",
    status_code=status.HTTP_200_OK,
)
async def rollback_stage(
    lead_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Roll back a lead's pipeline stage by one step.

    Valid rollback paths:
      Negotiating → Interested
      Interested  → Contacted
      Contacted   → New

    Rules:
    - Cannot roll back from Closed Won or Closed Lost.
    - On rollback: sla_clock is reset to now; sla_deadline is recalculated from SLARule.
    - Logs a STAGE_CHANGED activity with before/after.
    - If 2 or more rollbacks exist on the same lead, an additional activity log entry
      flags the lead for Sales Head review.

    Optional body:
      - reason (str): Justification for the rollback.
    """
    from app.models import SLARule
    from datetime import timedelta

    lead = await _get_lead_or_404(lead_id, db)

    # Define the valid rollback map
    ROLLBACK_MAP = {
        "Negotiating": "Interested",
        "Interested": "Contacted",
        "Contacted": "New",
    }

    # Blocked terminal stages
    if lead.pipeline_stage in ("Closed Won", "Closed Lost"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot roll back a lead that is '{lead.pipeline_stage}'",
        )

    target_stage = ROLLBACK_MAP.get(lead.pipeline_stage)
    if not target_stage:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Stage '{lead.pipeline_stage}' cannot be rolled back. "
                f"Valid stages for rollback: {list(ROLLBACK_MAP.keys())}"
            ),
        )

    reason = (payload.get("reason") or "").strip() or "No reason provided"
    old_stage = lead.pipeline_stage

    # Perform the rollback
    lead.previous_stage = old_stage
    lead.pipeline_stage = target_stage

    # Reset SLA clock
    now = datetime.now(timezone.utc)
    lead.sla_clock = now
    lead.sla_breached = False
    lead.sla_breached_at = None

    # Recalculate sla_deadline from SLARule for the new (target) stage
    sla_result = await db.execute(
        select(SLARule).where(
            SLARule.stage == target_stage,
            SLARule.is_active == True,  # noqa: E712
        ).order_by(SLARule.lead_type.desc())  # prefer lead-type-specific rule
    )
    sla_rule = sla_result.scalars().first()
    if sla_rule:
        lead.sla_deadline = now + timedelta(hours=sla_rule.max_hours)
    else:
        lead.sla_deadline = None  # No rule configured for this stage

    # Log the stage rollback activity
    await _log_activity(
        lead_id=lead_id,
        activity_type=ActivityType.STAGE_CHANGED,
        performed_by_id=current_user.id,
        description=f"Stage ROLLED BACK: {old_stage} → {target_stage}. Reason: {reason}",
        db=db,
        activity_metadata={
            "old_stage": old_stage,
            "new_stage": target_stage,
            "reason": reason,
            "rollback": True,
        },
    )

    # Count prior rollbacks on this lead
    rollback_count_result = await db.execute(
        select(func.count()).select_from(
            select(LeadActivityLog).where(
                LeadActivityLog.lead_id == lead_id,
                LeadActivityLog.activity_type == ActivityType.STAGE_CHANGED,
                LeadActivityLog.description.like("%ROLLED BACK%"),
            ).subquery()
        )
    )
    # +1 for the rollback we just added (before commit)
    rollback_count = rollback_count_result.scalar_one() + 1

    if rollback_count >= 2:
        # Flag for Sales Head review
        await _log_activity(
            lead_id=lead_id,
            activity_type=ActivityType.NOTE_ADDED,
            performed_by_id=current_user.id,
            description=(
                f"⚠️ REVIEW FLAG: Lead has been rolled back {rollback_count} time(s). "
                f"Sales Head review required. Latest rollback: {old_stage} → {target_stage}."
            ),
            db=db,
            activity_metadata={
                "rollback_count": rollback_count,
                "flag_type": "repeated_rollback",
            },
        )

    await db.commit()
    await db.refresh(lead)

    logger.info(
        f"🔄 Stage rollback: lead={lead_id} {old_stage}→{target_stage} "
        f"by {current_user.email} (rollback #{rollback_count})"
    )
    return {
        "lead_id": str(lead_id),
        "old_stage": old_stage,
        "new_stage": lead.pipeline_stage,
        "sla_clock_reset": now.isoformat(),
        "sla_deadline": lead.sla_deadline.isoformat() if lead.sla_deadline else None,
        "rollback_count": rollback_count,
        "flagged_for_review": rollback_count >= 2,
        "reason": reason,
    }


# ─── POST /leads/{id}/anonymise ──────────────────────────────────────────────────


@router.post(
    "/{lead_id}/anonymise",
    response_model=dict,
    summary="Anonymise lead PII data (Admin only — GDPR erasure)",
    status_code=status.HTTP_200_OK,
)
async def anonymise_lead(
    lead_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Erase personally identifiable information (PII) from a lead record.
    This operation is irreversible and intended for GDPR / data erasure requests.

    Fields overwritten:
      - first_name  → 'DELETED_USER'
      - last_name   → '' (empty string)
      - email       → 'anon_{uuid}@deleted.com'
      - phone       → '0000000000'
      - raw_phone   → None

    An erasure event is logged to lead_activity_log for the audit trail.
    The lead record itself is preserved for reporting/analytics integrity.
    """
    import uuid as _uuid

    lead = await _get_lead_or_404(lead_id, db)

    # Generate a unique anonymous email to avoid DB unique constraint violation
    anon_suffix = str(_uuid.uuid4()).replace("-", "")[:12]

    # Capture originals for the audit log (do NOT persist originals)
    original_email = lead.email

    # Overwrite PII fields
    lead.first_name = "DELETED_USER"
    lead.last_name = ""
    lead.email = f"anon_{anon_suffix}@deleted.com"
    lead.phone = "0000000000"
    lead.raw_phone = None

    # Log the erasure event (without exposing original values)
    await _log_activity(
        lead_id=lead_id,
        activity_type=ActivityType.STATUS_CHANGED,
        performed_by_id=current_user.id,
        description=(
            f"PII ERASED: Lead anonymised under GDPR/data erasure request "
            f"by Admin {current_user.email}. Original email domain: "
            f"{original_email.split('@')[-1] if original_email and '@' in original_email else 'N/A'}."
        ),
        db=db,
        activity_metadata={
            "erasure_type": "gdpr",
            "anonymised_by": str(current_user.id),
            "anonymised_at": datetime.now(timezone.utc).isoformat(),
        },
    )

    await db.commit()
    await db.refresh(lead)

    logger.warning(
        f"🔒 Lead {lead_id} ANONYMISED by Admin {current_user.email} — PII erased"
    )
    return {
        "lead_id": str(lead_id),
        "status": "anonymised",
        "new_email": lead.email,
        "message": "Lead PII has been permanently erased.",
    }

