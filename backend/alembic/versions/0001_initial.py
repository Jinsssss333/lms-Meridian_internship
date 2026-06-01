"""
Initial Alembic migration — creates all LMS tables.
Generated from SQLAlchemy models via: alembic revision --autogenerate

Tables created:
  teams, users, leads, blacklist, lead_activity_log, pipeline_events,
  enrichment_queue, fuzzy_match_review, commission_splits, sla_rules,
  grace_period_log, assignment_events, webhook_endpoints,
  webhook_delivery_log, import_batches

Custom indexes on high-volume columns (email, phone, status, etc.)
are created explicitly using raw SQL to guarantee optimal index types.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# Revision identifiers
revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── ENUM TYPES ──────────────────────────────────────────────────────────────
    leadstatus = postgresql.ENUM(
        'Active', 'Archived', 'Blacklisted', 'Terminated', 'Recycling',
        name='leadstatus'
    )
    leadtype = postgresql.ENUM('paid', 'self_sourced', name='leadtype')
    leadscoretier = postgresql.ENUM('hot', 'warm', 'cold', name='leadscoretier')
    contactpreference = postgresql.ENUM('call', 'whatsapp', 'email', 'sms', name='contactpreference')
    userrole = postgresql.ENUM('Agent', 'TL', 'Manager', 'Admin', name='userrole')
    crmstatus = postgresql.ENUM('pending', 'synced', 'failed', 'skipped', name='crmsyncstatus')
    pipelinestatus = postgresql.ENUM(
        'raw', 'cleaning', 'enrichment_needed', 'fuzzy_flagged', 'ready', 'assigned', 'rejected',
        name='pipelinestatus'
    )
    activitytype = postgresql.ENUM(
        'call_logged', 'email_sent', 'sms_sent', 'whatsapp_sent', 'stage_changed',
        'note_added', 'assigned', 'reassigned', 'sla_breached', 'age_breached',
        'opt_out', 'status_changed', 'scored', 'pipeline_event', 'lock_acquired',
        'lock_released', 'webhook_fired', 'grace_period_granted', 'collaborator_added',
        name='activitytype'
    )
    webhookevent = postgresql.ENUM(
        'lead.created', 'lead.updated', 'lead.assigned', 'lead.stage_changed',
        'lead.closed', 'lead.sla_breached', 'lead.age_breached', 'lead.opt_out',
        'lead.ready_for_assignment',
        name='webhookevent'
    )

    for enum in [leadstatus, leadtype, leadscoretier, contactpreference,
                 userrole, crmstatus, pipelinestatus, activitytype, webhookevent]:
        enum.create(op.get_bind(), checkfirst=True)

    # ── TEAMS ───────────────────────────────────────────────────────────────────
    op.create_table(
        'teams',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('tl_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name'),
    )

    # ── USERS ───────────────────────────────────────────────────────────────────
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=False),
        sa.Column('last_name', sa.String(100), nullable=False),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('hashed_password', sa.String(255), nullable=False),
        sa.Column('role', userrole, nullable=False),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('team_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('max_active_leads', sa.Integer, nullable=False, server_default='50'),
        sa.Column('current_active_leads', sa.Integer, nullable=False, server_default='0'),
        sa.Column('weighted_share', sa.Float, nullable=False, server_default='0.0'),
        sa.Column('refresh_token', sa.Text, nullable=True),
        sa.Column('last_login_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email'),
        sa.ForeignKeyConstraint(['team_id'], ['teams.id']),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    op.create_index('ix_users_role_active', 'users', ['role', 'is_active'])

    # Add FK from teams.tl_id -> users.id (after users table exists)
    op.create_foreign_key('fk_teams_tl_id', 'teams', 'users', ['tl_id'], ['id'])

    # ── BLACKLIST ────────────────────────────────────────────────────────────────
    op.create_table(
        'blacklist',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('reason', sa.Text, nullable=True),
        sa.Column('blacklisted_by', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('phone'),
        sa.UniqueConstraint('email'),
        sa.CheckConstraint('phone IS NOT NULL OR email IS NOT NULL', name='ck_blacklist_phone_or_email'),
        sa.ForeignKeyConstraint(['blacklisted_by'], ['users.id']),
    )
    op.create_index('ix_blacklist_phone', 'blacklist', ['phone'])
    op.create_index('ix_blacklist_email', 'blacklist', ['email'])

    # ── LEADS ───────────────────────────────────────────────────────────────────
    op.create_table(
        'leads',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('first_name', sa.String(100), nullable=False),
        sa.Column('last_name', sa.String(100), nullable=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('phone', sa.String(20), nullable=True),
        sa.Column('lead_source', sa.String(255), nullable=True),
        sa.Column('first_touch_source', sa.String(255), nullable=True),
        sa.Column('last_touch_source', sa.String(255), nullable=True),
        sa.Column('lead_type', leadtype, nullable=False, server_default='self_sourced'),
        sa.Column('utm_source', sa.String(255), nullable=True),
        sa.Column('utm_medium', sa.String(255), nullable=True),
        sa.Column('utm_campaign', sa.String(255), nullable=True),
        sa.Column('lead_score', sa.Integer, nullable=False, server_default='0'),
        sa.Column('lead_score_tier', leadscoretier, nullable=True),
        sa.Column('score_breakdown', postgresql.JSONB, nullable=True),
        sa.Column('status', leadstatus, nullable=False, server_default='Active'),
        sa.Column('pipeline_status', pipelinestatus, nullable=False, server_default='raw'),
        sa.Column('stage', sa.String(100), nullable=True, server_default='New'),
        sa.Column('previous_stage', sa.String(100), nullable=True),
        sa.Column('consent_timestamp', sa.DateTime(timezone=True), nullable=True),
        sa.Column('consent_channel', sa.String(100), nullable=True),
        sa.Column('consent_text', sa.Text, nullable=True),
        sa.Column('opted_out', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('opted_out_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('opted_out_channel', sa.String(50), nullable=True),
        sa.Column('dnd_registered', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('contact_preference', contactpreference, nullable=True),
        sa.Column('preferred_contact_window', sa.String(100), nullable=True),
        sa.Column('crm_sync_status', crmstatus, nullable=False, server_default='pending'),
        sa.Column('crm_lead_id', sa.String(255), nullable=True),
        sa.Column('crm_synced_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('assigned_agent_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('primary_owner_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('secondary_collaborator_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('assigned_tl_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('age_clock', sa.DateTime(timezone=True), nullable=True),
        sa.Column('sla_deadline', sa.DateTime(timezone=True), nullable=True),
        sa.Column('sla_breached', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('sla_breached_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('age_breached', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('age_breached_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('paid_lead_flagged', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('paid_lead_flagged_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('grace_period_count_this_quarter', sa.Integer, nullable=False, server_default='0'),
        sa.Column('grace_period_last_granted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('contact_lock_status', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('contact_lock_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('contact_lock_holder_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('tags', postgresql.JSONB, nullable=True),
        sa.Column('extra_data', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email', name='uq_leads_email'),
        sa.UniqueConstraint('phone', name='uq_leads_phone'),
        sa.ForeignKeyConstraint(['assigned_agent_id'], ['users.id']),
        sa.ForeignKeyConstraint(['primary_owner_id'], ['users.id']),
        sa.ForeignKeyConstraint(['secondary_collaborator_id'], ['users.id']),
        sa.ForeignKeyConstraint(['assigned_tl_id'], ['users.id']),
        sa.ForeignKeyConstraint(['contact_lock_holder_id'], ['users.id']),
    )

    # Critical performance indexes for 25L row scale
    op.create_index('ix_leads_email', 'leads', ['email'])
    op.create_index('ix_leads_phone', 'leads', ['phone'])
    op.create_index('ix_leads_status', 'leads', ['status'])
    op.create_index('ix_leads_stage', 'leads', ['stage'])
    op.create_index('ix_leads_assigned_agent', 'leads', ['assigned_agent_id'])
    op.create_index('ix_leads_sla_breached', 'leads', ['sla_breached'])
    op.create_index('ix_leads_pipeline_status', 'leads', ['pipeline_status'])
    op.create_index('ix_leads_created_at', 'leads', ['created_at'])
    op.create_index('ix_leads_lead_type_score', 'leads', ['lead_type', 'lead_score'])
    op.create_index('ix_leads_opted_out', 'leads', ['opted_out'])

    # ── SLA RULES ────────────────────────────────────────────────────────────────
    op.create_table(
        'sla_rules',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('stage', sa.String(100), nullable=False),
        sa.Column('lead_type', leadtype, nullable=True),
        sa.Column('max_hours', sa.Float, nullable=False),
        sa.Column('escalation_agent_hours', sa.Float, nullable=True),
        sa.Column('escalation_tl_hours', sa.Float, nullable=True),
        sa.Column('escalation_manager_hours', sa.Float, nullable=True),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('stage', 'lead_type', name='uq_sla_stage_type'),
    )

    # ── LEAD ACTIVITY LOG ─────────────────────────────────────────────────────────
    op.create_table(
        'lead_activity_log',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('activity_type', activitytype, nullable=False),
        sa.Column('performed_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('metadata', postgresql.JSONB, nullable=True),
        sa.Column('is_meaningful_contact', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
        sa.ForeignKeyConstraint(['performed_by_id'], ['users.id']),
    )
    op.create_index('ix_activity_lead_id', 'lead_activity_log', ['lead_id'])
    op.create_index('ix_activity_type', 'lead_activity_log', ['activity_type'])
    op.create_index('ix_activity_created', 'lead_activity_log', ['created_at'])

    # ── PIPELINE EVENTS ───────────────────────────────────────────────────────────
    op.create_table(
        'pipeline_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('step_name', sa.String(100), nullable=False),
        sa.Column('step_result', sa.String(50), nullable=False),
        sa.Column('details', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
    )

    # ── ENRICHMENT QUEUE ──────────────────────────────────────────────────────────
    op.create_table(
        'enrichment_queue',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('missing_fields', postgresql.JSONB, nullable=False),
        sa.Column('enrichment_attempts', sa.Integer, nullable=False, server_default='0'),
        sa.Column('last_attempt_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
    )

    # ── FUZZY MATCH REVIEW ────────────────────────────────────────────────────────
    op.create_table(
        'fuzzy_match_review',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id_a', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id_b', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('match_score', sa.Float, nullable=False),
        sa.Column('match_fields', postgresql.JSONB, nullable=True),
        sa.Column('reviewed', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('review_action', sa.String(50), nullable=True),
        sa.Column('reviewed_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id_a'], ['leads.id']),
        sa.ForeignKeyConstraint(['lead_id_b'], ['leads.id']),
        sa.ForeignKeyConstraint(['reviewed_by_id'], ['users.id']),
    )

    # ── COMMISSION SPLITS ─────────────────────────────────────────────────────────
    op.create_table(
        'commission_splits',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('primary_agent_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('secondary_agent_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('primary_percentage', sa.Float, nullable=False),
        sa.Column('secondary_percentage', sa.Float, nullable=False),
        sa.Column('agreed_by_manager_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
        sa.ForeignKeyConstraint(['primary_agent_id'], ['users.id']),
        sa.ForeignKeyConstraint(['secondary_agent_id'], ['users.id']),
        sa.ForeignKeyConstraint(['agreed_by_manager_id'], ['users.id']),
        sa.CheckConstraint(
            'primary_percentage + secondary_percentage = 100',
            name='ck_commission_total_100'
        ),
    )

    # ── GRACE PERIOD LOG ──────────────────────────────────────────────────────────
    op.create_table(
        'grace_period_log',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('granted_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('approved_by_manager_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('extension_hours', sa.Float, nullable=False),
        sa.Column('quarter', sa.String(10), nullable=False),
        sa.Column('reason', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
        sa.ForeignKeyConstraint(['granted_by_id'], ['users.id']),
        sa.ForeignKeyConstraint(['approved_by_manager_id'], ['users.id']),
    )

    # ── ASSIGNMENT EVENTS ─────────────────────────────────────────────────────────
    op.create_table(
        'assignment_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('assigned_to_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('assigned_by', sa.String(50), nullable=False),
        sa.Column('score_tier', leadscoretier, nullable=True),
        sa.Column('routing_reason', sa.Text, nullable=True),
        sa.Column('webhook_fired', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('webhook_payload', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
        sa.ForeignKeyConstraint(['assigned_to_id'], ['users.id']),
    )

    # ── WEBHOOK ENDPOINTS ─────────────────────────────────────────────────────────
    op.create_table(
        'webhook_endpoints',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('url', sa.Text, nullable=False),
        sa.Column('secret', sa.String(255), nullable=True),
        sa.Column('events', postgresql.JSONB, nullable=False),
        sa.Column('is_active', sa.Boolean, nullable=False, server_default='true'),
        sa.Column('created_by_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['created_by_id'], ['users.id']),
    )

    # ── WEBHOOK DELIVERY LOG ──────────────────────────────────────────────────────
    op.create_table(
        'webhook_delivery_log',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('endpoint_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('lead_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('event_type', webhookevent, nullable=False),
        sa.Column('payload', postgresql.JSONB, nullable=False),
        sa.Column('response_status', sa.Integer, nullable=True),
        sa.Column('response_body', sa.Text, nullable=True),
        sa.Column('success', sa.Boolean, nullable=True),
        sa.Column('attempt_count', sa.Integer, nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['endpoint_id'], ['webhook_endpoints.id']),
        sa.ForeignKeyConstraint(['lead_id'], ['leads.id']),
    )

    # ── IMPORT BATCHES ────────────────────────────────────────────────────────────
    op.create_table(
        'import_batches',
        sa.Column('id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('total_rows', sa.Integer, nullable=True),
        sa.Column('processed_rows', sa.Integer, nullable=False, server_default='0'),
        sa.Column('success_rows', sa.Integer, nullable=False, server_default='0'),
        sa.Column('failed_rows', sa.Integer, nullable=False, server_default='0'),
        sa.Column('status', sa.String(50), nullable=False, server_default='queued'),
        sa.Column('error_log', postgresql.JSONB, nullable=True),
        sa.Column('imported_by_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['imported_by_id'], ['users.id']),
    )

    # ── SEED: DEFAULT SLA RULES ───────────────────────────────────────────────────
    op.execute("""
        INSERT INTO sla_rules (id, stage, lead_type, max_hours, escalation_agent_hours, escalation_tl_hours, escalation_manager_hours)
        VALUES
            (gen_random_uuid(), 'New', 'paid', 0.083, 0.083, 1.0, 2.0),
            (gen_random_uuid(), 'New', 'self_sourced', 4.0, 4.0, 8.0, 24.0),
            (gen_random_uuid(), 'Contacted', NULL, 24.0, 24.0, 48.0, 72.0),
            (gen_random_uuid(), 'Interested', NULL, 48.0, 48.0, 72.0, 120.0),
            (gen_random_uuid(), 'Proposal Sent', NULL, 72.0, 72.0, 96.0, 168.0),
            (gen_random_uuid(), 'Negotiation', NULL, 120.0, 120.0, 168.0, 240.0),
            (gen_random_uuid(), 'Follow Up', NULL, 48.0, 48.0, 72.0, 120.0)
    """)


def downgrade() -> None:
    op.drop_table('import_batches')
    op.drop_table('webhook_delivery_log')
    op.drop_table('webhook_endpoints')
    op.drop_table('assignment_events')
    op.drop_table('grace_period_log')
    op.drop_table('commission_splits')
    op.drop_table('fuzzy_match_review')
    op.drop_table('enrichment_queue')
    op.drop_table('pipeline_events')
    op.drop_table('lead_activity_log')
    op.drop_table('sla_rules')
    op.drop_table('leads')
    op.drop_table('blacklist')
    op.drop_foreign_key('fk_teams_tl_id', 'teams', source_schema=None)
    op.drop_table('users')
    op.drop_table('teams')

    for enum_name in [
        'leadstatus', 'leadtype', 'leadscoretier', 'contactpreference',
        'userrole', 'crmsyncstatus', 'pipelinestatus', 'activitytype', 'webhookevent'
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
