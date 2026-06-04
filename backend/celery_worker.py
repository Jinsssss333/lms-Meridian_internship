"""
celery_worker.py
────────────────
Celery Application + Task Definitions
======================================

Entry point for the Celery worker process.

Start worker:
    celery -A celery_worker worker --loglevel=info

Start beat scheduler:
    celery -A celery_worker beat --loglevel=info

Or combined (dev only):
    celery -A celery_worker worker --beat --loglevel=info

Architecture notes:
    - All engine functions are async (SQLAlchemy 2.0 async).
    - Celery tasks are synchronous by default.
    - We use asyncio.run() inside each task to bridge sync→async.
    - nest_asyncio is applied at module level to handle environments
      where an event loop is already running (e.g. Jupyter, some test runners).
    - Task errors are caught, logged, and re-raised for Celery's retry machinery.
"""

import asyncio
import uuid
from typing import Optional

import nest_asyncio
from celery import Celery
from celery.schedules import crontab
from celery.utils.log import get_task_logger
from loguru import logger

# ── Allow asyncio.run() inside existing event loops (e.g. test environments)
nest_asyncio.apply()

# ── Import settings — must happen BEFORE Celery app is created
import sys
import os

# Ensure the backend directory is on the Python path when running worker directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import settings

# ─── Celery Application ───────────────────────────────────────────────────────

