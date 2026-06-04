"""
Pydantic v2 schemas for all API request/response models.
Separated from ORM models to maintain clean API contracts.
"""

from __future__ import annotations
from datetime import datetime
from typing import Optional, List, Any, Dict
from uuid import UUID
from pydantic import BaseModel, EmailStr, field_validator, model_validator, Field
import re

from app.models import (
    LeadStatus, LeadType, LeadScoreTier, ContactPreference,
    CRMSyncStatus, PipelineStatus, UserRole, ActivityType
)


# ─── Common Base ──────────────────────────────────────────────────────────────────

class TimestampMixin(BaseModel):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─── Auth Schemas ─────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds


class RefreshRequest(BaseModel):
    refresh_token: str


# ─── User Schemas ─────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=8)
    role: UserRole = UserRole.SALES_EXECUTIVE
    team_id: Optional[UUID] = None
    max_active_leads_cap: int = Field(default=50, ge=1, le=500)


class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[UserRole] = None
    team_id: Optional[UUID] = None
    max_active_leads_cap: Optional[int] = Field(default=None, ge=1, le=500)
    is_active: Optional[bool] = None


class UserResponse(TimestampMixin):
    id: UUID
    first_name: str
    last_name: str
    email: str
    phone: Optional[str]
    role: UserRole
    is_active: bool
    team_id: Optional[UUID]
    max_active_leads_cap: int
    current_active_leads: int
    weighted_share: float


# ─── Team Schemas ─────────────────────────────────────────────────────────────────

class TeamCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tl_id: Optional[UUID] = None


class TeamUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    tl_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class TeamResponse(TimestampMixin):
    id: UUID
    name: str
    description: Optional[str]
    tl_id: Optional[UUID]
    is_active: bool
    member_count: Optional[int] = 0


# ─── Lead Schemas ─────────────────────────────────────────────────────────────────

class LeadCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    lead_source: Optional[str] = None
    lead_type: LeadType = LeadType.SELF_SOURCED
    contact_preference: Optional[ContactPreference] = None
    preferred_contact_window: Optional[str] = None
    consent_timestamp: Optional[datetime] = None
    consent_channel: Optional[str] = None
    consent_text: Optional[str] = None
    utm_source: Optional[str] = None
    utm_medium: Optional[str] = None
    utm_campaign: Optional[str] = None
    extra_data: Optional[Dict[str, Any]] = None
    tags: Optional[List[str]] = None

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def validate_name(cls, v):
        if v and len(v.strip()) < 2:
            raise ValueError("Name must be at least 2 characters")
        # Reject generic names
        generic = {"test", "asdf", "qwerty", "admin", "user", "name", "n/a", "na"}
        if v and v.strip().lower() in generic:
            raise ValueError(f"Name '{v}' is not a valid name")
        return v

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, v):
        if not v:
            return v
        # Remove non-digits for pattern check
        digits = re.sub(r"\D", "", v)
        # Reject sequential/repeated patterns
        bad_patterns = [
            r"^(\d)\1{7,}$",          # 9999999999, 0000000000
            r"^1234567890$",
            r"^0987654321$",
            r"^123456789\d?$",
        ]
        for pattern in bad_patterns:
            if re.match(pattern, digits):
                raise ValueError("Phone number appears to be a test/fake number")
        return v

    @field_validator("email", mode="before")
    @classmethod
    def validate_email_basic(cls, v):
        if not v:
            return v
        # Reject obvious test emails
        if re.match(r"^test@test\.", str(v), re.IGNORECASE):
            raise ValueError("Test email addresses are not accepted")
        return v


class LeadUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    lead_source: Optional[str] = None
    lead_type: Optional[LeadType] = None
    status: Optional[LeadStatus] = None
    stage: Optional[str] = None
    contact_preference: Optional[ContactPreference] = None
    preferred_contact_window: Optional[str] = None
    notes: Optional[str] = None
    tags: Optional[List[str]] = None
    extra_data: Optional[Dict[str, Any]] = None
    crm_sync_status: Optional[CRMSyncStatus] = None


class LeadAssign(BaseModel):
    agent_id: UUID
    reason: Optional[str] = None


class LeadStageChange(BaseModel):
    new_stage: str
    reason: Optional[str] = None


class LeadOptOut(BaseModel):
    channel: str = Field(..., description="Channel through which opt-out was received")
    raw_message: Optional[str] = None


class ContactLockRequest(BaseModel):
    duration_minutes: int = Field(default=30, ge=5, le=120)


class CollaboratorAdd(BaseModel):
    """Commission split MUST be provided before adding a collaborator."""
    collaborator_id: UUID
    primary_percentage: float = Field(..., ge=0, le=100)
    secondary_percentage: float = Field(..., ge=0, le=100)
    reason: Optional[str] = None

    @model_validator(mode="after")
    def validate_split_totals(self):
        if abs((self.primary_percentage + self.secondary_percentage) - 100) > 0.01:
            raise ValueError("Commission percentages must sum to 100")
        return self


