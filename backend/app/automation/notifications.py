"""
app/automation/notifications.py
────────────────────────────────
Twilio + Resend Notification Engine
=====================================

Handles all outbound communications:
    - SMS via Twilio REST API
    - WhatsApp via Twilio WhatsApp Sandbox / Business API
    - Email via Resend (transactional email API)
    - Escalation alerts (email + SMS to agent/TL/manager)
    - Daily aging digest emails to TLs
    - Opt-out / STOP keyword handling

Design principles:
    - All send functions are async (use asyncio thread executor for sync SDKs).
    - Twilio SDK is synchronous — wrapped in asyncio.to_thread().
    - Resend is HTTP-based — used via httpx.
    - All notification sends are logged to LeadActivityLog.
    - Opt-out handling immediately suppresses leads across all queues.
    - Configuration sourced from app.config.settings (no hardcoded secrets).
"""

import asyncio
from datetime import datetime, timezone
from typing import Optional, List
from uuid import UUID

import httpx
from loguru import logger
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import (
    Lead,
    User,
    UserRole,
    LeadActivityLog,
    ActivityType,
    LeadStatus,
)


# ─── Opt-Out Keywords ─────────────────────────────────────────────────────────

# Standard STOP words across SMS/WhatsApp (case-insensitive)
OPT_OUT_KEYWORDS = {
    "stop", "stopall", "unsubscribe", "cancel", "end", "quit",
    "opt out", "optout", "opt-out", "do not contact", "remove me",
    "remove", "block", "no more", "stop messaging",
}


# ─── Helper ───────────────────────────────────────────────────────────────────


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def _log_activity(
    db: AsyncSession,
    lead_id: UUID,
    activity_type: ActivityType,
    description: str,
    activity_metadata: Optional[dict] = None,
) -> None:
    """Append-only activity log writer (notifications context)."""
    entry = LeadActivityLog(
        lead_id=lead_id,
        activity_type=activity_type,
        description=description,
        activity_activity_metadata=metadata or {},
        is_meaningful_contact=False,
    )
    db.add(entry)
    await db.flush()


# ─── SMS (Twilio) ─────────────────────────────────────────────────────────────


async def send_sms(to: str, message: str) -> bool:
    """
    Send an SMS via the Twilio REST API.

    Args:
        to:      Recipient phone number in E.164 format (e.g. '+919876543210').
        message: Plain-text message body (max 1600 chars; split into segments by Twilio).

    Returns:
        True on successful dispatch, False on failure.

    Note:
        Twilio client is synchronous — run in thread pool to avoid blocking event loop.
    """
    if not all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM_NUMBER]):
        logger.warning("⚠️  send_sms: Twilio credentials not configured. SMS not sent.")
        return False

    try:
        from twilio.rest import Client as TwilioClient

        def _send_sync():
            client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            msg = client.messages.create(
                body=message,
                from_=settings.TWILIO_FROM_NUMBER,
                to=to,
            )
            return msg.sid

        sid = await asyncio.to_thread(_send_sync)
        logger.info(f"📱 SMS sent to {to} | SID: {sid}")
        return True

    except Exception as exc:
        logger.error(f"❌ send_sms failed to {to}: {exc}")
        return False


# ─── WhatsApp (Twilio) ────────────────────────────────────────────────────────


async def send_whatsapp(to: str, message: str) -> bool:
    """
    Send a WhatsApp message via Twilio WhatsApp API.

    Args:
        to:      Recipient phone number in E.164 format.
        message: Message text. If using templates, format accordingly.

    Returns:
        True on success, False on failure.

    Note:
        Twilio WhatsApp requires the 'whatsapp:' prefix on both from/to numbers.
    """
    if not all([settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_WHATSAPP_NUMBER]):
        logger.warning("⚠️  send_whatsapp: Twilio WhatsApp credentials not configured.")
        return False

    try:
        from twilio.rest import Client as TwilioClient

        def _send_sync():
            client = TwilioClient(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
            msg = client.messages.create(
                body=message,
                from_=f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}",
                to=f"whatsapp:{to}",
            )
            return msg.sid

        sid = await asyncio.to_thread(_send_sync)
        logger.info(f"💬 WhatsApp sent to {to} | SID: {sid}")
        return True

    except Exception as exc:
        logger.error(f"❌ send_whatsapp failed to {to}: {exc}")
        return False


# ─── Email (Resend) ───────────────────────────────────────────────────────────


