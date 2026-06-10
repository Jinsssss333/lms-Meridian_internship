"""
Teams Router — /api/v1/teams/

Endpoints:
  GET  /teams           — List all teams (authenticated)
  POST /teams           — Create team (Admin only)
  GET  /teams/{id}      — Get team detail
  PUT  /teams/{id}      — Update team (Admin/Manager)
  GET  /teams/{id}/members — List team members
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_sales_head_plus
from app.database import get_db
from app.models import Team, User
from app.schemas import TeamCreate, TeamResponse, TeamUpdate, UserResponse

router = APIRouter()


# ─── GET /teams ───────────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=dict,
    summary="List all teams",
    status_code=status.HTTP_200_OK,
)
async def list_teams(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    is_active: bool | None = Query(default=None, description="Filter by active status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Returns all teams with member counts.
    Available to all authenticated users (needed for agent assignment dropdowns).
    """
    query = select(Team)
    # Currently Team model has no status or is_active field defined.
    # If is_active is requested, we will ignore it or you can add a status field later.

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    query = query.order_by(Team.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    teams = result.scalars().all()

    # Fetch member counts per team in a single query
    member_counts_result = await db.execute(
        select(User.team_id, func.count(User.id).label("cnt"))
        .where(User.status == "Active")
        .group_by(User.team_id)
    )
    member_counts = {row.team_id: row.cnt for row in member_counts_result.all()}

    items = []
    for t in teams:
        t_resp = TeamResponse.model_validate(t)
        t_resp.member_count = member_counts.get(t.id, 0)
        items.append(t_resp)

    return {"total": total, "page": page, "page_size": page_size, "items": items}


# ─── POST /teams ──────────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=TeamResponse,
    summary="Create a new team (Admin only)",
    status_code=status.HTTP_201_CREATED,
)
async def create_team(
    payload: TeamCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> TeamResponse:
    """
    Create a new team. Admin-only.
    If tl_id is provided, verifies the user exists and has TL or higher role.
    """
    # Check for duplicate team name
    existing = await db.execute(
        select(Team).where(Team.name == payload.name.strip())
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A team named '{payload.name}' already exists",
        )

    # Validate TL user if provided
    if payload.tl_id:
        tl_result = await db.execute(
            select(User).where(User.id == payload.tl_id, User.status == "Active")
        )
        tl_user = tl_result.scalar_one_or_none()
        if not tl_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"TL user {payload.tl_id} not found or inactive",
            )
        from app.models import UserRoleEnum
        if tl_user.role not in (UserRoleEnum.TEAM_LEAD.value, UserRoleEnum.MANAGER.value, UserRoleEnum.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {tl_user.email} does not have TL or higher role",
            )

    new_team = Team(
        name=payload.name.strip(),
        manager_id=payload.tl_id,
    )
    db.add(new_team)
    await db.commit()
    await db.refresh(new_team)

    logger.info(
        f"✅ Team created: '{new_team.name}' (id={new_team.id}) by {current_user.email}"
    )
    resp = TeamResponse.model_validate(new_team)
    resp.member_count = 0
    return resp


# ─── GET /teams/{id} ──────────────────────────────────────────────────────────────


@router.get(
    "/{team_id}",
    response_model=TeamResponse,
    summary="Get a single team by ID",
    status_code=status.HTTP_200_OK,
)
async def get_team(
    team_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TeamResponse:
    """Retrieve a team's details including member count."""
    result = await db.execute(select(Team).where(Team.id == team_id))
    team = result.scalar_one_or_none()

    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Team {team_id} not found",
        )

    member_count_result = await db.execute(
        select(func.count(User.id)).where(
            User.team_id == team_id, User.status == "Active"
        )
    )
    member_count = member_count_result.scalar_one()

    resp = TeamResponse.model_validate(team)
    resp.member_count = member_count
    return resp


# ─── PUT /teams/{id} ──────────────────────────────────────────────────────────────


@router.put(
    "/{team_id}",
    response_model=TeamResponse,
    summary="Update a team (Admin/Manager)",
    status_code=status.HTTP_200_OK,
)
async def update_team(
    team_id: UUID,
    payload: TeamUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> TeamResponse:
    """
    Update team details. Admin and Manager roles can update teams.
    Partial updates supported.
    """
    result = await db.execute(select(Team).where(Team.id == team_id))
    team = result.scalar_one_or_none()

    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Team {team_id} not found",
        )

    # Validate new TL if being changed
    if payload.tl_id is not None:
        tl_result = await db.execute(
            select(User).where(User.id == payload.tl_id, User.status == "Active")
        )
        tl_user = tl_result.scalar_one_or_none()
        if not tl_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"TL user {payload.tl_id} not found or inactive",
            )
        from app.models import UserRoleEnum
        if tl_user.role not in (UserRoleEnum.TEAM_LEAD.value, UserRoleEnum.MANAGER.value, UserRoleEnum.ADMIN.value):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User {tl_user.email} does not have TL or higher role",
            )

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(team, field, value)

    await db.commit()
    await db.refresh(team)

    logger.info(
        f"✏️  Team updated: '{team.name}' by {current_user.email} — fields: {list(update_data.keys())}"
    )

    member_count_result = await db.execute(
        select(func.count(User.id)).where(
            User.team_id == team_id, User.status == "Active"
        )
    )
    member_count = member_count_result.scalar_one()
    resp = TeamResponse.model_validate(team)
    resp.member_count = member_count
    return resp


# ─── GET /teams/{id}/members ──────────────────────────────────────────────────────


@router.get(
    "/{team_id}/members",
    response_model=dict,
    summary="List members of a team",
    status_code=status.HTTP_200_OK,
)
async def get_team_members(
    team_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Returns all active members of the specified team, paginated.
    Includes each user's current_active_leads and role for workload visibility.
    """
    # Verify team exists
    team_result = await db.execute(select(Team).where(Team.id == team_id))
    team = team_result.scalar_one_or_none()
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Team {team_id} not found",
        )

    # Count members
    count_result = await db.execute(
        select(func.count(User.id)).where(
            User.team_id == team_id, User.status == "Active"
        )
    )
    total = count_result.scalar_one()

    # Fetch paginated members
    offset = (page - 1) * page_size
    members_result = await db.execute(
        select(User)
        .where(User.team_id == team_id, User.status == "Active")
        .order_by(User.role, User.name)
        .offset(offset)
        .limit(page_size)
    )
    members = members_result.scalars().all()

    return {
        "team_id": str(team_id),
        "team_name": team.name,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [UserResponse.model_validate(m) for m in members],
    }
