"""
app/engines/sla_engine.py
─────────────────────────
SLA Engine — Two Independent Clocks per Lead
============================================

CLOCK 1 — Age Clock:
    Stored on Lead.age_clock (last meaningful contact timestamp).
    Resets whenever an activity log with is_meaningful_contact=True is added.
    Breach threshold: 72 hours since last meaningful contact.

CLOCK 2 — SLA Clock:
    Stored on Lead.sla_deadline (absolute UTC deadline).
    Set by set_sla_deadline() when a lead enters a new stage.
    Deadline = stage_entry_time + SLARule.max_hours for that stage+type.
    Breach detected when sla_deadline < now AND sla_breached=False.

State changes:
    - Always append to LeadActivityLog (never overwrite).
    - Never hard-delete any record.
    - Trigger escalation notifications via notifications module.
"""

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from loguru import logger
from sqlalchemy import select, and_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Lead,
    LeadType,
    LeadStatus,
    SLARule,
    GracePeriodLog,
    LeadActivityLog,
    ActivityType,
)
from app.config import settings


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def _current_quarter_label(dt: datetime) -> str:
    """Return ISO quarter label like '2024-Q1' for rate-limiting grace periods."""
    quarter = (dt.month - 1) // 3 + 1
    return f"{dt.year}-Q{quarter}"


async def _log_activity(
    db: AsyncSession,
    lead_id: UUID,
    activity_type: ActivityType,
    description: str,
    activity_metadata: Optional[dict] = None,
    performed_by_id: Optional[UUID] = None,
) -> None:
    """
    Append-only activity log writer.
    Every state change in the SLA engine goes through here.
    """
    entry = LeadActivityLog(
        lead_id=lead_id,
        activity_type=activity_type,
        performed_by_id=performed_by_id,
        description=description,
        activity_activity_metadata=metadata or {},
        is_meaningful_contact=False,  # SLA engine events are system events
    )
    db.add(entry)
    # Flush so the PK is populated — commit happens at the caller level
    await db.flush()


# ─── Core SLA Clock ───────────────────────────────────────────────────────────


async def set_sla_deadline(
    lead_id: UUID,
    stage: str,
    lead_type: str,
    db: AsyncSession,
) -> Optional[datetime]:
    """
    Look up the SLARule for (stage, lead_type) and set lead.sla_deadline.

    Resolution order:
        1. Exact match on stage + lead_type
        2. stage + NULL lead_type (applies to all types)
        3. No rule found → deadline left unchanged, returns None

    Returns the deadline that was set, or None if no rule matched.
    """
    try:
        # Try exact match first
        result = await db.execute(
            select(SLARule).where(
                and_(
                    SLARule.stage == stage,
                    SLARule.lead_type == lead_type,
                    SLARule.is_active.is_(True),
                )
            )
        )
        rule = result.scalar_one_or_none()

        # Fallback: generic rule (NULL lead_type)
        if rule is None:
            result = await db.execute(
                select(SLARule).where(
                    and_(
                        SLARule.stage == stage,
                        SLARule.lead_type.is_(None),
                        SLARule.is_active.is_(True),
                    )
                )
            )
            rule = result.scalar_one_or_none()

        if rule is None:
            logger.warning(
                f"⚠️  No SLA rule found for stage='{stage}', lead_type='{lead_type}'. "
                f"Deadline not set for lead {lead_id}."
            )
            return None

        deadline = _utcnow() + timedelta(hours=rule.max_hours)

        await db.execute(
            Lead.__table__.update()
            .where(Lead.id == lead_id)
            .values(
                sla_deadline=deadline,
                sla_breached=False,  # Reset breach flag on stage change
                sla_breached_at=None,
            )
        )

        logger.info(
            f"⏱️  SLA deadline set for lead {lead_id}: "
            f"stage='{stage}', type='{lead_type}', "
            f"max_hours={rule.max_hours}, deadline={deadline.isoformat()}"
        )
        return deadline

    except Exception as exc:
        logger.error(f"❌ set_sla_deadline failed for lead {lead_id}: {exc}")
        raise


