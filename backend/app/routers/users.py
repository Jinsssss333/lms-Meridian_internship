from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import User, UserStatusEnum, UserRoleEnum
# Use the unified schemas from app.schemas (__init__.py)
from app.schemas import UserCreate, UserUpdate, UserResponse
from app.auth.__init__ import get_password_hash, get_current_active_user

router = APIRouter()


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Only Admins and Managers can create new users
    if current_user.role not in [UserRoleEnum.ADMIN.value, UserRoleEnum.MANAGER.value]:
        raise HTTPException(status_code=403, detail="Not authorized to create users")

    # Check email uniqueness
    result = await db.execute(select(User).where(User.email == user_in.email))
    if result.scalar_first():
        raise HTTPException(status_code=400, detail="Email already registered")

    full_name = f"{user_in.first_name} {user_in.last_name}".strip()
    role_value = user_in.role.value if hasattr(user_in.role, 'value') else str(user_in.role)

    new_user = User(
        name=full_name,
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        role=role_value,
        team_id=user_in.team_id,
        max_active_leads=user_in.max_active_leads_cap,
        status=UserStatusEnum.ACTIVE.value,
        availability_status="Available",
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user


@router.get("", response_model=List[UserResponse])
async def read_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if current_user.role == UserRoleEnum.EXECUTIVE.value:
        raise HTTPException(status_code=403, detail="Not authorized to view all users")

    query = select(User).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{user_id}", response_model=UserResponse)
async def read_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if current_user.role == UserRoleEnum.EXECUTIVE.value and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Not authorized to view other users")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if current_user.id != user_id and current_user.role != UserRoleEnum.ADMIN.value:
        raise HTTPException(status_code=403, detail="Not authorized")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = user_in.model_dump(exclude_unset=True)

    # Handle password change
    if "password" in update_data:
        user.hashed_password = get_password_hash(update_data.pop("password"))

    # Handle first_name / last_name → merge into name column
    if "first_name" in update_data or "last_name" in update_data:
        parts = (user.name or "").split(" ", 1)
        current_first = parts[0]
        current_last = parts[1] if len(parts) > 1 else ""
        new_first = update_data.pop("first_name", current_first)
        new_last = update_data.pop("last_name", current_last)
        user.name = f"{new_first} {new_last}".strip()

    # Handle is_active → status
    if "is_active" in update_data:
        is_active = update_data.pop("is_active")
        user.status = UserStatusEnum.ACTIVE.value if is_active else UserStatusEnum.INACTIVE.value

    # Handle max_active_leads_cap → max_active_leads
    if "max_active_leads_cap" in update_data:
        user.max_active_leads = update_data.pop("max_active_leads_cap")

    # Handle role
    if "role" in update_data:
        role_val = update_data.pop("role")
        user.role = role_val.value if hasattr(role_val, 'value') else str(role_val)

    # Handle team_id
    if "team_id" in update_data:
        user.team_id = update_data.pop("team_id")

    # Apply any remaining fields directly
    for field, value in update_data.items():
        if hasattr(user, field):
            setattr(user, field, value.value if hasattr(value, 'value') else value)

    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if current_user.role != UserRoleEnum.ADMIN.value:
        raise HTTPException(status_code=403, detail="Not authorized to deactivate users")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if agent has active leads
    from app.models import Lead, StatusEnum
    active_leads_result = await db.execute(
        select(Lead).where(Lead.primary_owner_id == user_id, Lead.status == StatusEnum.ACTIVE.value)
    )
    if active_leads_result.scalar_first():
        raise HTTPException(
            status_code=400,
            detail="Cannot deactivate user with active leads. Reassign leads first."
        )

    user.status = UserStatusEnum.TERMINATED.value
    await db.commit()
    return None
