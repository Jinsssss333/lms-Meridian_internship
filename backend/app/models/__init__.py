import uuid
import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, UniqueConstraint, Index, CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, synonym
from sqlalchemy.sql import func

from app.database import Base

# ─── Enums ────────────────────────────────────────────────────────────────────

class StageEnum(str, enum.Enum):
    NEW = "New"
    CONTACTED = "Contacted"
    INTERESTED = "Interested"
    NEGOTIATING = "Negotiating"
    CLOSED_WON = "Closed Won"
    CLOSED_LOST = "Closed Lost"
    RECYCLING = "Recycling"
    ARCHIVED = "Archived"
    BLACKLISTED = "Blacklisted"

class StatusEnum(str, enum.Enum):
    ACTIVE = "Active"
    ARCHIVED = "Archived"
    BLACKLISTED = "Blacklisted"
    TERMINATED = "Terminated"
    RECYCLING = "Recycling"

class LeadTypeEnum(str, enum.Enum):
    PAID = "Paid"
    SELF_SOURCED = "Self-Sourced"

class LockStatusEnum(str, enum.Enum):
    LOCKED = "Locked"
    UNLOCKED = "Unlocked"

class CRMSyncStatusEnum(str, enum.Enum):
    PENDING = "Pending"
    SYNCED = "Synced"
    FAILED = "Failed"

class IdentityTypeEnum(str, enum.Enum):
    PHONE_RAW = "phone_raw"
    PHONE_E164 = "phone_e164"
    EMAIL_NORMALIZED = "email_normalized"
    WHATSAPP_E164 = "whatsapp_e164"
    EXTERNAL_FORM_ID = "external_form_id"
    CRM_EXTERNAL_ID = "crm_external_id"
    SOCIAL_HANDLE = "social_handle"
    COMPANY_DOMAIN = "company_domain"

class ParseStatusEnum(str, enum.Enum):
    VALID = "valid"
    INVALID = "invalid"
    UNCERTAIN = "uncertain"

class TouchTypeEnum(str, enum.Enum):
    FIRST = "first"
    INTERMEDIATE = "intermediate"
    LAST = "last"
    REENGAGEMENT = "reengagement"

class LockTypeEnum(str, enum.Enum):
    VIEW = "view"
    CONTACT_ACTION = "contact_action"

class ActivityTypeEnum(str, enum.Enum):
    CALL = "Call"
    EMAIL = "Email"
    WHATSAPP = "WhatsApp"
    MEETING = "Meeting"
    NOTE = "Note"
    SMS = "SMS"
    STAGE_CHANGE = "Stage Change"
    LOCK_ACQUIRED = "Lock Acquired"
    SCORE_UPDATED = "Score Updated"
    MERGE_DECISION = "Merge Decision"

class TaskTypeEnum(str, enum.Enum):
    CALLBACK = "callback"
    FOLLOWUP_REMINDER = "followup_reminder"
    SLA_ESCALATION = "sla_escalation"
    NURTURE_DRIP = "nurture_drip"
    REENGAGEMENT_CHECK = "reengagement_check"

class TaskStatusEnum(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    MISSED = "missed"
    CANCELLED = "cancelled"

class UserRoleEnum(str, enum.Enum):
    ADMIN = "Admin"
    MANAGER = "Manager"
    SALES_HEAD = "Sales Head"
    TEAM_LEAD = "TL"
    EXECUTIVE = "Sales Executive"

class AvailabilityStatusEnum(str, enum.Enum):
    AVAILABLE = "Available"
    ON_CALL = "On Call"
    WRAP_UP = "Wrap-Up"
    ON_BREAK = "On Break"
    ON_LEAVE = "On Leave"

class UserStatusEnum(str, enum.Enum):
    ACTIVE = "Active"
    INACTIVE = "Inactive"
    ON_LEAVE = "OnLeave"
    TERMINATED = "Terminated"

class ScopeEnum(str, enum.Enum):
    OWN = "own"
    TEAM = "team"
    ALL = "all"

class ComplianceEventTypeEnum(str, enum.Enum):
    CONSENT_CAPTURED = "consent_captured"
    CONSENT_UPDATED = "consent_updated"
    OPT_OUT = "opt_out"
    DND_SUPPRESSED = "dnd_suppressed"
    BLACKLISTED = "blacklisted"
    PII_ANONYMIZED = "pii_anonymized"
    GDPR_ERASURE_REQUESTED = "gdpr_erasure_requested"
    GDPR_ERASURE_COMPLETED = "gdpr_erasure_completed"

class OutboxStatusEnum(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


# ─── Models ───────────────────────────────────────────────────────────────────

class Team(Base):
    __tablename__ = "teams"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255))
    priority_tier = Column(Integer, default=1)
    specialization = Column(String(100))
    manager_id = Column(UUID(as_uuid=True), ForeignKey("users.id", use_alter=True, name="fk_team_manager"))

    users = relationship("User", back_populates="team", foreign_keys="User.team_id")
    # manager relationship handled below


