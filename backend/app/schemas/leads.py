from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from uuid import UUID

from app.models import StageEnum, StatusEnum, LeadTypeEnum, IdentityTypeEnum, TouchTypeEnum

class LeadIdentityBase(BaseModel):
    identity_type: IdentityTypeEnum
    raw_value: Optional[str] = None
    normalized_value: Optional[str] = None
    country_code: Optional[str] = None
    national_number: Optional[str] = None
    parse_status: Optional[str] = None
    parse_confidence: Optional[float] = None
    is_verified: bool = False
    is_primary: bool = False

class LeadIdentityResponse(LeadIdentityBase):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)

class LeadTouchpointBase(BaseModel):
    touch_type: TouchTypeEnum
    source_name: str
    campaign_id: Optional[str] = None
    channel: Optional[str] = None
    occurred_at: datetime
    is_first_touch: bool = False
    is_last_touch: bool = False
    is_reengagement: bool = False

class LeadTouchpointResponse(LeadTouchpointBase):
    id: UUID
    model_config = ConfigDict(from_attributes=True)

class LeadBase(BaseModel):
    name: Optional[str] = None
    current_stage: StageEnum = StageEnum.NEW
    status: StatusEnum = StatusEnum.ACTIVE
    primary_owner_id: Optional[UUID] = None
    primary_team_id: Optional[UUID] = None
    lead_type: LeadTypeEnum
    lead_score: int = 0
    data_health_score: int = 0
    consent_timestamp: Optional[datetime] = None
    consent_channel: Optional[str] = None
    crm_sync_status: str = "Pending"

class LeadCreate(LeadBase):
    # Usually you'd accept raw data in ingestion rather than direct create
    raw_data: Optional[Dict[str, Any]] = None

class LeadUpdate(BaseModel):
    name: Optional[str] = None
    current_stage: Optional[StageEnum] = None
    status: Optional[StatusEnum] = None
    primary_owner_id: Optional[UUID] = None
    primary_team_id: Optional[UUID] = None
    lead_score: Optional[int] = None
    consent_timestamp: Optional[datetime] = None
    consent_channel: Optional[str] = None

class LeadResponse(LeadBase):
    id: UUID
    assigned_at: Optional[datetime] = None
    stage_entered_at: Optional[datetime] = None
    last_meaningful_contact_at: Optional[datetime] = None
    contact_lock_status: str
    contact_lock_expires_at: Optional[datetime] = None
    sla_paused_from: Optional[datetime] = None
    sla_paused_reason: Optional[str] = None
    reengagement_count: int
    reengagement_source: Optional[str] = None
    reengagement_date: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    
    # Nested relations (these would be populated if joined in query)
    identities: List[LeadIdentityResponse] = []
    touchpoints: List[LeadTouchpointResponse] = []

    model_config = ConfigDict(from_attributes=True)

class RawIngestionPayload(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    source: str
    is_paid: bool = False
    consent_timestamp: Optional[str] = None
    consent_channel: Optional[str] = None
    company: Optional[str] = None
    message: Optional[str] = None
