from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from typing import List
from uuid import UUID

from app.database import get_db
from app.models import User, UserStatusEnum
from app.schemas.users import UserCreate, UserUpdate, UserResponse
from app.auth.__init__ import get_password_hash, get_current_active_user
from app.models import UserRoleEnum

router = APIRouter()

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_in: UserCreate, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Only Admins can create new users, or maybe Managers
    if current_user.role not in [UserRoleEnum.ADMIN.value, UserRoleEnum.MANAGER.value]:
        raise HTTPException(status_code=403, detail="Not authorized to create users")

    # Check email exists
    result = await db.execute(select(User).where(User.email == user_in.email))
    if result.scalar_first():
        raise HTTPException(status_code=400, detail="Email already registered")

    new_user = User(
        name=f"{user_in.first_name} {user_in.last_name}".strip(),
        email=user_in.email,
        hashed_password=get_password_hash(user_in.password),
        role=user_in.role.value if hasattr(user_in.role, 'value') else user_in.role,
        team_id=user_in.team_id,
        max_active_leads=user_in.max_active_leads_cap,
        status=UserStatusEnum.ACTIVE.value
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
    # Admin can update anyone. Users can only update themselves (limited fields).
    if current_user.id != user_id and current_user.role != UserRoleEnum.ADMIN.value:
        raise HTTPException(status_code=403, detail="Not authorized")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    update_data = user_in.model_dump(exclude_unset=True)
    
    if "password" in update_data:
        user.hashed_password = get_password_hash(update_data.pop("password"))
        
    if "first_name" in update_data or "last_name" in update_data:
        current_first = user.name.split(" ")[0] if user.name else ""
        current_last = user.name.split(" ", 1)[1] if user.name and " " in user.name else ""
        new_first = update_data.pop("first_name", current_first)
        new_last = update_data.pop("last_name", current_last)
        user.name = f"{new_first} {new_last}".strip()

    if "is_active" in update_data:
        is_active = update_data.pop("is_active")
        user.status = UserStatusEnum.ACTIVE.value if is_active else UserStatusEnum.INACTIVE.value

    if "max_active_leads_cap" in update_data:
        user.max_active_leads = update_data.pop("max_active_leads_cap")

    for field, value in update_data.items():
        if hasattr(value, 'value'):
            setattr(user, field, value.value)
        else:
            setattr(user, field, value)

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
        raise HTTPException(status_code=403, detail="Not authorized to delete users")
        
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
        
    # Check if agent has active leads (enforced system constraint)
    # This requires querying leads table
    from app.models import Lead, StatusEnum
    active_leads_query = select(Lead).where(Lead.primary_owner_id == user_id, Lead.status == StatusEnum.ACTIVE.value)
    active_leads_result = await db.execute(active_leads_query)
    if active_leads_result.scalar_first():
        raise HTTPException(status_code=400, detail="Cannot delete user with active leads. Reassign leads first.")

    user.status = UserStatusEnum.TERMINATED.value
    await db.commit()
    return None