# ─── Breach Detection — Called by Celery Beat ────────────────────────────────


async def check_sla_breaches(db: AsyncSession) -> int:
    """
    Celery Beat schedule: every 5 minutes.

    Finds all ACTIVE leads where:
        - sla_deadline < now()
        - sla_breached = False

    For each:
        1. Sets sla_breached=True + sla_breached_at=now
        2. Appends SLA_BREACHED activity log
        3. Triggers escalation

    Returns the count of leads processed.
    """
    now = _utcnow()
    breach_count = 0

    try:
        result = await db.execute(
            select(Lead).where(
                and_(
                    Lead.sla_deadline < now,
                    Lead.sla_breached.is_(False),
                    Lead.status == LeadStatus.ACTIVE,
                    Lead.sla_deadline.isnot(None),
                )
            )
        )
        breached_leads = result.scalars().all()

        if not breached_leads:
            logger.debug("✅ check_sla_breaches: no new breaches detected.")
            return 0

        logger.warning(f"🚨 check_sla_breaches: {len(breached_leads)} SLA breach(es) detected.")

        for lead in breached_leads:
            try:
                # Mark breach
                await db.execute(
                    Lead.__table__.update()
                    .where(Lead.id == lead.id)
                    .values(sla_breached=True, sla_breached_at=now)
                )

                # Log to activity trail
                await _log_activity(
                    db=db,
                    lead_id=lead.id,
                    activity_type=ActivityType.SLA_BREACHED,
                    description=(
                        f"SLA deadline breached. Stage='{lead.stage}', "
                        f"Deadline was {lead.sla_deadline.isoformat() if lead.sla_deadline else 'N/A'}."
                    ),
                    activity_metadata={
                        "stage": lead.stage,
                        "lead_type": lead.lead_type.value if lead.lead_type else None,
                        "sla_deadline": lead.sla_deadline.isoformat() if lead.sla_deadline else None,
                        "breach_detected_at": now.isoformat(),
                    },
                )

                # Trigger escalation (fire-and-forget; errors are caught inside)
                await trigger_escalation(
                    lead_id=lead.id,
                    breach_type="sla",
                    db=db,
                )

                breach_count += 1
                logger.info(f"🚨 SLA breach processed for lead {lead.id}")

            except Exception as inner_exc:
                logger.error(
                    f"❌ Failed to process SLA breach for lead {lead.id}: {inner_exc}"
                )
                # Continue processing other leads even if one fails
                continue

        await db.commit()
        logger.info(f"✅ check_sla_breaches complete: {breach_count} leads updated.")
        return breach_count

    except Exception as exc:
        await db.rollback()
        logger.error(f"❌ check_sla_breaches fatal error: {exc}")
        raise