class GracePeriodRequest(BaseModel):
    extension_hours: float = Field(..., ge=1, le=72)
    reason: str = Field(..., min_length=10)


class LeadResponse(TimestampMixin):
    id: UUID
    first_name: str
    last_name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    lead_source: Optional[str]
    lead_type: LeadType
    status: LeadStatus
    pipeline_status: PipelineStatus
    stage: Optional[str]
    lead_score: int
    lead_score_tier: Optional[LeadScoreTier]
    contact_preference: Optional[ContactPreference]
    preferred_contact_window: Optional[str]
    consent_timestamp: Optional[datetime]
    consent_channel: Optional[str]
    crm_sync_status: CRMSyncStatus
    assigned_agent_id: Optional[UUID]
    primary_owner_id: Optional[UUID]
    secondary_collaborator_id: Optional[UUID]
    assigned_tl_id: Optional[UUID]
    age_clock: Optional[datetime]
    sla_deadline: Optional[datetime]
    sla_breached: bool
    age_breached: bool
    paid_lead_flagged: bool
    contact_lock_status: bool
    contact_lock_expires_at: Optional[datetime]
    opted_out: bool
    dnd_registered: bool
    utm_source: Optional[str]
    utm_medium: Optional[str]
    utm_campaign: Optional[str]
    tags: Optional[List[str]]
    extra_data: Optional[Dict[str, Any]]
    first_touch_source: Optional[str]
    last_touch_source: Optional[str]


class LeadListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[LeadResponse]


# ─── Activity Log Schemas ─────────────────────────────────────────────────────────

class ActivityLogCreate(BaseModel):
    activity_type: ActivityType
    description: Optional[str] = None
    activity_metadata: Optional[Dict[str, Any]] = None
    is_meaningful_contact: bool = False


class ActivityLogResponse(BaseModel):
    id: UUID
    lead_id: UUID
    activity_type: ActivityType
    performed_by_id: Optional[UUID]
    description: Optional[str]
    activity_metadata: Optional[Dict[str, Any]]
    is_meaningful_contact: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Blacklist Schemas ────────────────────────────────────────────────────────────

class BlacklistCreate(BaseModel):
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    reason: Optional[str] = None

    @model_validator(mode="after")
    def validate_at_least_one(self):
        if not self.phone and not self.email:
            raise ValueError("At least one of phone or email must be provided")
        return self


class BlacklistResponse(BaseModel):
    id: UUID
    phone: Optional[str]
    email: Optional[str]
    reason: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Reporting Schemas ────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_leads: int
    new_today: int
    active_leads: int
    sla_breached_count: int
    age_breached_count: int
    hot_leads: int
    warm_leads: int
    cold_leads: int
    conversion_rate: float
    avg_lead_score: float


class SourcePerformance(BaseModel):
    source: str
    total_leads: int
    contacted_pct: float
    converted_pct: float
    avg_lead_score: float


class StageMetrics(BaseModel):
    stage: str
    lead_count: int
    avg_time_in_stage_hours: float
    sla_breach_count: int


class FunnelData(BaseModel):
    stages: List[StageMetrics]


class SLABreachReport(BaseModel):
    lead_id: UUID
    lead_name: str
    stage: str
    agent_name: Optional[str]
    breached_at: Optional[datetime]
    hours_overdue: float


class AgingReport(BaseModel):
    lead_id: UUID
    lead_name: str
    days_since_contact: float
    stage: str
    agent_name: Optional[str]


# ─── Webhook Schemas ──────────────────────────────────────────────────────────────

class WebhookEndpointCreate(BaseModel):
    name: str
    url: str
    secret: Optional[str] = None
    events: List[str]


class WebhookEndpointResponse(BaseModel):
    id: UUID
    name: str
    url: str
    events: List[str]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Import Batch Schemas ─────────────────────────────────────────────────────────

class ImportBatchResponse(BaseModel):
    id: UUID
    filename: str
    total_rows: Optional[int]
    processed_rows: int
    success_rows: int
    failed_rows: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Pagination ───────────────────────────────────────────────────────────────────

class PaginationParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=200)
    sort_by: Optional[str] = "created_at"
    sort_order: Optional[str] = "desc"

# ─── Phone Normalization ──────────────────────────────────────────────────────────

class PhoneInput(BaseModel):
    phone: str
    default_region: Optional[str] = "IN"

class PhoneNormalizationResponse(BaseModel):
    raw_phone: str
    country_code: Optional[str] = None
    national_number: Optional[str] = None
    phone_e164: Optional[str] = None
    phone_international: Optional[str] = None
    phone_national: Optional[str] = None
    is_possible: bool
    is_valid: bool
