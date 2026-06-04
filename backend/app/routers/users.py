"""
Users Router — /api/v1/users/

Endpoints:
  GET    /users              — List all users (Admin/Manager only, paginated)
  POST   /users              — Create new user (Admin only)
  GET    /users/{id}         — Get single user
  PUT    /users/{id}         — Update user (Admin only)
  DELETE /users/{id}         — Deactivate user (blocks if active leads exist)
  POST   /users/{id}/deactivate — Explicit deactivation endpoint
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    get_current_user,
    get_password_hash,
    require_sales_head_plus,
)
from app.database import get_db
from app.models import Lead, LeadStatus, User, UserRole
from app.schemas import UserCreate, UserResponse, UserUpdate

router = APIRouter()


# ─── GET /users ───────────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=dict,
    summary="List all users (Admin/Manager only)",
    status_code=status.HTTP_200_OK,
)
async def list_users(
    page: int = Query(default=1, ge=1, description="Page number"),
    page_size: int = Query(default=25, ge=1, le=200, description="Results per page"),
    role: UserRole | None = Query(default=None, description="Filter by role"),
    is_active: bool | None = Query(default=None, description="Filter by active status"),
    search: str | None = Query(default=None, description="Search by name or email"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Returns a paginated list of users.
    Admin and Manager roles can see all users.
    Supports filtering by role, active status, and name/email search.
    """
    query = select(User)

    # Apply filters
    if role is not None:
        query = query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active == is_active)
    if search:
        search_term = f"%{search.strip()}%"
        query = query.where(
            (User.first_name.ilike(search_term))
            | (User.last_name.ilike(search_term))
            | (User.email.ilike(search_term))
        )

    # Count total results before pagination
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Apply pagination
    offset = (page - 1) * page_size
    query = query.order_by(User.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    users = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [UserResponse.model_validate(u) for u in users],
    }


# ─── POST /users ──────────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=UserResponse,
    summary="Create a new user (Admin only)",
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> UserResponse:
    """
    Create a new system user. Admin-only operation.
    Validates email uniqueness at app level (DB constraint as safety net).
    Password is hashed before storage — never stored in plaintext.
    """
    # Check for existing email
    existing = await db.execute(
        select(User).where(User.email == payload.email.lower().strip())
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A user with email '{payload.email}' already exists",
        )

    # Validate team exists if provided
    if payload.team_id:
        from app.models import Team
        team_result = await db.execute(
            select(Team).where(Team.id == payload.team_id, Team.is_active == True)
        )
        if not team_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Team {payload.team_id} not found or inactive",
            )

    new_user = User(
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone,
        hashed_password=get_password_hash(payload.password),
        role=payload.role,
        team_id=payload.team_id,
        max_active_leads_cap=payload.max_active_leads_cap,
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    logger.info(
        f"✅ User created: {new_user.email} [{new_user.role}] by {current_user.email}"
    )
    return UserResponse.model_validate(new_user)


# ─── GET /users/{id} ──────────────────────────────────────────────────────────────


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get a single user by ID",
    status_code=status.HTTP_200_OK,
)
async def get_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserResponse:
    """
    Retrieve a user's profile by their UUID.
    Any authenticated user can view user profiles (for assignment purposes).
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    return UserResponse.model_validate(user)


# ─── PUT /users/{id} ──────────────────────────────────────────────────────────────


@router.put(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update a user (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> UserResponse:
    """
    Update user details. Admin-only.
    Partial updates supported — only provided fields are changed.
    Cannot update own role/active status to prevent accidental lockout.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    # Prevent admin from accidentally deactivating their own account
    if str(user.id) == str(current_user.id) and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    # Validate new team if being changed
    if payload.team_id is not None:
        from app.models import Team
        team_result = await db.execute(
            select(Team).where(Team.id == payload.team_id, Team.is_active == True)
        )
        if not team_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Team {payload.team_id} not found or inactive",
            )

    # Apply partial update
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)

    logger.info(
        f"✏️  User updated: {user.email} by {current_user.email} — fields: {list(update_data.keys())}"
    )
    return UserResponse.model_validate(user)


# ─── DELETE /users/{id} ───────────────────────────────────────────────────────────


