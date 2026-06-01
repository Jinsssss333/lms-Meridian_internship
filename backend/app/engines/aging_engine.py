"""
app/engines/aging_engine.py
───────────────────────────
Aging Engine — Age Clock Management
====================================

The "age clock" tracks the last time a lead had MEANINGFUL contact
(is_meaningful_contact=True on a LeadActivityLog row).

Key responsibilities:
    1. reset_age_clock()      → called immediately after meaningful contact is logged.
    2. get_age_since_contact()→ utility to compute elapsed time.
    3. generate_daily_digest()→ aggregates per-TL breach data for 7 AM daily digest email.

Design rules:
    - All reads use SQLAlchemy 2.0 select() syntax.
    - Never mutate history — only UPDATE Lead.age_clock.
    - Loguru for all logging; no print() statements.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from loguru import logger
from sqlalchemy import select, and_, func as sql_func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Lead,
    LeadActivityLog,
    LeadStatus,
    User,
    UserRole,
    ActivityType,
)


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _utcnow() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


# ─── Age Clock Reset ──────────────────────────────────────────────────────────


async def reset_age_clock(lead_id: UUID, db: AsyncSession) -> datetime:
    """
    Reset the age clock for a lead to NOW.

    Called by the activity-log writer whenever an entry is created with
    is_meaningful_contact=True (e.g. a completed call, a WhatsApp reply).

    This operation is idempotent: calling it multiple times within the same
    second is safe — the clock simply stays at the most recent timestamp.

    Returns the new age_clock value.
    """
    now = _utcnow()

    try:
        await db.execute(
            Lead.__table__.update()
            .where(Lead.id == lead_id)
            .values(
                age_clock=now,
                # Reset age breach flag — meaningful contact restarts the countdown
                age_breached=False,
                age_breached_at=None,
            )
        )
        await db.flush()  # Flush within transaction; caller commits

        logger.info(
            f"🕐 Age clock reset for lead {lead_id} → {now.isoformat()}"
        )
        return now

    except Exception as exc:
        logger.error(f"❌ reset_age_clock failed for lead {lead_id}: {exc}")
        raise


# ─── Age Since Contact ────────────────────────────────────────────────────────


async def get_age_since_contact(lead_id: UUID, db: AsyncSession) -> Optional[timedelta]:
    """
    Compute the elapsed time since the last meaningful contact for a lead.

    Returns:
        timedelta — time elapsed since Lead.age_clock.
        None      — if no meaningful contact has ever been logged
                    (age_clock is NULL) or lead not found.

    Note: Uses Lead.age_clock (the field set by reset_age_clock), NOT the
    latest activity log, because age_clock is the authoritative source and
    is faster to query under high load.
    """
    try:
        result = await db.execute(
            select(Lead.age_clock).where(Lead.id == lead_id)
        )
        row = result.one_or_none()

        if row is None:
            logger.warning(f"get_age_since_contact: lead {lead_id} not found.")
            return None

        age_clock = row[0]  # First (and only) column
        if age_clock is None:
            logger.debug(
                f"get_age_since_contact: lead {lead_id} has no age_clock set yet."
            )
            return None

        now = _utcnow()
        # Ensure both are tz-aware for subtraction
        if age_clock.tzinfo is None:
            age_clock = age_clock.replace(tzinfo=timezone.utc)

        elapsed = now - age_clock
        logger.debug(
            f"get_age_since_contact: lead {lead_id} → {elapsed.total_seconds() / 3600:.2f}h "
            f"since last meaningful contact."
        )
        return elapsed

    except Exception as exc:
        logger.error(f"❌ get_age_since_contact failed for lead {lead_id}: {exc}")
        raise


# ─── Daily Digest Generator ───────────────────────────────────────────────────


async def generate_daily_digest(db: AsyncSession) -> List[dict]:
    """
    Generate per-TL digest payload for the 7 AM morning email.

    Called by Celery Beat → send_daily_digest_task.

    For each active TL, produces a dict containing:
        - tl_id, tl_name, tl_email
        - age_breached_leads: list of leads with age_breached=True
        - sla_breached_leads: list of leads with sla_breached=True (assigned to TL's team)
        - hot_uncontacted:    hot leads with no meaningful contact in last 4 hours
        - summary counts

    Returns a list of per-TL digest dicts.
    """
    now = _utcnow()
    four_hours_ago = now - timedelta(hours=4)
    digest = []

    try:
        # Fetch all active TLs
        tl_result = await db.execute(
            select(User).where(
                and_(
                    User.role == UserRole.TL,
                    User.is_active.is_(True),
                )
            )
        )
        team_leads = tl_result.scalars().all()

        if not team_leads:
            logger.info("generate_daily_digest: no active TLs found.")
            return []

        logger.info(
            f"generate_daily_digest: building digests for {len(team_leads)} TL(s)."
        )

        for tl in team_leads:
            try:
                # ── Age-breached leads assigned to this TL ──────────────────
                age_breach_result = await db.execute(
                    select(Lead).where(
                        and_(
                            Lead.assigned_tl_id == tl.id,
                            Lead.age_breached.is_(True),
                            Lead.status == LeadStatus.ACTIVE,
                        )
                    ).order_by(Lead.age_breached_at)
                )
                age_breached_leads = age_breach_result.scalars().all()

                # ── SLA-breached leads assigned to this TL ──────────────────
                sla_breach_result = await db.execute(
                    select(Lead).where(
                        and_(
                            Lead.assigned_tl_id == tl.id,
                            Lead.sla_breached.is_(True),
                            Lead.status == LeadStatus.ACTIVE,
                        )
                    ).order_by(Lead.sla_breached_at)
                )
                sla_breached_leads = sla_breach_result.scalars().all()

                # ── Hot leads with no contact in last 4 hours ───────────────
                from app.models import LeadScoreTier
                hot_uncontacted_result = await db.execute(
                    select(Lead).where(
                        and_(
                            Lead.assigned_tl_id == tl.id,
                            Lead.lead_score_tier == LeadScoreTier.HOT,
                            Lead.status == LeadStatus.ACTIVE,
                            # age_clock < 4h ago OR age_clock is NULL (never contacted)
                            (Lead.age_clock < four_hours_ago) | Lead.age_clock.is_(None),
                        )
                    )
                )
                hot_uncontacted = hot_uncontacted_result.scalars().all()

                def _lead_summary(lead: Lead) -> dict:
                    """Compact serializable summary for digest email."""
                    hours_since = None
                    if lead.age_clock:
                        _ac = lead.age_clock
                        if _ac.tzinfo is None:
                            _ac = _ac.replace(tzinfo=timezone.utc)
                        hours_since = round((now - _ac).total_seconds() / 3600, 1)

                    return {
                        "lead_id": str(lead.id),
                        "lead_name": f"{lead.first_name} {lead.last_name or ''}".strip(),
                        "stage": lead.stage,
                        "score": lead.lead_score,
                        "score_tier": lead.lead_score_tier.value if lead.lead_score_tier else None,
                        "assigned_agent_id": str(lead.assigned_agent_id) if lead.assigned_agent_id else None,
                        "age_clock": lead.age_clock.isoformat() if lead.age_clock else None,
                        "hours_since_contact": hours_since,
                        "sla_deadline": lead.sla_deadline.isoformat() if lead.sla_deadline else None,
                        "sla_breached": lead.sla_breached,
                        "age_breached": lead.age_breached,
                        "lead_type": lead.lead_type.value if lead.lead_type else None,
                    }

                tl_digest = {
                    "tl_id": str(tl.id),
                    "tl_name": f"{tl.first_name} {tl.last_name}",
                    "tl_email": tl.email,
                    "generated_at": now.isoformat(),
                    "summary": {
                        "age_breached_count": len(age_breached_leads),
                        "sla_breached_count": len(sla_breached_leads),
                        "hot_uncontacted_count": len(hot_uncontacted),
                        "total_action_required": (
                            len(age_breached_leads)
                            + len(sla_breached_leads)
                            + len(hot_uncontacted)
                        ),
                    },
                    "age_breached_leads": [_lead_summary(l) for l in age_breached_leads],
                    "sla_breached_leads": [_lead_summary(l) for l in sla_breached_leads],
                    "hot_uncontacted_leads": [_lead_summary(l) for l in hot_uncontacted],
                }

                digest.append(tl_digest)
                logger.info(
                    f"📋 Digest built for TL {tl.email}: "
                    f"{len(age_breached_leads)} age | "
                    f"{len(sla_breached_leads)} SLA | "
                    f"{len(hot_uncontacted)} hot-uncontacted"
                )

            except Exception as tl_exc:
                logger.error(
                    f"❌ Failed to build digest for TL {tl.id} ({tl.email}): {tl_exc}"
                )
                # Continue building other TL digests
                continue

        logger.info(
            f"✅ generate_daily_digest complete: {len(digest)} TL digest(s) generated."
        )
        return digest

    except Exception as exc:
        logger.error(f"❌ generate_daily_digest fatal error: {exc}")
        raise