async def send_email(to: str, subject: str, html: str) -> bool:
    """
    Send a transactional email via Resend API.

    Args:
        to:      Recipient email address.
        subject: Email subject line.
        html:    Full HTML email body.

    Returns:
        True on success (2xx from Resend), False on failure.

    Resend API reference: https://resend.com/docs/api-reference/emails/send-email
    """
    if not settings.RESEND_API_KEY:
        logger.warning("⚠️  send_email: RESEND_API_KEY not configured. Email not sent.")
        return False

    payload = {
        "from": settings.FROM_EMAIL,
        "to": [to],
        "subject": subject,
        "html": html,
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                "https://api.resend.com/emails",
                json=payload,
                headers={
                    "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
            )

        if 200 <= response.status_code < 300:
            data = response.json()
            logger.info(
                f"📧 Email sent to {to} | Subject: '{subject}' | "
                f"Resend ID: {data.get('id', 'N/A')}"
            )
            return True
        else:
            logger.error(
                f"❌ Resend API error {response.status_code} for {to}: {response.text[:500]}"
            )
            return False

    except Exception as exc:
        logger.error(f"❌ send_email failed to {to}: {exc}")
        return False


# ─── Escalation Notifications ─────────────────────────────────────────────────


async def send_escalation_notification(
    lead_id: UUID,
    level: str,
    recipient_id: UUID,
    db: AsyncSession,
) -> None:
    """
    Send escalation alert via email + SMS to the appropriate agent/TL/manager.

    Args:
        lead_id:      UUID of the breaching lead.
        level:        Escalation level — 'agent' | 'tl' | 'manager'.
        recipient_id: UUID of the User to notify.
        db:           Async session.

    Delivery:
        - Always attempts email (Resend).
        - Attempts SMS if recipient has a phone number on record.
        - Logs to LeadActivityLog (WEBHOOK_FIRED activity type — closest match).
        - Errors are caught and logged; never propagated to callers.
    """
    try:
        # Fetch lead details
        lead_result = await db.execute(select(Lead).where(Lead.id == lead_id))
        lead = lead_result.scalar_one_or_none()
        if lead is None:
            logger.warning(f"send_escalation_notification: lead {lead_id} not found.")
            return

        # Fetch recipient
        recipient_result = await db.execute(select(User).where(User.id == recipient_id))
        recipient = recipient_result.scalar_one_or_none()
        if recipient is None:
            logger.warning(
                f"send_escalation_notification: recipient {recipient_id} not found."
            )
            return

        lead_name = f"{lead.first_name} {lead.last_name or ''}".strip()
        level_display = level.upper()

        subject = f"[{level_display} ALERT] SLA Breach — Lead: {lead_name}"

        html_body = f"""
        <html><body>
        <h2 style="color:#c0392b;">⚠️ SLA / Age Breach Alert — {level_display}</h2>
        <table style="border-collapse:collapse;width:100%">
            <tr><td style="padding:8px;font-weight:bold;">Lead Name</td>
                <td style="padding:8px;">{lead_name}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">Lead ID</td>
                <td style="padding:8px;">{lead_id}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">Stage</td>
                <td style="padding:8px;">{lead.stage or 'N/A'}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">Score / Tier</td>
                <td style="padding:8px;">{lead.lead_score} / {lead.lead_score_tier.value if lead.lead_score_tier else 'N/A'}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">SLA Deadline</td>
                <td style="padding:8px;">{lead.sla_deadline.isoformat() if lead.sla_deadline else 'Not set'}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">SLA Breached</td>
                <td style="padding:8px;">{'Yes ❌' if lead.sla_breached else 'No ✅'}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">Age Breached</td>
                <td style="padding:8px;">{'Yes ❌' if lead.age_breached else 'No ✅'}</td></tr>
            <tr><td style="padding:8px;font-weight:bold;">Escalation Level</td>
                <td style="padding:8px;color:#c0392b;font-weight:bold;">{level_display}</td></tr>
        </table>
        <p style="margin-top:16px;">Please take immediate action in the LMS dashboard.</p>
        </body></html>
        """

        sms_message = (
            f"[LMS {level_display} ALERT] Lead '{lead_name}' (ID: {str(lead_id)[:8]}...) "
            f"has breached SLA in stage '{lead.stage}'. Immediate action required."
        )

        # Send email (always attempted)
        email_sent = await send_email(
            to=recipient.email,
            subject=subject,
            html=html_body,
        )

        # Send SMS if phone available
        sms_sent = False
        if recipient.phone:
            sms_sent = await send_sms(to=recipient.phone, message=sms_message)

        # Log the escalation in activity trail
        await _log_activity(
            db=db,
            lead_id=lead_id,
            activity_type=ActivityType.SLA_BREACHED,
            description=(
                f"Escalation notification sent at level '{level}' "
                f"to {recipient.email} "
                f"(email={'✅' if email_sent else '❌'}, sms={'✅' if sms_sent else '❌/NA'})."
            ),
            activity_metadata={
                "escalation_level": level,
                "recipient_id": str(recipient_id),
                "recipient_email": recipient.email,
                "email_sent": email_sent,
                "sms_sent": sms_sent,
            },
        )

        logger.info(
            f"📣 Escalation [{level}] sent for lead {lead_id} → {recipient.email}"
        )

    except Exception as exc:
        # Never propagate — caller (SLA engine trigger_escalation) absorbs failures
        logger.error(
            f"❌ send_escalation_notification failed "
            f"(lead={lead_id}, level={level}, recipient={recipient_id}): {exc}"
        )


# ─── Daily Digest Email ───────────────────────────────────────────────────────


async def send_daily_digest(
    tl_id: UUID,
    digest_data: dict,
    db: AsyncSession,
) -> bool:
    """
    Send the morning aging digest email to a TL via Resend.

    Args:
        tl_id:       UUID of the Team Lead.
        digest_data: Dict produced by aging_engine.generate_daily_digest() for this TL.
        db:          Async session for activity logging.

    Returns:
        True if email dispatched successfully, False otherwise.

    Email content includes:
        - Count summaries (age-breached, SLA-breached, hot-uncontacted)
        - Tabular list of each affected lead with key metrics
    """
    tl_email = digest_data.get("tl_email", "")
    tl_name = digest_data.get("tl_name", "Team Lead")
    summary = digest_data.get("summary", {})
    now = _utcnow()

    if not tl_email:
        logger.warning(f"send_daily_digest: no email for TL {tl_id}.")
        return False

    def _build_lead_table(leads: list, color: str) -> str:
        if not leads:
            return "<p><em>None</em></p>"
        rows = ""
        for ld in leads:
            rows += (
                f"<tr>"
                f"<td style='padding:6px;border:1px solid #ddd;'>{ld.get('lead_name', 'N/A')}</td>"
                f"<td style='padding:6px;border:1px solid #ddd;'>{ld.get('stage', 'N/A')}</td>"
                f"<td style='padding:6px;border:1px solid #ddd;'>{ld.get('score_tier', 'N/A').upper() if ld.get('score_tier') else 'N/A'}</td>"
                f"<td style='padding:6px;border:1px solid #ddd;'>{ld.get('hours_since_contact', 'N/A')}h</td>"
                f"<td style='padding:6px;border:1px solid #ddd;'>{ld.get('lead_id', '')[:8]}...</td>"
                f"</tr>"
            )
        return (
            f"<table style='border-collapse:collapse;width:100%;margin-bottom:16px;'>"
            f"<thead><tr style='background:{color};color:white;'>"
            f"<th style='padding:6px;'>Name</th>"
            f"<th style='padding:6px;'>Stage</th>"
            f"<th style='padding:6px;'>Tier</th>"
            f"<th style='padding:6px;'>Hours Since Contact</th>"
            f"<th style='padding:6px;'>Lead ID</th>"
            f"</tr></thead><tbody>{rows}</tbody></table>"
        )

    html_body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:900px;margin:0 auto;">
    <h1 style="color:#2c3e50;">🌅 LMS Morning Digest — {now.strftime('%d %b %Y')}</h1>
    <p>Hi {tl_name},</p>
    <p>Here is your daily lead aging report. Please action the items below before EOD.</p>

    <h2 style="color:#2c3e50;">📊 Summary</h2>
    <table style="border-collapse:collapse;margin-bottom:24px;">
        <tr>
            <td style="padding:10px;background:#e74c3c;color:white;font-weight:bold;border-radius:4px;text-align:center;">
                {summary.get('age_breached_count', 0)}<br/><small>Age Breached</small>
            </td>
            <td style="padding:10px;"></td>
            <td style="padding:10px;background:#e67e22;color:white;font-weight:bold;border-radius:4px;text-align:center;">
                {summary.get('sla_breached_count', 0)}<br/><small>SLA Breached</small>
            </td>
            <td style="padding:10px;"></td>
            <td style="padding:10px;background:#f39c12;color:white;font-weight:bold;border-radius:4px;text-align:center;">
                {summary.get('hot_uncontacted_count', 0)}<br/><small>Hot Uncontacted</small>
            </td>
        </tr>
    </table>

    <h2 style="color:#e74c3c;">⏳ Age-Breached Leads (>72h no contact)</h2>
    {_build_lead_table(digest_data.get('age_breached_leads', []), '#e74c3c')}

    <h2 style="color:#e67e22;">🚨 SLA-Breached Leads</h2>
    {_build_lead_table(digest_data.get('sla_breached_leads', []), '#e67e22')}

    <h2 style="color:#f39c12;">🔥 Hot Leads — No Contact in 4+ Hours</h2>
    {_build_lead_table(digest_data.get('hot_uncontacted_leads', []), '#f39c12')}

    <hr style="margin-top:32px;"/>
    <p style="color:#7f8c8d;font-size:12px;">
        Generated by LMS at {now.isoformat()} UTC.
        Do not reply to this email.
    </p>
    </body></html>
    """

    subject = (
        f"[LMS Digest] {now.strftime('%d %b')} — "
        f"{summary.get('total_action_required', 0)} Action Required"
    )

    success = await send_email(to=tl_email, subject=subject, html=html_body)

    if success:
        logger.info(
            f"📧 Daily digest sent to TL {tl_email} "
            f"({summary.get('total_action_required', 0)} items)"
        )
    else:
        logger.error(f"❌ Daily digest FAILED for TL {tl_email}")

    return success


# ─── Opt-Out Handling ─────────────────────────────────────────────────────────


async def handle_opt_out(
    lead_id: UUID,
    channel: str,
    raw_message: str,
    db: AsyncSession,
) -> bool:
    """
    Detect STOP / opt-out keyword in an inbound message and suppress the lead.

    Args:
        lead_id:     UUID of the lead who sent the message.
        channel:     Originating channel — 'sms' | 'whatsapp' | 'email'.
        raw_message: The raw text content of the inbound message.
        db:          Async session.

    Returns:
        True if opt-out was detected and processed, False if no opt-out keyword found.

    On opt-out detection:
        1. Sets lead.opted_out=True, opted_out_at=now, opted_out_channel.
        2. Appends OPT_OUT activity log (append-only).
        3. Does NOT delete the lead — permanently suppressed via flag.

    The opted_out=True flag must be checked by:
        - Assignment engine (do not assign opted-out leads)
        - Notification senders (skip opted-out leads)
        - Any outbound communication queue
    """
    normalized_msg = raw_message.strip().lower()

    # Check for opt-out keyword
    is_opt_out = any(
        normalized_msg == kw or normalized_msg.startswith(kw + " ") or normalized_msg.endswith(" " + kw)
        for kw in OPT_OUT_KEYWORDS
    )

    if not is_opt_out:
        return False

    now = _utcnow()

    try:
        # Fetch lead
        result = await db.execute(select(Lead).where(Lead.id == lead_id))
        lead = result.scalar_one_or_none()
        if lead is None:
            logger.warning(f"handle_opt_out: lead {lead_id} not found.")
            return False

        if lead.opted_out:
            logger.debug(
                f"handle_opt_out: lead {lead_id} already opted out — skipping duplicate."
            )
            return True  # Already processed

        # Suppress the lead
        await db.execute(
            Lead.__table__.update()
            .where(Lead.id == lead_id)
            .values(
                opted_out=True,
                opted_out_at=now,
                opted_out_channel=channel,
                # Do NOT blacklist automatically — that requires admin decision
            )
        )

        # Append-only audit log
        await _log_activity(
            db=db,
            lead_id=lead_id,
            activity_type=ActivityType.OPT_OUT,
            description=(
                f"Opt-out received via {channel}. "
                f"Raw message: '{raw_message[:200]}'. "
                f"Lead suppressed across all outbound queues."
            ),
            activity_metadata={
                "channel": channel,
                "raw_message": raw_message[:500],  # Truncate for storage
                "opt_out_keyword_detected": True,
                "opted_out_at": now.isoformat(),
            },
        )

        await db.commit()

        lead_name = f"{lead.first_name} {lead.last_name or ''}".strip()
        logger.info(
            f"🚫 Opt-out processed for lead {lead_id} ({lead_name}) "
            f"via {channel}. Lead suppressed."
        )
        return True

    except Exception as exc:
        await db.rollback()
        logger.error(f"❌ handle_opt_out failed for lead {lead_id}: {exc}")
        raise