class User(Base):
    __tablename__ = "users"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255))
    email = Column(String(255), unique=True)
    hashed_password = Column(String(255))
    role = Column(String(50)) # Admin, Manager, Team Lead, Executive
    team_id = Column(UUID(as_uuid=True), ForeignKey("teams.id"))
    max_active_leads = Column(Integer, default=30)
    working_hours = Column(JSONB)
    performance_score = Column(Float, default=0.5)
    availability_status = Column(String(50), default="Available")
    status = Column(String(50), default="Active")
    created_at = Column(DateTime, server_default=func.now())

    team = relationship("Team", foreign_keys=[team_id], back_populates="users")


class Lead(Base):
    __tablename__ = "leads"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255))
    current_stage = Column(String(50), nullable=False, default="New")
    status = Column(String(50), nullable=False, default="Active")
    primary_owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    primary_team_id = Column(UUID(as_uuid=True), ForeignKey("teams.id"))
    lead_type = Column(String(50), nullable=False) # Paid, Self-Sourced
    lead_score = Column(Integer, default=0)
    data_health_score = Column(Integer, default=0)
    consent_timestamp = Column(DateTime)
    consent_channel = Column(String(100))
    assigned_at = Column(DateTime)
    stage_entered_at = Column(DateTime)
    last_meaningful_contact_at = Column(DateTime)
    contact_lock_status = Column(String(50), default="Unlocked")
    contact_lock_expires_at = Column(DateTime)
    sla_paused_from = Column(DateTime)
    sla_paused_reason = Column(String(255))
    crm_sync_status = Column(String(50), default="Pending")
    reengagement_count = Column(Integer, default=0)
    reengagement_source = Column(String(100))
    reengagement_date = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class LeadIdentity(Base):
    __tablename__ = "lead_identities"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    identity_type = Column(String(50))
    raw_value = Column(Text)
    normalized_value = Column(Text)
    country_code = Column(String(10))
    national_number = Column(String(30))
    parse_status = Column(String(50))
    parse_confidence = Column(Float)
    is_verified = Column(Boolean, default=False)
    is_primary = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        Index('idx_identity_type_normalized', 'identity_type', 'normalized_value'),
    )


class LeadTouchpoint(Base):
    __tablename__ = "lead_touchpoints"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    touch_type = Column(String(50))
    source_name = Column(String(100))
    campaign_id = Column(String(100))
    channel = Column(String(100))
    occurred_at = Column(DateTime)
    is_first_touch = Column(Boolean, default=False)
    is_last_touch = Column(Boolean, default=False)
    is_reengagement = Column(Boolean, default=False)


class LeadAssignment(Base):
    __tablename__ = "lead_assignments"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    assigned_to_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    assigned_to_team_id = Column(UUID(as_uuid=True), ForeignKey("teams.id"))
    assigned_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    assignment_reason = Column(String(255))
    assigned_at = Column(DateTime, server_default=func.now())
    acknowledged_at = Column(DateTime)
    released_at = Column(DateTime)
    release_reason = Column(String(255))