@router.delete(
    "/{user_id}",
    summary="Delete/deactivate a user (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def delete_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Deactivate a user (soft-delete — never hard DELETE from DB).

    Business rule: Cannot deactivate if the user has active leads assigned.
    Returns HTTP 400 with a list of active lead IDs if blocked.
    The user must first have their leads reassigned before deactivation.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    if str(user.id) == str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    # Check for active leads assigned to this user
    active_leads_result = await db.execute(
        select(Lead.id).where(
            Lead.assigned_agent_id == user_id,
            Lead.status == LeadStatus.ACTIVE,
        )
    )
    active_lead_ids = [str(lid) for lid in active_leads_result.scalars().all()]

    if active_lead_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"Cannot deactivate user — {len(active_lead_ids)} active lead(s) are assigned. Reassign leads first.",
                "active_lead_ids": active_lead_ids[:20],  # Return first 20 for display
                "total_active_leads": len(active_lead_ids),
            },
        )

    user.is_active = False
    await db.commit()

    logger.info(
        f"🗑️  User deactivated: {user.email} by {current_user.email}"
    )
    return {"detail": f"User {user.email} has been deactivated"}


# ─── POST /users/{id}/deactivate ─────────────────────────────────────────────────


@router.post(
    "/{user_id}/deactivate",
    summary="Explicitly deactivate a user (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Explicit deactivation endpoint — same semantics as DELETE but more RESTful
    for clients that prefer action-based endpoints.
    Blocks if active leads are assigned (same rule as DELETE).
    """
    # Delegate to the same logic via a direct call
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    if str(user.id) == str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    if not user.is_active:
        return {"detail": f"User {user.email} is already inactive"}

    # Check active leads
    active_leads_result = await db.execute(
        select(Lead.id).where(
            Lead.assigned_agent_id == user_id,
            Lead.status == LeadStatus.ACTIVE,
        )
    )
    active_lead_ids = [str(lid) for lid in active_leads_result.scalars().all()]

    if active_lead_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message": f"Cannot deactivate user — {len(active_lead_ids)} active lead(s) are assigned. Reassign leads first.",
                "active_lead_ids": active_lead_ids[:20],
                "total_active_leads": len(active_lead_ids),
            },
        )

    user.is_active = False
    await db.commit()

    logger.info(
        f"🔒 User explicitly deactivated: {user.email} by {current_user.email}"
    )
    return {"detail": f"User {user.email} has been deactivated successfully"}


# ─── GET /users/{id}/performance ─────────────────────────────────────────────────


@router.get(
    "/{user_id}/performance",
    response_model=dict,
    summary="Get performance scores for an agent (agent sees own, TL sees team)",
    status_code=status.HTTP_200_OK,
)
async def get_agent_performance(
    user_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=52, description="Weeks of history (max 52)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Return AgentPerformanceScore rows (one per week) for the given agent.

    Access rules:
    - An agent can only view their own performance data.
    - A TL can view performance data for agents in their team.
    - Sales Head / Admin can view any agent's performance.
    """
    from app.models import AgentPerformanceScore

    # Resolve target user
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # Access control
    if current_user.role == "Sales Executive":
        # Agents can only see their own performance
        if str(current_user.id) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own performance data",
            )
    elif current_user.role == "TL":
        # TL can see their own + direct team members
        if str(current_user.id) != str(user_id):
            if str(target_user.team_id) != str(current_user.team_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only view performance data for agents in your team",
                )
    # Admin / Sales Head / Manager can see all

    query = (
        select(AgentPerformanceScore)
        .where(AgentPerformanceScore.agent_id == user_id)
        .order_by(AgentPerformanceScore.week_start.desc())
    )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    rows_result = await db.execute(query.offset(offset).limit(page_size))
    scores = rows_result.scalars().all()

    return {
        "agent_id": str(user_id),
        "agent_name": f"{target_user.first_name} {target_user.last_name}",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(s.id),
                "week_start": s.week_start.isoformat() if s.week_start else None,
                "contact_rate": s.contact_rate,
                "conversion_rate": s.conversion_rate,
                "avg_time_to_first_contact_mins": s.avg_time_to_first_contact_mins,
                "sla_breach_count": s.sla_breach_count,
                "followup_compliance_pct": s.followup_compliance_pct,
                "composite_score": s.composite_score,
                "routing_weight": s.routing_weight,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in scores
        ],
    }


# ─── POST /users/{id}/leave ───────────────────────────────────────────────────────