async def check_age_breaches(db: AsyncSession) -> int:
    """
    Celery Beat schedule: every 30 minutes.

    Finds all ACTIVE leads where:
        - age_clock < (now - 72 hours)  — last meaningful contact was >72h ago
        - age_breached = False

    For each:
        1. Sets age_breached=True + age_breached_at=now
        2. Appends AGE_BREACHED activity log
        3. Triggers escalation

    Returns count of leads processed.
    """
    now = _utcnow()
    age_threshold = now - timedelta(hours=72)
    breach_count = 0

    try:
        result = await db.execute(
            select(Lead).where(
                and_(
                    Lead.age_clock < age_threshold,
                    Lead.age_breached.is_(False),
                    Lead.status == LeadStatus.ACTIVE,
                    Lead.age_clock.isnot(None),
                )
            )
        )
        aged_leads = result.scalars().all()

        if not aged_leads:
            logger.debug("✅ check_age_breaches: no new age breaches.")
            return 0

        logger.warning(f"⏳ check_age_breaches: {len(aged_leads)} age breach(es) detected.")

        for lead in aged_leads:
            try:
                hours_since_contact = (
                    (now - lead.age_clock).total_seconds() / 3600
                    if lead.age_clock
                    else None
                )

                await db.execute(
                    Lead.__table__.update()
                    .where(Lead.id == lead.id)
                    .values(age_breached=True, age_breached_at=now)
                )

                await _log_activity(
                    db=db,
                    lead_id=lead.id,
                    activity_type=ActivityType.AGE_BREACHED,
                    description=(
                        f"Age breach: no meaningful contact for "
                        f"{hours_since_contact:.1f}h (threshold=72h)."
                    ),
                    activity_metadata={
                        "age_clock": lead.age_clock.isoformat() if lead.age_clock else None,
                        "hours_since_contact": round(hours_since_contact, 2) if hours_since_contact else None,
                        "threshold_hours": 72,
                        "breach_detected_at": now.isoformat(),
                    },
                )

                await trigger_escalation(
                    lead_id=lead.id,
                    breach_type="age",
                    db=db,
                )

                breach_count += 1
                logger.info(f"⏳ Age breach processed for lead {lead.id}")

            except Exception as inner_exc:
                logger.error(
                    f"❌ Failed to process age breach for lead {lead.id}: {inner_exc}"
                )
                continue

        await db.commit()
        logger.info(f"✅ check_age_breaches complete: {breach_count} leads updated.")
        return breach_count

    except Exception as exc:
        await db.rollback()
        logger.error(f"❌ check_age_breaches fatal error: {exc}")
        raise


async def check_paid_lead_flagging(db: AsyncSession) -> int:
    """
    Celery Beat schedule: every 1 minute.

    Business rule for PAID leads in 'New' stage:
        - Flag as yellow (pipeline warning) if created > 5 min ago and not assigned.
        - Flag as RED (paid_lead_flagged=True) if created > 60 min ago and not assigned.

    Returns count of leads that were red-flagged in this run.
    """
    now = _utcnow()
    five_min_ago = now - timedelta(minutes=settings.PAID_LEAD_SLA_MINUTES)        # 5 min
    sixty_min_ago = now - timedelta(minutes=settings.PAID_LEAD_AUTO_FLAG_MINUTES)  # 60 min
    flagged_count = 0

    try:
        # Find paid leads in New stage that are unassigned and not yet red-flagged
        result = await db.execute(
            select(Lead).where(
                and_(
                    Lead.lead_type == LeadType.PAID,
                    Lead.stage == "New",
                    Lead.assigned_agent_id.is_(None),
                    Lead.paid_lead_flagged.is_(False),
                    Lead.status == LeadStatus.ACTIVE,
                )
            )
        )
        unassigned_paid = result.scalars().all()

        if not unassigned_paid:
            logger.debug("✅ check_paid_lead_flagging: no unassigned paid leads.")
            return 0

        for lead in unassigned_paid:
            try:
                age_minutes = (now - lead.created_at).total_seconds() / 60

                if age_minutes > settings.PAID_LEAD_AUTO_FLAG_MINUTES:
                    # RED FLAG — over 60 minutes unassigned
                    await db.execute(
                        Lead.__table__.update()
                        .where(Lead.id == lead.id)
                        .values(paid_lead_flagged=True, paid_lead_flagged_at=now)
                    )
                    await _log_activity(
                        db=db,
                        lead_id=lead.id,
                        activity_type=ActivityType.SLA_BREACHED,
                        description=(
                            f"Paid lead RED FLAG: unassigned for {age_minutes:.1f} min "
                            f"(threshold={settings.PAID_LEAD_AUTO_FLAG_MINUTES} min)."
                        ),
                        activity_metadata={
                            "flag_color": "red",
                            "age_minutes": round(age_minutes, 1),
                            "flagged_at": now.isoformat(),
                        },
                    )
                    flagged_count += 1
                    logger.warning(
                        f"🔴 Paid lead {lead.id} red-flagged: "
                        f"unassigned for {age_minutes:.1f} min."
                    )

                elif age_minutes > settings.PAID_LEAD_SLA_MINUTES:
                    # YELLOW WARNING — over 5 minutes unassigned (log only, no hard flag)
                    await _log_activity(
                        db=db,
                        lead_id=lead.id,
                        activity_type=ActivityType.SLA_BREACHED,
                        description=(
                            f"Paid lead YELLOW WARNING: unassigned for {age_minutes:.1f} min "
                            f"(threshold={settings.PAID_LEAD_SLA_MINUTES} min)."
                        ),
                        activity_metadata={
                            "flag_color": "yellow",
                            "age_minutes": round(age_minutes, 1),
                            "flagged_at": now.isoformat(),
                        },
                    )
                    logger.info(
                        f"🟡 Paid lead {lead.id} yellow warning: "
                        f"unassigned for {age_minutes:.1f} min."
                    )

            except Exception as inner_exc:
                logger.error(
                    f"❌ Failed to flag paid lead {lead.id}: {inner_exc}"
                )
                continue

        await db.commit()
        logger.info(f"✅ check_paid_lead_flagging complete: {flagged_count} red-flagged.")
        return flagged_count

    except Exception as exc:
        await db.rollback()
        logger.error(f"❌ check_paid_lead_flagging fatal error: {exc}")
        raise


