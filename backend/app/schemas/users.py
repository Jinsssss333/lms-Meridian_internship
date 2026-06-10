from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.models import UserRoleEnum, AvailabilityStatusEnum, UserStatusEnum

class UserBase(BaseModel):
    name: str
    email: EmailStr
    role: UserRoleEnum
    team_id: Optional[UUID] = None
    max_active_leads: int = 30
    working_hours: Optional[Dict[str, Any]] = None
    availability_status: AvailabilityStatusEnum = AvailabilityStatusEnum.AVAILABLE
    status: UserStatusEnum = UserStatusEnum.ACTIVE

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    role: Optional[UserRoleEnum] = None
    team_id: Optional[UUID] = None
    max_active_leads: Optional[int] = None
    working_hours: Optional[Dict[str, Any]] = None
    availability_status: Optional[AvailabilityStatusEnum] = None
    status: Optional[UserStatusEnum] = None
    password: Optional[str] = None

class UserResponse(UserBase):
    id: UUID
    performance_score: float
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
