from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime
from uuid import UUID

# --- Lead Source ---
class LeadSourceBase(BaseModel):
    name: str
    status: str = "Active"
    default_follow_up_channel: Optional[str] = None

class LeadSourceCreate(LeadSourceBase):
    pass

class LeadSourceUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None
    default_follow_up_channel: Optional[str] = None

class LeadSourceResponse(LeadSourceBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Lead For ---
class LeadForBase(BaseModel):
    name: str
    status: str = "Active"

class LeadForCreate(LeadForBase):
    pass

class LeadForUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None

class LeadForResponse(LeadForBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Lead Priority ---
class LeadPriorityBase(BaseModel):
    name: str
    status: str = "Active"

class LeadPriorityCreate(LeadPriorityBase):
    pass

class LeadPriorityUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None

class LeadPriorityResponse(LeadPriorityBase):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Task Category ---
class TaskCategoryBase(BaseModel):
    name: str
    status: str = "Active"

class TaskCategoryCreate(TaskCategoryBase):
    pass

class TaskCategoryUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None

class TaskCategoryResponse(TaskCategoryBase):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

# --- Task Label ---
class TaskLabelBase(BaseModel):
    name: str
    color: str
    status: str = "Active"

class TaskLabelCreate(TaskLabelBase):
    pass

class TaskLabelUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    status: Optional[str] = None

class TaskLabelResponse(TaskLabelBase):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