# ─── Escalation ───────────────────────────────────────────────────────────────


async def trigger_escalation(
    lead_id: UUID,
    breach_type: str,
    db: AsyncSession,
) -> None:
    """
    Check SLARule escalation thresholds and notify appropriate recipients.

    breach_type: 'sla' | 'age'

    Escalation levels (sourced from SLARule):
        - escalation_agent_hours   → notify assigned agent
        - escalation_tl_hours      → notify Team Lead
        - escalation_manager_hours → notify Manager

    Calls send_escalation_notification from notifications module.
    Errors are logged but never raised — escalation must never block pipeline.
    """
    try:
        # Fetch the lead with its stage and type
        result = await db.execute(select(Lead).where(Lead.id == lead_id))
        lead = result.scalar_one_or_none()
        if lead is None:
            logger.warning(f"trigger_escalation: lead {lead_id} not found.")
            return

        # Get matching SLA rule for escalation thresholds
        rule_result = await db.execute(
            select(SLARule).where(
                and_(
                    SLARule.stage == lead.stage,
                    SLARule.is_active.is_(True),
                )
            )
        )
        rule = rule_result.scalar_one_or_none()

        now = _utcnow()

        # Determine how long the breach has been active
        if breach_type == "sla" and lead.sla_breached_at:
            breach_hours = (now - lead.sla_breached_at).total_seconds() / 3600
        elif breach_type == "age" and lead.age_breached_at:
            breach_hours = (now - lead.age_breached_at).total_seconds() / 3600
        else:
            breach_hours = 0.0

        # Lazy import to avoid circular dependency
        from app.automation.notifications import send_escalation_notification

        # Level 1: Agent notification (immediate on breach)
        if lead.assigned_agent_id:
            if rule is None or (rule.escalation_agent_hours is not None and breach_hours >= 0):
                try:
                    await send_escalation_notification(
                        lead_id=lead_id,
                        level="agent",
                        recipient_id=lead.assigned_agent_id,
                        db=db,
                    )
                    logger.info(f"📣 Escalation → agent {lead.assigned_agent_id} for lead {lead_id}")
                except Exception as notify_exc:
                    logger.error(f"⚠️  Agent escalation notification failed: {notify_exc}")

        # Level 2: TL notification (after escalation_tl_hours)
        if lead.assigned_tl_id and rule and rule.escalation_tl_hours is not None:
            if breach_hours >= rule.escalation_tl_hours:
                try:
                    await send_escalation_notification(
                        lead_id=lead_id,
                        level="tl",
                        recipient_id=lead.assigned_tl_id,
                        db=db,
                    )
                    logger.info(f"📣 Escalation → TL {lead.assigned_tl_id} for lead {lead_id}")
                except Exception as notify_exc:
                    logger.error(f"⚠️  TL escalation notification failed: {notify_exc}")

        # Level 3: Manager notification (after escalation_manager_hours)
        # We don't store a dedicated manager_id on lead — look up via team
        if rule and rule.escalation_manager_hours is not None:
            if breach_hours >= rule.escalation_manager_hours:
                logger.info(
                    f"📣 Manager escalation threshold reached for lead {lead_id} "
                    f"after {breach_hours:.1f}h. Manager lookup deferred to notifications layer."
                )
                # The notifications module handles manager resolution via team hierarchy

    except Exception as exc:
        # Never crash the caller — escalation is best-effort
        logger.error(f"❌ trigger_escalation failed for lead {lead_id}: {exc}")


