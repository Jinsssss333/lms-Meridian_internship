"""
Updated SQLAlchemy models incorporating all new requirements:
- is_eligible_for_routing on User (TL can receive leads)
- max_active_leads_cap renamed from max_active_leads
- team_size + team_conversion_rate on Team
- UserRole updated: SALES_HEAD, TL, SALES_EXECUTIVE (+ legacy Admin/Manager)
- Data masking handled at schema/serialization layer (not DB)
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text,
    ForeignKey, UniqueConstraint, Index, CheckConstraint
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship, synonym
from sqlalchemy.sql import func
import enum

from app.database import Base


# ─── Enums ────────────────────────────────────────────────────────────────────

class LeadStatus(str, enum.Enum):
    ACTIVE = "Active"
    ARCHIVED = "Archived"
    BLACKLISTED = "Blacklisted"
    TERMINATED = "Terminated"
    RECYCLING = "Recycling"

class LeadType(str, enum.Enum):
    PAID = "paid"
    SELF_SOURCED = "self_sourced"

class LeadScoreTier(str, enum.Enum):
    HOT = "hot"    # >= 85
    WARM = "warm"  # 40-84
    COLD = "cold"  # 0-39

class ContactPreference(str, enum.Enum):
    CALL = "call"
    WHATSAPP = "whatsapp"
    EMAIL = "email"
    SMS = "sms"

class UserRole(str, enum.Enum):
    SALES_HEAD = "Sales Head"
    TL = "TL"
    SALES_EXECUTIVE = "Sales Executive"
    ADMIN = "Admin"          # System admin
    MANAGER = "Manager"      # Legacy / alias for Sales Head

class CRMSyncStatus(str, enum.Enum):
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"
    SKIPPED = "skipped"

class PipelineStatus(str, enum.Enum):
    RAW = "raw"
    CLEANING = "cleaning"
    ENRICHMENT_NEEDED = "enrichment_needed"
    FUZZY_FLAGGED = "fuzzy_flagged"
    READY = "ready"
    ASSIGNED = "assigned"
    REJECTED = "rejected"

class PipelineStage(str, enum.Enum):
    NEW = "New"
    CONTACTED = "Contacted"
    INTERESTED = "Interested"
    NEGOTIATING = "Negotiating"
    CLOSED_WON = "Closed Won"
    CLOSED_LOST = "Closed Lost"

class ActivityType(str, enum.Enum):
    CALL_LOGGED = "call_logged"
    EMAIL_SENT = "email_sent"
    SMS_SENT = "sms_sent"
    WHATSAPP_SENT = "whatsapp_sent"
    STAGE_CHANGED = "stage_changed"
    NOTE_ADDED = "note_added"
    ASSIGNED = "assigned"
    REASSIGNED = "reassigned"
    SLA_BREACHED = "sla_breached"
    AGE_BREACHED = "age_breached"
    OPT_OUT = "opt_out"
    STATUS_CHANGED = "status_changed"
    SCORED = "scored"
    PIPELINE_EVENT = "pipeline_event"
    LOCK_ACQUIRED = "lock_acquired"
    LOCK_RELEASED = "lock_released"
    WEBHOOK_FIRED = "webhook_fired"
    GRACE_PERIOD_GRANTED = "grace_period_granted"
    COLLABORATOR_ADDED = "collaborator_added"
    DUPLICATE_SUBMISSION = "duplicate_submission"  # Cross-exec duplicate guard


# ─── Teams ────────────────────────────────────────────────────────────────────

class Team(Base):
    __tablename__ = "teams"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text, nullable=True)
    tl_id = Column(UUID(as_uuid=True), ForeignKey("users.id", use_alter=True), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    team_size = Column(Integer, default=0, nullable=False)
    team_conversion_rate = Column(Float, default=0.0, nullable=False,
        comment="% of leads closed by this team — feeds P_team formula")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now(), nullable=False)

    members = relationship("User", back_populates="team", foreign_keys="User.team_id")
    tl = relationship("User", foreign_keys=[tl_id], post_update=True)


# ─── Users / Agents ───────────────────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    phone = Column(String(20), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default=UserRole.SALES_EXECUTIVE)
    is_active = Column(Boolean, default=True, nullable=False)
    team_id = Column(UUID(as_uuid=True), ForeignKey("teams.id"), nullable=True)

    # Routing
    is_eligible_for_routing = Column(Boolean, default=True, nullable=False,
        comment="TLs can be routed leads when True")
    max_active_leads_cap = Column(Integer, default=50, nullable=False)
    current_active_leads = Column(Integer, default=0, nullable=False)
    weighted_share = Column(Float, default=0.0, nullable=False)

    # Auth
    refresh_token = Column(Text, nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    reset_token = Column(String(255), nullable=True, index=True)
    reset_token_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Invitation-based provisioning (no public signup)
    is_pending_activation = Column(Boolean, default=False, nullable=False,
        comment="True = account staged, awaiting employee password setup")
    invitation_token = Column(String(255), nullable=True, index=True,
        comment="One-time token sent via email for account activation")
    invitation_sent_at = Column(DateTime(timezone=True), nullable=True)
    invited_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now(), nullable=False)

    team = relationship("Team", back_populates="members", foreign_keys=[team_id])
    owned_leads = relationship("Lead", back_populates="primary_owner",
        foreign_keys="Lead.primary_owner_id")
    assigned_leads = relationship("Lead", back_populates="assigned_agent",
        foreign_keys="Lead.assigned_agent_id")

    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_role_active", "role", "is_active"),
        Index("ix_users_routing", "is_eligible_for_routing", "is_active"),
    )


# ─── Blacklist ────────────────────────────────────────────────────────────────

class Blacklist(Base):
    __tablename__ = "blacklist"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    phone = Column(String(20), nullable=True, unique=True, index=True)
    email = Column(String(255), nullable=True, unique=True, index=True)
    reason = Column(Text, nullable=True)
    blacklisted_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    __table_args__ = (
        CheckConstraint("phone IS NOT NULL OR email IS NOT NULL",
            name="ck_blacklist_phone_or_email"),
    )


# ─── Disposable Domains ───────────────────────────────────────────────────────

class DisposableDomain(Base):
    """Staging table — checked at pipeline Step 3."""
    __tablename__ = "disposable_domains"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain = Column(String(255), nullable=False, unique=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Leads ────────────────────────────────────────────────────────────────────

class Lead(Base):
    __tablename__ = "leads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(20), nullable=True)
    raw_phone = Column(String(50), nullable=True)
    country_code = Column(String(5), nullable=True)
    national_number = Column(String(20), nullable=True)
    phone_e164 = Column(String(20), nullable=True)
    phone_international = Column(String(30), nullable=True)
    phone_national = Column(String(30), nullable=True)
    is_possible = Column(Boolean, nullable=True)
    is_valid = Column(Boolean, nullable=True)

    deal_size = Column(Float, nullable=True, comment="Estimated deal value in INR")

    # Source
    lead_source = Column(String(255), nullable=True)
    first_touch_source = Column(String(255), nullable=True)
    last_touch_source = Column(String(255), nullable=True)
    lead_type = Column(String(20), nullable=False, default="self_sourced")
    utm_source = Column(String(255), nullable=True)
    utm_medium = Column(String(255), nullable=True)
    utm_campaign = Column(String(255), nullable=True)

    # Scoring
    lead_score = Column(Integer, default=0, nullable=False)
    lead_score_tier = Column(String(10), nullable=True)
    score_breakdown = Column(JSONB, nullable=True)

    # Status / Stage
    status = Column(String(30), nullable=False, default="Active", index=True)
    pipeline_status = Column(String(30), nullable=False, default="raw", index=True)
    pipeline_stage = Column(String(50), nullable=True, default="New", index=True)
    stage = synonym("pipeline_stage")
    previous_stage = Column(String(50), nullable=True)

    # Compliance
    consent_timestamp = Column(DateTime(timezone=True), nullable=True)
    consent_channel = Column(String(100), nullable=True)
    consent_text = Column(Text, nullable=True)
    opted_out = Column(Boolean, default=False, nullable=False, index=True)
    opted_out_at = Column(DateTime(timezone=True), nullable=True)
    opted_out_channel = Column(String(50), nullable=True)
    dnd_registered = Column(Boolean, default=False, nullable=False)

    # Contact preferences
    contact_preference = Column(String(20), nullable=True)
    preferred_contact_window = Column(String(100), nullable=True)

    # CRM
    crm_sync_status = Column(String(20), default="pending", nullable=False)
    crm_lead_id = Column(String(255), nullable=True)

    # Ownership (multi-agent)
    assigned_agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"),
        nullable=True, index=True)
    primary_owner_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    secondary_collaborator_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    assigned_tl_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    # Dual clocks (independent)
    age_clock = Column(DateTime(timezone=True), nullable=True,
        comment="Resets on meaningful contact only")
    sla_clock = Column(DateTime(timezone=True), nullable=True,
        comment="Stage entry timestamp — used to calculate SLA elapsed time")
    sla_deadline = Column(DateTime(timezone=True), nullable=True, index=True)
    sla_breached = Column(Boolean, default=False, nullable=False, index=True)
    sla_breached_at = Column(DateTime(timezone=True), nullable=True)
    age_breached = Column(Boolean, default=False, nullable=False, index=True)
    age_breached_at = Column(DateTime(timezone=True), nullable=True)
    paid_lead_flagged = Column(Boolean, default=False, nullable=False)
    paid_lead_flagged_at = Column(DateTime(timezone=True), nullable=True)

    # Grace period (rate-limited: 1/quarter without manager approval)
    grace_extension_count = Column(Integer, default=0, nullable=False)
    grace_period_last_granted_at = Column(DateTime(timezone=True), nullable=True)

    # Contact lock (concurrent agent access prevention)
    contact_lock_status = Column(Boolean, default=False, nullable=False)
    contact_lock_expires_at = Column(DateTime(timezone=True), nullable=True)
    contact_lock_holder_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    notes = Column(Text, nullable=True)
    tags = Column(JSONB, nullable=True)
    extra_data = Column(JSONB, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now(),
        nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now(), nullable=False)

    # Relationships
    assigned_agent = relationship("User", back_populates="assigned_leads",
        foreign_keys=[assigned_agent_id])
    primary_owner = relationship("User", back_populates="owned_leads",
        foreign_keys=[primary_owner_id])
    secondary_collaborator = relationship("User", foreign_keys=[secondary_collaborator_id])
    assigned_tl = relationship("User", foreign_keys=[assigned_tl_id])
    contact_lock_holder = relationship("User", foreign_keys=[contact_lock_holder_id])
    activity_logs = relationship("LeadActivityLog", back_populates="lead",
        order_by="LeadActivityLog.created_at")
    commission_splits = relationship("CommissionSplit", back_populates="lead")
    pipeline_events = relationship("PipelineEvent", back_populates="lead",
        order_by="PipelineEvent.created_at")

    __table_args__ = (
        # Joint UNIQUE constraint on (email, phone) — deduplication at DB level
        UniqueConstraint("email", name="uq_leads_email"),
        UniqueConstraint("phone", name="uq_leads_phone"),
        # B-Tree indexes for 25L+ scale performance
        Index("ix_leads_email_btree", "email"),
        Index("ix_leads_phone_btree", "phone"),
        Index("ix_leads_status_stage", "status", "pipeline_stage"),
        Index("ix_leads_assigned_agent", "assigned_agent_id"),
        Index("ix_leads_score_type", "lead_score", "lead_type"),
        Index("ix_leads_sla", "sla_breached", "paid_lead_flagged"),
        Index("ix_leads_created", "created_at"),
        Index("ix_leads_processing", "pipeline_status"),
    )


# ─── Lead Activity Logs (append-only) ────────────────────────────────────────

class LeadActivityLog(Base):
    """
    Append-only audit trail. NEVER UPDATE — only INSERT.
    Rows older than creation are effectively read-only (enforced by application layer).
    """
    __tablename__ = "lead_activity_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"),
        nullable=False, index=True)
    activity_type = Column(String(50), nullable=False, index=True)
    performed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    description = Column(Text, nullable=True)
    activity_metadata = Column(JSONB, nullable=True)
    is_meaningful_contact = Column(Boolean, default=False, nullable=False,
        comment="True resets age_clock on lead")
    created_at = Column(DateTime(timezone=True), server_default=func.now(),
        nullable=False, index=True)

    lead = relationship("Lead", back_populates="activity_logs")
    performed_by = relationship("User", foreign_keys=[performed_by_id])

    __table_args__ = (
        Index("ix_activity_lead_type", "lead_id", "activity_type"),
        Index("ix_activity_created", "created_at"),
    )


# ─── SLA Policies ─────────────────────────────────────────────────────────────

class SLARule(Base):
    """Max time limits per pipeline stage and breach escalation actions."""
    __tablename__ = "sla_rules"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    stage = Column(String(100), nullable=False)
    lead_type = Column(String(20), nullable=True, comment="NULL = applies to all types")
    max_hours = Column(Float, nullable=False, comment="e.g. 24h, 120h (5d), 168h (7d)")
    escalation_agent_hours = Column(Float, nullable=True)
    escalation_tl_hours = Column(Float, nullable=True)
    escalation_head_hours = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(),
        onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("stage", "lead_type", name="uq_sla_stage_type"),
    )


# ─── Commission Splits ────────────────────────────────────────────────────────

class CommissionSplit(Base):
    """MUST be logged BEFORE secondary collaborator gains data access."""
    __tablename__ = "commission_splits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    primary_agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    secondary_agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    primary_percentage = Column(Float, nullable=False)
    secondary_percentage = Column(Float, nullable=False)
    agreed_by_manager_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    lead = relationship("Lead", back_populates="commission_splits")

    __table_args__ = (
        CheckConstraint(
            "primary_percentage + secondary_percentage = 100",
            name="ck_commission_total_100"
        ),
    )


# ─── Pipeline Events ──────────────────────────────────────────────────────────

class PipelineEvent(Base):
    __tablename__ = "pipeline_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"),
        nullable=False, index=True)
    step_name = Column(String(100), nullable=False)
    step_result = Column(String(50), nullable=False)
    details = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    lead = relationship("Lead", back_populates="pipeline_events")


# ─── Enrichment Queue ─────────────────────────────────────────────────────────

class EnrichmentQueue(Base):
    __tablename__ = "enrichment_queue"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    missing_fields = Column(JSONB, nullable=False)
    enrichment_attempts = Column(Integer, default=0, nullable=False)
    last_attempt_at = Column(DateTime(timezone=True), nullable=True)
    resolved = Column(Boolean, default=False, nullable=False)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    lead = relationship("Lead")


# ─── Fuzzy Match Review ───────────────────────────────────────────────────────

class FuzzyMatchReview(Base):
    __tablename__ = "fuzzy_match_review"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id_a = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    lead_id_b = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    match_score = Column(Float, nullable=False)
    match_fields = Column(JSONB, nullable=True)
    reviewed = Column(Boolean, default=False, nullable=False)
    review_action = Column(String(50), nullable=True)
    reviewed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Assignment Events ────────────────────────────────────────────────────────

class AssignmentEvent(Base):
    __tablename__ = "assignment_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    assigned_to_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    assigned_by = Column(String(50), nullable=False)
    score_tier = Column(String(10), nullable=True)
    routing_reason = Column(Text, nullable=True)
    webhook_fired = Column(Boolean, default=False, nullable=False)
    webhook_payload = Column(JSONB, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Webhook Endpoints ────────────────────────────────────────────────────────

class WebhookEndpoint(Base):
    __tablename__ = "webhook_endpoints"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    url = Column(Text, nullable=False)
    secret = Column(String(255), nullable=True)
    events = Column(JSONB, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class WebhookDeliveryLog(Base):
    __tablename__ = "webhook_delivery_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    endpoint_id = Column(UUID(as_uuid=True), ForeignKey("webhook_endpoints.id"), nullable=False)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=True)
    event_type = Column(String(50), nullable=False)
    payload = Column(JSONB, nullable=False)
    response_status = Column(Integer, nullable=True)
    response_body = Column(Text, nullable=True)
    success = Column(Boolean, nullable=True)
    attempt_count = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Import Batches ───────────────────────────────────────────────────────────

class ImportBatch(Base):
    __tablename__ = "import_batches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, nullable=True)
    processed_rows = Column(Integer, default=0, nullable=False)
    success_rows = Column(Integer, default=0, nullable=False)
    failed_rows = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="queued", nullable=False)
    error_log = Column(JSONB, nullable=True)
    imported_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Grace Period Log ─────────────────────────────────────────────────────────

class GracePeriodLog(Base):
    __tablename__ = "grace_period_log"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    granted_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    approved_by_manager_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    extension_hours = Column(Float, nullable=False)
    quarter = Column(String(10), nullable=False, comment="e.g. 2026-Q2")
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# ─── Lead Source Master ────────────────────────────────────────────────────────
class LeadSourceMaster(Base):
    __tablename__ = "lead_source_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    default_followup_channel = Column(String(50), nullable=True)  # call/whatsapp/email
    daily_intake_cap = Column(Integer, nullable=True)
    weekly_intake_cap = Column(Integer, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Lead For Master ───────────────────────────────────────────────────────────
class LeadForMaster(Base):
    __tablename__ = "lead_for_master"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Email Templates ──────────────────────────────────────────────────────────
class EmailTemplate(Base):
    __tablename__ = "email_templates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body_html = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── WhatsApp Templates ───────────────────────────────────────────────────────
class WhatsAppTemplate(Base):
    __tablename__ = "whatsapp_templates"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category = Column(String(100), nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Role Permissions ─────────────────────────────────────────────────────────
class RolePermission(Base):
    __tablename__ = "role_permissions"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role = Column(String(50), nullable=False)
    module = Column(String(100), nullable=False)
    can_view = Column(Boolean, default=False)
    can_add = Column(Boolean, default=False)
    can_edit = Column(Boolean, default=False)
    can_delete = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    __table_args__ = (UniqueConstraint("role", "module", name="uq_role_module"),)

# ─── Menu Assignments ─────────────────────────────────────────────────────────
class MenuAssignment(Base):
    __tablename__ = "menu_assignments"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role = Column(String(50), nullable=False)
    menu_key = Column(String(100), nullable=False)
    is_visible = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    __table_args__ = (UniqueConstraint("role", "menu_key", name="uq_menu_role_key"),)

# ─── Contacts ─────────────────────────────────────────────────────────────────
class Contact(Base):
    __tablename__ = "contacts"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_source_id = Column(UUID(as_uuid=True), ForeignKey("lead_source_master.id"), nullable=True)
    lead_for_id = Column(UUID(as_uuid=True), ForeignKey("lead_for_master.id"), nullable=True)
    lead_priority = Column(String(20), default="Medium")
    lead_type = Column(String(20), default="self_sourced")
    contact_person = Column(String(255), nullable=False)
    company_name = Column(String(255), nullable=True)
    mobile = Column(String(20), nullable=False)
    whatsapp = Column(String(20), nullable=True)
    email = Column(String(255), nullable=True)
    address = Column(Text, nullable=True)
    country = Column(String(100), nullable=True)
    state = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)
    pincode = Column(String(20), nullable=True)
    reference_person = Column(String(255), nullable=True)
    reference_mobile = Column(String(20), nullable=True)
    business_card_path = Column(String(500), nullable=True)
    email_template_id = Column(UUID(as_uuid=True), ForeignKey("email_templates.id"), nullable=True)
    whatsapp_template_id = Column(UUID(as_uuid=True), ForeignKey("whatsapp_templates.id"), nullable=True)
    lead_status = Column(String(30), default="Open")
    allocated_to_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    added_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    opted_out = Column(Boolean, default=False)
    is_deleted = Column(Boolean, default=False)
    timezone = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Follow-ups ───────────────────────────────────────────────────────────────
class FollowUp(Base):
    __tablename__ = "followups"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=False)
    reporting_details = Column(Text, nullable=False)
    status = Column(String(50), nullable=False)
    lead_status = Column(String(30), nullable=False)
    next_followup_date = Column(DateTime(timezone=True), nullable=True)
    email_template_id = Column(UUID(as_uuid=True), ForeignKey("email_templates.id"), nullable=True)
    whatsapp_template_id = Column(UUID(as_uuid=True), ForeignKey("whatsapp_templates.id"), nullable=True)
    performed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_overdue = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Callback Schedules ───────────────────────────────────────────────────────
class CallbackSchedule(Base):
    __tablename__ = "callback_schedules"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=False)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    reminder_sent = Column(Boolean, default=False)
    acknowledged = Column(Boolean, default=False)
    outcome = Column(String(50), nullable=True)
    miss_reason = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Task Category ────────────────────────────────────────────────────────────
class TaskCategory(Base):
    __tablename__ = "task_categories"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Task Label ───────────────────────────────────────────────────────────────
class TaskLabel(Base):
    __tablename__ = "task_labels"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), nullable=False, unique=True)
    color = Column(String(20), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Tasks ────────────────────────────────────────────────────────────────────
class Task(Base):
    __tablename__ = "tasks"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    category_id = Column(UUID(as_uuid=True), ForeignKey("task_categories.id"), nullable=True)
    contact_id = Column(UUID(as_uuid=True), ForeignKey("contacts.id"), nullable=True)
    start_date = Column(DateTime(timezone=True), nullable=False)
    due_date = Column(DateTime(timezone=True), nullable=True)
    without_due_date = Column(Boolean, default=False)
    assigned_to_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    label_id = Column(UUID(as_uuid=True), ForeignKey("task_labels.id"), nullable=True)
    description = Column(Text, nullable=True)
    status = Column(String(30), default="Incomplete")
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

# ─── Score Override Log ───────────────────────────────────────────────────────
class ScoreOverrideLog(Base):
    __tablename__ = "score_override_log"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lead_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    changed_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    old_score = Column(Integer, nullable=False)
    new_score = Column(Integer, nullable=False)
    reason = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Merge Audit Log ──────────────────────────────────────────────────────────
class MergeAuditLog(Base):
    __tablename__ = "merge_audit_log"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    primary_id = Column(UUID(as_uuid=True), ForeignKey("leads.id"), nullable=False)
    secondary_id = Column(UUID(as_uuid=True), nullable=False)
    merged_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    fields_carried_over = Column(JSONB, nullable=False)
    approval_note = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Agent Performance Scores ─────────────────────────────────────────────────
class AgentPerformanceScore(Base):
    __tablename__ = "agent_performance_scores"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    week_start = Column(DateTime(timezone=True), nullable=False)
    contact_rate = Column(Float, default=0.0)
    conversion_rate = Column(Float, default=0.0)
    avg_time_to_first_contact_mins = Column(Float, default=0.0)
    sla_breach_count = Column(Integer, default=0)
    followup_compliance_pct = Column(Float, default=0.0)
    composite_score = Column(Float, default=0.0)
    routing_weight = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

# ─── Leave Calendar ───────────────────────────────────────────────────────────
class LeaveCalendar(Base):
    __tablename__ = "leave_calendar"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    leave_start = Column(DateTime(timezone=True), nullable=False)
    leave_end = Column(DateTime(timezone=True), nullable=False)
    approved_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    is_approved = Column(Boolean, default=False)
    is_retroactive = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