class LeadStageHistory(Base):
    __tablename__ = "lead_stage_history"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    from_stage = Column(String(50))
    to_stage = Column(String(50))
    changed_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    changed_at = Column(DateTime, server_default=func.now())
    reason_code = Column(String(100))
    rollback_flag = Column(Boolean, default=False)


class LeadLock(Base):
    __tablename__ = "lead_locks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), unique=True)
    lock_type = Column(String(50))
    locked_by_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    locked_at = Column(DateTime, server_default=func.now())
    expires_at = Column(DateTime)
    heartbeat_at = Column(DateTime)


class LeadMergeLog(Base):
    __tablename__ = "lead_merge_log"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    primary_lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    secondary_lead_id = Column(UUID(as_uuid=True))
    merged_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    merge_timestamp = Column(DateTime, server_default=func.now())
    confidence_score = Column(Float)
    fields_carried_over = Column(JSONB)
    approval_note = Column(Text)


class Activity(Base):
    __tablename__ = "activities"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    activity_type = Column(String(50))
    outcome = Column(String(255))
    created_at = Column(DateTime, server_default=func.now())
    metadata_json = Column("metadata", JSONB)


class ScheduledTask(Base):
    __tablename__ = "scheduled_tasks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    task_type = Column(String(50))
    owner_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    due_at = Column(DateTime)
    status = Column(String(50), default="pending")
    completed_at = Column(DateTime)
    breach_at = Column(DateTime)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    role = Column(String(50), primary_key=True)
    action = Column(String(100), primary_key=True)
    scope = Column(String(50))
    field_mask_policy = Column(JSONB)


class AgentKPIDaily(Base):
    __tablename__ = "agent_kpi_daily"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    date = Column(DateTime) # Date only ideally, but mapped to DateTime for DB compatibility if needed
    assigned_count = Column(Integer, default=0)
    contacted_count = Column(Integer, default=0)
    contact_rate = Column(Float, default=0)
    avg_first_contact_minutes = Column(Float)
    followup_compliance = Column(Float, default=0)
    breach_count = Column(Integer, default=0)
    breach_rate = Column(Float, default=0)
    conversion_rate = Column(Float, default=0)
    data_hygiene_score = Column(Float, default=0)

    __table_args__ = (
        UniqueConstraint('user_id', 'date', name='uq_agent_kpi_daily_user_date'),
    )


class AgentKPIWeekly(Base):
    __tablename__ = "agent_kpi_weekly"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    week_start = Column(DateTime)
    routing_score = Column(Float, default=0)
    capacity_score = Column(Float, default=0)
    source_fit_score = Column(Float, default=0)
    discipline_score = Column(Float, default=0)
    composite_agent_health_score = Column(Float, default=0)

    __table_args__ = (
        UniqueConstraint('user_id', 'week_start', name='uq_agent_kpi_weekly_user_week'),
    )


class ComplianceEvent(Base):
    __tablename__ = "compliance_events"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"))
    event_type = Column(String(50))
    recorded_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    recorded_at = Column(DateTime, server_default=func.now())
    details = Column(JSONB)


class OutboxMessage(Base):
    __tablename__ = "outbox_messages"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type = Column(String(100), nullable=False)
    payload = Column(JSONB, nullable=False)
    status = Column(String(50), nullable=False, default="Pending")
    attempts = Column(Integer, default=0)
    next_retry_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# --- Master Data Models (Added for solutions.md) ---

class LeadSource(Base):
    __tablename__ = "lead_sources"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    status = Column(String(50), default="Active")
    default_follow_up_channel = Column(String(50), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class LeadFor(Base):
    __tablename__ = "lead_fors"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    status = Column(String(50), default="Active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

class LeadPriorityMaster(Base):
    __tablename__ = "lead_priority_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(50), nullable=False, unique=True)
    status = Column(String(50), default="Active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class TaskCategoryMaster(Base):
    __tablename__ = "task_category_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    status = Column(String(50), default="Active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class TaskLabelMaster(Base):
    __tablename__ = "task_label_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    color = Column(String(50), nullable=False)
    status = Column(String(50), default="Active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