# ─── Grace Period ─────────────────────────────────────────────────────────────


async def grant_grace_period(
    lead_id: UUID,
    extension_hours: float,
    granted_by_id: UUID,
    manager_approved: bool,
    db: AsyncSession,
    reason: Optional[str] = None,
    approved_by_manager_id: Optional[UUID] = None,
) -> datetime:
    """
    Extend the SLA deadline for a lead by extension_hours.

    Rate limit:
        - Max 1 grace period per lead per quarter WITHOUT manager approval.
        - With manager_approved=True, bypass is allowed.

    Raises:
        ValueError — if quota exceeded and no manager approval.
        LookupError — if lead not found.

    Returns the new sla_deadline.
    """
    now = _utcnow()
    quarter = _current_quarter_label(now)

    # Fetch lead
    result = await db.execute(select(Lead).where(Lead.id == lead_id))
    lead = result.scalar_one_or_none()
    if lead is None:
        raise LookupError(f"Lead {lead_id} not found.")

    # Rate-limit check
    if not manager_approved and lead.grace_period_count_this_quarter >= 1:
        raise ValueError(
            f"Grace period quota exceeded for lead {lead_id} in {quarter}. "
            f"Manager approval required to grant additional extension."
        )

    # Validate extension_hours
    if extension_hours <= 0:
        raise ValueError(f"extension_hours must be positive, got {extension_hours}.")

    # Compute new deadline
    current_deadline = lead.sla_deadline or now
    new_deadline = current_deadline + timedelta(hours=extension_hours)

    # Update lead
    await db.execute(
        Lead.__table__.update()
        .where(Lead.id == lead_id)
        .values(
            sla_deadline=new_deadline,
            grace_period_count_this_quarter=lead.grace_period_count_this_quarter + 1,
            grace_period_last_granted_at=now,
        )
    )

    # Persist grace period log
    log_entry = GracePeriodLog(
        lead_id=lead_id,
        granted_by_id=granted_by_id,
        approved_by_manager_id=approved_by_manager_id,
        extension_hours=extension_hours,
        quarter=quarter,
        reason=reason or "No reason provided",
    )
    db.add(log_entry)

    # Activity log
    await _log_activity(
        db=db,
        lead_id=lead_id,
        activity_type=ActivityType.GRACE_PERIOD_GRANTED,
        description=(
            f"Grace period granted: +{extension_hours}h extension. "
            f"New deadline: {new_deadline.isoformat()}. "
            f"Manager approved: {manager_approved}."
        ),
        activity_metadata={
            "extension_hours": extension_hours,
            "old_deadline": current_deadline.isoformat(),
            "new_deadline": new_deadline.isoformat(),
            "quarter": quarter,
            "manager_approved": manager_approved,
            "approved_by_manager_id": str(approved_by_manager_id) if approved_by_manager_id else None,
            "reason": reason,
        },
        performed_by_id=granted_by_id,
    )

    await db.commit()
    logger.info(
        f"✅ Grace period granted for lead {lead_id}: "
        f"+{extension_hours}h, new deadline={new_deadline.isoformat()}"
    )
    return new_deadline