app = Celery(
    "lms",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

app.conf.update(
    # Serialization
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,

    # Task behaviour
    task_acks_late=True,           # Acknowledge AFTER completion (safer)
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,  # One task at a time per worker process

    # Result expiry
    result_expires=3600,           # 1 hour

    # Retry defaults
    task_max_retries=3,
    task_default_retry_delay=30,   # 30 seconds between retries
)

# ─── Celery Beat Schedule ─────────────────────────────────────────────────────

app.conf.beat_schedule = {
    # Check SLA deadlines every 5 minutes
    "check-sla-breaches-every-5min": {
        "task": "celery_worker.check_sla_breaches_task",
        "schedule": crontab(minute="*/5"),
        "options": {"expires": 240},  # Expire if not consumed in 4 min
    },

    # Flag unassigned paid leads every 1 minute
    "check-paid-lead-flagging-every-1min": {
        "task": "celery_worker.check_paid_lead_flagging_task",
        "schedule": crontab(minute="*/1"),
        "options": {"expires": 50},
    },

    # Check age (72h) breaches every 30 minutes
    "check-age-breaches-every-30min": {
        "task": "celery_worker.check_age_breaches_task",
        "schedule": crontab(minute="*/30"),
        "options": {"expires": 1500},
    },

    # Daily digest: 7:00 AM IST = 01:30 UTC
    "send-daily-digest-7am-ist": {
        "task": "celery_worker.send_daily_digest_task",
        "schedule": crontab(hour=1, minute=30),  # 01:30 UTC = 07:00 IST
        "options": {"expires": 3600},
    },

    # Score decay — run at midnight UTC daily
    "run-score-decay-daily-midnight": {
        "task": "celery_worker.run_score_decay",
        "schedule": crontab(hour=0, minute=0),  # 00:00 UTC
        "options": {"expires": 3600},
    },

    # Mark overdue follow-ups every 30 minutes (1800 seconds)
    "mark-overdue-followups-every-30min": {
        "task": "celery_worker.mark_overdue_followups",
        "schedule": 1800,  # seconds
        "options": {"expires": 1700},
    },

    # Fire callback reminders every 60 seconds
    "fire-callback-reminders-every-60s": {
        "task": "celery_worker.fire_callback_reminders",
        "schedule": 60,  # seconds
        "options": {"expires": 55},
    },

    # Check leave clock pause every hour
    "check-leave-clock-pause-hourly": {
        "task": "celery_worker.check_leave_clock_pause",
        "schedule": crontab(minute=0),  # Every hour on the hour
        "options": {"expires": 3300},
    },
}


# ─── DB Session Factory (for tasks) ──────────────────────────────────────────

def _get_async_session():
    """Create a fresh AsyncSession for use inside a Celery task."""
    from app.database import AsyncSessionLocal
    return AsyncSessionLocal()


# ─── Task: Pipeline Processing ────────────────────────────────────────────────


@app.task(
    name="celery_worker.run_pipeline_task",
    bind=True,
    max_retries=3,
    default_retry_delay=10,
)
def run_pipeline_task(self, lead_id: str, lead_data: dict):
    """
    Run the lead cleaning pipeline, then auto-assign if status=ready.

    Args:
        lead_id:   String UUID of the lead.
        lead_data: Dict of lead fields (same shape as LeadCreate schema).

    Steps:
        1. run_cleaning_pipeline(lead_id, lead_data, db)
        2. If result['final_status'] == 'ready' → assign_lead_weighted_rr(lead_id, db)

    Retries: up to 3× on unhandled exceptions (10s delay).
    """
    logger.info(f"🔄 run_pipeline_task started for lead {lead_id}")

    async def _run():
        from app.pipeline import run_cleaning_pipeline
        from app.assignment.engine import assign_lead_weighted_rr

        _lead_id = uuid.UUID(lead_id)

        async with _get_async_session() as db:
            try:
                # Step 1: Clean
                result = await run_cleaning_pipeline(
                    lead_id=_lead_id,
                    lead_data=lead_data,
                    db=db,
                )
                logger.info(
                    f"🧹 Pipeline result for {lead_id}: {result.get('final_status')}"
                )

                # Step 2: Assign if pipeline cleared
                if result.get("final_status") == "ready":
                    agent = await assign_lead_weighted_rr(
                        lead_id=_lead_id,
                        db=db,
                    )
                    if agent:
                        logger.info(
                            f"✅ Lead {lead_id} assigned to agent {agent.email}"
                        )
                    else:
                        logger.warning(
                            f"⚠️  Lead {lead_id} is ready but no agent available for assignment."
                        )
                    result["assigned_agent_email"] = agent.email if agent else None

                return result

            except Exception as exc:
                await db.rollback()
                logger.error(f"❌ run_pipeline_task error for lead {lead_id}: {exc}")
                raise

    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ run_pipeline_task failed for {lead_id}: {exc}")
        raise self.retry(exc=exc)


# ─── Task: SLA Breach Check ───────────────────────────────────────────────────


@app.task(
    name="celery_worker.check_sla_breaches_task",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
    ignore_result=True,
)
def check_sla_breaches_task(self):
    """
    Scheduled every 5 minutes by Celery Beat.
    Detects and processes all new SLA deadline breaches.
    """
    logger.info("⏱️  check_sla_breaches_task: starting")

    async def _run():
        from app.engines.sla_engine import check_sla_breaches
        async with _get_async_session() as db:
            count = await check_sla_breaches(db)
            logger.info(f"⏱️  check_sla_breaches_task: {count} breach(es) processed.")

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ check_sla_breaches_task failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Age Breach Check ───────────────────────────────────────────────────


@app.task(
    name="celery_worker.check_age_breaches_task",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
    ignore_result=True,
)
def check_age_breaches_task(self):
    """
    Scheduled every 30 minutes by Celery Beat.
    Detects leads with no meaningful contact in >72 hours.
    """
    logger.info("⏳ check_age_breaches_task: starting")

    async def _run():
        from app.engines.sla_engine import check_age_breaches
        async with _get_async_session() as db:
            count = await check_age_breaches(db)
            logger.info(f"⏳ check_age_breaches_task: {count} age breach(es) processed.")

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ check_age_breaches_task failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Paid Lead Flagging ─────────────────────────────────────────────────


@app.task(
    name="celery_worker.check_paid_lead_flagging_task",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    ignore_result=True,
)
def check_paid_lead_flagging_task(self):
    """
    Scheduled every 1 minute by Celery Beat.
    Flags unassigned paid leads as yellow (>5 min) or red (>60 min).
    """
    logger.debug("🔴 check_paid_lead_flagging_task: starting")

    async def _run():
        from app.engines.sla_engine import check_paid_lead_flagging
        async with _get_async_session() as db:
            count = await check_paid_lead_flagging(db)
            if count:
                logger.warning(
                    f"🔴 check_paid_lead_flagging_task: {count} lead(s) red-flagged."
                )

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ check_paid_lead_flagging_task failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Daily Digest ───────────────────────────────────────────────────────


@app.task(
    name="celery_worker.send_daily_digest_task",
    bind=True,
    max_retries=1,
    default_retry_delay=300,
    ignore_result=True,
)
def send_daily_digest_task(self):
    """
    Scheduled at 01:30 UTC (07:00 IST) daily by Celery Beat.
    Generates per-TL aging digest and sends email to each TL.
    """
    logger.info("📋 send_daily_digest_task: generating daily digests")

    async def _run():
        from app.engines.aging_engine import generate_daily_digest
        from app.automation.notifications import send_daily_digest

        async with _get_async_session() as db:
            digests = await generate_daily_digest(db)
            logger.info(f"📋 Digest generated for {len(digests)} TL(s).")

            sent_count = 0
            failed_count = 0
            for digest in digests:
                tl_id_str = digest.get("tl_id")
                if not tl_id_str:
                    continue
                try:
                    success = await send_daily_digest(
                        tl_id=uuid.UUID(tl_id_str),
                        digest_data=digest,
                        db=db,
                    )
                    if success:
                        sent_count += 1
                    else:
                        failed_count += 1
                except Exception as tl_exc:
                    logger.error(
                        f"❌ Digest send failed for TL {tl_id_str}: {tl_exc}"
                    )
                    failed_count += 1

            logger.info(
                f"📋 send_daily_digest_task complete: "
                f"{sent_count} sent, {failed_count} failed."
            )

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ send_daily_digest_task failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Import Batch Processing ───────────────────────────────────────────


@app.task(
    name="celery_worker.process_import_batch_task",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
)
def process_import_batch_task(self, batch_id: str):
    """
    Process a CSV import batch in chunks of 1000 rows.

    Args:
        batch_id: String UUID of the ImportBatch record.

    Reads the ImportBatch record, fetches row data, and calls
    run_pipeline_task for each row asynchronously.

    Designed to handle 25L (2.5 million) rows via chunked processing
    so the worker never holds the entire dataset in memory.
    """
    logger.info(f"📦 process_import_batch_task started for batch {batch_id}")

    CHUNK_SIZE = 1000  # Process rows in groups of 1000

    async def _run():
        from app.models import ImportBatch, Lead, PipelineStatus, LeadStatus, LeadType
        from app.pipeline import run_cleaning_pipeline
        from sqlalchemy import select

        _batch_id = uuid.UUID(batch_id)

        async with _get_async_session() as db:
            # Fetch the batch record
            result = await db.execute(
                select(ImportBatch).where(ImportBatch.id == _batch_id)
            )
            batch = result.scalar_one_or_none()
            if batch is None:
                logger.error(f"process_import_batch_task: batch {batch_id} not found.")
                return {"status": "error", "reason": "batch_not_found"}

            if batch.status not in ("queued", "processing"):
                logger.warning(
                    f"process_import_batch_task: batch {batch_id} "
                    f"already in status '{batch.status}' — skipping."
                )
                return {"status": "skipped", "batch_status": batch.status}

            # Mark as processing
            from datetime import datetime, timezone
            await db.execute(
                ImportBatch.__table__.update()
                .where(ImportBatch.id == _batch_id)
                .values(status="processing", started_at=datetime.now(timezone.utc))
            )
            await db.commit()

        # ── Process rows in chunks ────────────────────────────────────────
        # Note: The actual row data comes from an external store (e.g. S3, Redis,
        # or a staging table). Here we simulate the chunk loop.
        # In production, replace `_fetch_rows_chunk` with your actual data source.

        processed = 0
        success = 0
        failed = 0
        offset = 0

        async def _fetch_rows_chunk(offset: int, limit: int):
            """
            Placeholder: fetch rows from staging table or file store.
            Replace with real implementation per your import source.
            """
            async with _get_async_session() as db:
                # Example: query from a staging table keyed by batch_id
                # result = await db.execute(
                #     select(ImportRow)
                #     .where(ImportRow.batch_id == _batch_id)
                #     .offset(offset)
                #     .limit(limit)
                # )
                # return result.scalars().all()
                return []  # Stub — replace with actual data

        while True:
            rows = await _fetch_rows_chunk(offset=offset, limit=CHUNK_SIZE)
            if not rows:
                break

            for row in rows:
                try:
                    # Each row is processed via the pipeline
                    # Enqueue as sub-task to distribute load
                    run_pipeline_task.apply_async(
                        kwargs={
                            "lead_id": str(getattr(row, "lead_id", uuid.uuid4())),
                            "lead_data": getattr(row, "data", {}),
                        },
                        countdown=0,
                    )
                    success += 1
                except Exception as row_exc:
                    logger.error(
                        f"❌ Batch {batch_id}: row processing error: {row_exc}"
                    )
                    failed += 1
                processed += 1

            offset += CHUNK_SIZE
            logger.info(
                f"📦 Batch {batch_id}: processed {processed} rows "
                f"(success={success}, failed={failed})"
            )

        # Final batch status update
        async with _get_async_session() as db:
            from datetime import datetime, timezone
            await db.execute(
                ImportBatch.__table__.update()
                .where(ImportBatch.id == _batch_id)
                .values(
                    status="completed",
                    processed_rows=processed,
                    success_rows=success,
                    failed_rows=failed,
                    completed_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()

        logger.info(
            f"✅ process_import_batch_task complete for batch {batch_id}: "
            f"processed={processed}, success={success}, failed={failed}"
        )
        return {
            "batch_id": batch_id,
            "processed": processed,
            "success": success,
            "failed": failed,
        }

    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ process_import_batch_task failed for batch {batch_id}: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Async Webhook Delivery ────────────────────────────────────────────


@app.task(
    name="celery_worker.fire_webhook_task",
    bind=True,
    max_retries=3,
    default_retry_delay=15,
    ignore_result=False,
)
def fire_webhook_task(self, event_type: str, lead_id: str, payload: dict):
    """
    Asynchronous webhook delivery task.

    Can be called directly (fire-and-forget) instead of awaiting fire_webhook()
    inline, which is useful when the caller doesn't want to block on HTTP delivery.

    Args:
        event_type: e.g. 'lead.assigned', 'lead.sla_breached'
        lead_id:    String UUID of the related lead.
        payload:    Dict to serialize and send as JSON body.
    """
    logger.info(
        f"🔔 fire_webhook_task: event='{event_type}', lead={lead_id}"
    )

    async def _run():
        from app.webhooks.engine import fire_webhook
        _lead_id = uuid.UUID(lead_id)
        async with _get_async_session() as db:
            await fire_webhook(
                event_type=event_type,
                lead_id=_lead_id,
                payload=payload,
                db=db,
            )
            await db.commit()

    try:
        asyncio.run(_run())
        logger.info(
            f"✅ fire_webhook_task complete: event='{event_type}', lead={lead_id}"
        )
    except Exception as exc:
        logger.error(
            f"❌ fire_webhook_task failed: event='{event_type}', lead={lead_id}: {exc}"
        )
        raise self.retry(exc=exc)


# ─── Phone Normalization Task ───────────────────────────────────────────────────

@app.task(
    bind=True,
    name="tasks.batch_normalize_lead_phone",
    max_retries=3,
    default_retry_delay=60,
    ignore_result=False,
)
def batch_normalize_lead_phone_task(self):
    """
    Periodically processes leads that have a phone number but haven't been normalized.
    """
    logger.info("📞 batch_normalize_lead_phone_task: Starting batch job")

    async def _run():
        from app.models import Lead
        from app.pipeline.phone_transformer import normalize_phone
        from sqlalchemy import select

        async with _get_async_session() as db:
            result = await db.execute(
                select(Lead).where(Lead.phone.isnot(None), Lead.is_valid.is_(None)).limit(500)
            )
            leads = result.scalars().all()

            if not leads:
                logger.info("📞 No un-normalized leads found.")
                return

            logger.info(f"📞 Normalizing phones for {len(leads)} leads...")

            for lead in leads:
                parsed = normalize_phone(lead.phone)
                for k, v in parsed.items():
                    if hasattr(lead, k):
                        setattr(lead, k, v)
            
            await db.commit()
            logger.info(f"✅ Successfully normalized {len(leads)} leads.")

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ batch_normalize_lead_phone_task failed: {exc}")
        raise self.retry(exc=exc)


# ─── Module Guard ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Allow running: python celery_worker.py worker
    app.start()


# ─── Task: Score Decay ────────────────────────────────────────────────────────


@app.task(
    name="celery_worker.run_score_decay",
    bind=True,
    max_retries=2,
    default_retry_delay=120,
    ignore_result=True,
)
def run_score_decay(self):
    """
    Scheduled daily at midnight UTC by Celery Beat.
    Applies a decay function to all active lead scores — leads that have had
    no meaningful contact activity lose score over time to deprioritise cold
    leads and surface fresh leads in the routing queue.

    Decay logic:
      - HOT leads (score >= 85): -2 points per day without contact
      - WARM leads (40-84): -1 point per day without contact
      - COLD leads (< 40): no further decay (already cold)
      - Tier is updated after decay calculation
      - Only affects leads with status='Active' and is not decayed below 0
    """
    logger.info("📉 run_score_decay: starting daily score decay pass")

    async def _run():
        from app.models import Lead, LeadStatus
        from sqlalchemy import select, and_
        from datetime import datetime, timezone, timedelta

        DECAY_RATES = {
            "hot": 2,    # -2 pts/day for hot leads with no recent contact
            "warm": 1,   # -1 pt/day for warm leads
            "cold": 0,   # no decay — already cold
        }

        async with _get_async_session() as db:
            # Fetch all active leads that have a score
            result = await db.execute(
                select(Lead).where(
                    Lead.status == "Active",
                    Lead.lead_score > 0,
                )
            )
            leads = result.scalars().all()

            now = datetime.now(timezone.utc)
            decayed_count = 0

            for lead in leads:
                tier = lead.lead_score_tier or "cold"
                decay = DECAY_RATES.get(tier, 0)
                if decay == 0:
                    continue

                # Only decay if no meaningful contact in the last 24 hours
                if lead.age_clock:
                    hours_since_contact = (now - lead.age_clock).total_seconds() / 3600
                    if hours_since_contact < 24:
                        continue  # Recent contact — skip decay

                # Apply decay (floor at 0)
                new_score = max(0, lead.lead_score - decay)
                lead.lead_score = new_score

                # Recalculate tier after decay
                if new_score >= 85:
                    lead.lead_score_tier = "hot"
                elif new_score >= 40:
                    lead.lead_score_tier = "warm"
                else:
                    lead.lead_score_tier = "cold"

                decayed_count += 1

            if decayed_count:
                await db.commit()

            logger.info(
                f"📉 run_score_decay complete: {decayed_count}/{len(leads)} leads decayed"
            )
            return {"decayed": decayed_count, "total_checked": len(leads)}

    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ run_score_decay failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Mark Overdue Follow-ups ────────────────────────────────────────────


@app.task(
    name="celery_worker.mark_overdue_followups",
    bind=True,
    max_retries=2,
    default_retry_delay=60,
    ignore_result=True,
)
def mark_overdue_followups(self):
    """
    Scheduled every 1800 seconds (30 minutes) by Celery Beat.
    Scans the followups table for rows where:
      - next_followup_date < NOW
      - is_overdue = False  (not yet flagged)
    Sets is_overdue = True so the frontend can surface overdue follow-ups
    in the contact list and agent dashboard.
    """
    logger.info("⏰ mark_overdue_followups: starting overdue scan")

    async def _run():
        from app.models import FollowUp
        from sqlalchemy import select, update
        from datetime import datetime, timezone

        async with _get_async_session() as db:
            now = datetime.now(timezone.utc)

            # Fetch overdue follow-ups not yet flagged
            result = await db.execute(
                select(FollowUp).where(
                    FollowUp.next_followup_date < now,
                    FollowUp.next_followup_date.isnot(None),
                    FollowUp.is_overdue == False,  # noqa: E712
                )
            )
            overdue = result.scalars().all()

            for followup in overdue:
                followup.is_overdue = True

            if overdue:
                await db.commit()

            logger.info(
                f"⏰ mark_overdue_followups: {len(overdue)} follow-up(s) marked overdue"
            )
            return {"marked_overdue": len(overdue)}

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ mark_overdue_followups failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Fire Callback Reminders ────────────────────────────────────────────


@app.task(
    name="celery_worker.fire_callback_reminders",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    ignore_result=True,
)
def fire_callback_reminders(self):
    """
    Scheduled every 60 seconds by Celery Beat.
    Scans callback_schedules for:
      - scheduled_at within the next 5 minutes
      - reminder_sent = False
      - acknowledged = False
      - is_active = True
    Fires a notification to the agent and sets reminder_sent = True.
    In production, plug in your real notification mechanism (push/email/SMS).
    """
    logger.debug("🔔 fire_callback_reminders: checking pending callbacks")

    async def _run():
        from app.models import CallbackSchedule, User
        from sqlalchemy import select
        from datetime import datetime, timezone, timedelta

        async with _get_async_session() as db:
            now = datetime.now(timezone.utc)
            window_end = now + timedelta(minutes=5)

            result = await db.execute(
                select(CallbackSchedule).where(
                    CallbackSchedule.scheduled_at >= now,
                    CallbackSchedule.scheduled_at <= window_end,
                    CallbackSchedule.reminder_sent == False,  # noqa: E712
                    CallbackSchedule.acknowledged == False,   # noqa: E712
                    CallbackSchedule.is_active == True,       # noqa: E712
                )
            )
            callbacks = result.scalars().all()

            fired_count = 0
            for cb in callbacks:
                try:
                    # ─── Notification stub ───────────────────────────────────
                    # In production: send push / WhatsApp / email to cb.agent_id
                    # Example: await send_push_notification(cb.agent_id, cb.contact_id)
                    logger.info(
                        f"🔔 Callback reminder: contact={cb.contact_id}, "
                        f"agent={cb.agent_id}, at={cb.scheduled_at.isoformat()}"
                    )
                    cb.reminder_sent = True
                    fired_count += 1
                except Exception as notify_exc:
                    logger.warning(
                        f"⚠️  Callback reminder failed for {cb.id}: {notify_exc}"
                    )

            if fired_count:
                await db.commit()

            logger.debug(
                f"🔔 fire_callback_reminders: {fired_count} reminder(s) sent"
            )
            return {"reminders_sent": fired_count}

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ fire_callback_reminders failed: {exc}")
        raise self.retry(exc=exc)


# ─── Task: Check Leave Clock Pause ────────────────────────────────────────────


@app.task(
    name="celery_worker.check_leave_clock_pause",
    bind=True,
    max_retries=2,
    default_retry_delay=300,
    ignore_result=True,
)
def check_leave_clock_pause(self):
    """
    Scheduled every hour by Celery Beat.
    For all agents currently on approved leave (leave_start <= now <= leave_end
    and is_approved = True), this task marks them as not eligible for routing
    (is_eligible_for_routing = False) to prevent new leads from being assigned
    during their leave period.

    When leave ends, eligibility is restored (is_eligible_for_routing = True)
    for agents whose leave has expired and who don't have another active leave.
    """
    logger.info("🏖️  check_leave_clock_pause: scanning leave calendar")

    async def _run():
        from app.models import LeaveCalendar, User
        from sqlalchemy import select, and_
        from datetime import datetime, timezone

        async with _get_async_session() as db:
            now = datetime.now(timezone.utc)

            # ── STEP 1: Disable routing for agents on active approved leave ──
            active_leave_result = await db.execute(
                select(LeaveCalendar).where(
                    LeaveCalendar.leave_start <= now,
                    LeaveCalendar.leave_end >= now,
                    LeaveCalendar.is_approved == True,  # noqa: E712
                )
            )
            active_leaves = active_leave_result.scalars().all()
            on_leave_agent_ids = {lv.agent_id for lv in active_leaves}

            paused_count = 0
            for agent_id in on_leave_agent_ids:
                agent_result = await db.execute(
                    select(User).where(
                        User.id == agent_id,
                        User.is_eligible_for_routing == True,  # noqa: E712
                    )
                )
                agent = agent_result.scalar_one_or_none()
                if agent:
                    agent.is_eligible_for_routing = False
                    paused_count += 1
                    logger.info(
                        f"🏖️  Agent {agent.email} routing PAUSED (on leave until "
                        f"{max(lv.leave_end for lv in active_leaves if lv.agent_id == agent_id).date()})"
                    )

            # ── STEP 2: Re-enable routing for agents whose leave has ended ───
            # Find agents with is_eligible_for_routing=False who are NOT
            # on any currently active approved leave.
            ineligible_result = await db.execute(
                select(User).where(
                    User.is_eligible_for_routing == False,  # noqa: E712
                    User.is_active == True,                 # noqa: E712
                )
            )
            ineligible_agents = ineligible_result.scalars().all()

            restored_count = 0
            for agent in ineligible_agents:
                if agent.id in on_leave_agent_ids:
                    continue  # Still on leave — keep paused

                # No active approved leave — restore eligibility
                agent.is_eligible_for_routing = True
                restored_count += 1
                logger.info(
                    f"✅ Agent {agent.email} routing RESTORED (leave ended)"
                )

            if paused_count or restored_count:
                await db.commit()

            logger.info(
                f"🏖️  check_leave_clock_pause: {paused_count} paused, "
                f"{restored_count} restored"
            )
            return {"paused": paused_count, "restored": restored_count}

    try:
        asyncio.run(_run())
    except Exception as exc:
        logger.error(f"❌ check_leave_clock_pause failed: {exc}")
        raise self.retry(exc=exc)