@router.post(
    "/{user_id}/leave",
    response_model=dict,
    summary="Log a leave period for an agent (Manager+)",
    status_code=status.HTTP_201_CREATED,
)
async def log_agent_leave(
    user_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Create a LeaveCalendar entry for an agent.
    Manager/Sales Head/Admin only.

    Required body:
      - leave_start (ISO datetime): Start of leave period
      - leave_end (ISO datetime): End of leave period

    Optional:
      - is_retroactive (bool, default=False): Whether this is a retroactive entry
      - is_approved (bool, default=False): Pre-approve the leave
    """
    from app.models import LeaveCalendar
    from datetime import datetime

    # Validate target user exists
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # Parse dates
    start_raw = payload.get("leave_start")
    end_raw = payload.get("leave_end")

    if not start_raw:
        raise HTTPException(status_code=422, detail="'leave_start' is required")
    if not end_raw:
        raise HTTPException(status_code=422, detail="'leave_end' is required")

    try:
        leave_start = datetime.fromisoformat(str(start_raw))
        leave_end = datetime.fromisoformat(str(end_raw))
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Invalid date format. Use ISO 8601 (e.g. 2026-06-15T09:00:00+05:30)",
        )

    if leave_end <= leave_start:
        raise HTTPException(
            status_code=422,
            detail="'leave_end' must be after 'leave_start'",
        )

    is_retroactive = bool(payload.get("is_retroactive", False))
    is_approved = bool(payload.get("is_approved", False))

    leave = LeaveCalendar(
        agent_id=user_id,
        leave_start=leave_start,
        leave_end=leave_end,
        approved_by_id=current_user.id if is_approved else None,
        is_approved=is_approved,
        is_retroactive=is_retroactive,
    )
    db.add(leave)
    await db.commit()
    await db.refresh(leave)

    logger.info(
        f"📅 Leave logged for user {user_id} ({leave_start.date()} → {leave_end.date()}) "
        f"by {current_user.email}"
    )
    return {
        "id": str(leave.id),
        "agent_id": str(leave.agent_id),
        "leave_start": leave.leave_start.isoformat(),
        "leave_end": leave.leave_end.isoformat(),
        "is_approved": leave.is_approved,
        "is_retroactive": leave.is_retroactive,
        "approved_by_id": str(leave.approved_by_id) if leave.approved_by_id else None,
        "created_at": leave.created_at.isoformat() if leave.created_at else None,
    }


# ─── GET /users/{id}/leave ────────────────────────────────────────────────────────


@router.get(
    "/{user_id}/leave",
    response_model=dict,
    summary="Get leave calendar for an agent",
    status_code=status.HTTP_200_OK,
)
async def get_agent_leave(
    user_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Retrieve the leave calendar for a given agent.

    Access rules:
    - Agents can view their own leave records.
    - TL can view leaves for agents in their team.
    - Sales Head / Admin can view any agent's leaves.
    """
    from app.models import LeaveCalendar

    # Validate target user
    result = await db.execute(select(User).where(User.id == user_id))
    target_user = result.scalar_one_or_none()
    if not target_user:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")

    # Access control
    if current_user.role == "Sales Executive":
        if str(current_user.id) != str(user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own leave records",
            )
    elif current_user.role == "TL":
        if str(current_user.id) != str(user_id):
            if str(target_user.team_id) != str(current_user.team_id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You can only view leave records for agents in your team",
                )
    # Admin / Sales Head / Manager see all

    query = (
        select(LeaveCalendar)
        .where(LeaveCalendar.agent_id == user_id)
        .order_by(LeaveCalendar.leave_start.desc())
    )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    rows_result = await db.execute(query.offset(offset).limit(page_size))
    leaves = rows_result.scalars().all()

    return {
        "agent_id": str(user_id),
        "agent_name": f"{target_user.first_name} {target_user.last_name}",
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(lv.id),
                "leave_start": lv.leave_start.isoformat(),
                "leave_end": lv.leave_end.isoformat(),
                "is_approved": lv.is_approved,
                "is_retroactive": lv.is_retroactive,
                "approved_by_id": str(lv.approved_by_id) if lv.approved_by_id else None,
                "created_at": lv.created_at.isoformat() if lv.created_at else None,
            }
            for lv in leaves
        ],
    }

