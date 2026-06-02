"""
app/webhooks/engine.py
──────────────────────
Outbound Webhook Engine
=======================

Fires HMAC-SHA256–signed HTTP POSTs to all registered, active WebhookEndpoint
records subscribed to a given event_type.

Design choices:
    - Uses httpx.AsyncClient for async HTTP.
    - Retry: up to 3 attempts with exponential backoff (1s, 2s, 4s).
    - Every attempt (success or failure) is logged to WebhookDeliveryLog.
    - Signature header: X-LMS-Signature: sha256=<hex_digest>
    - Webhook secret is per-endpoint (admin-configured).
    - Failure on one endpoint never blocks other endpoints.
"""

import asyncio
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

import httpx
from loguru import logger
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    WebhookEndpoint,
    WebhookDeliveryLog,
    WebhookEvent,
    LeadActivityLog,
    ActivityType,
)
from app.config import settings


# ─── HMAC Signing ─────────────────────────────────────────────────────────────


def sign_payload(secret: str, payload: str) -> str:
    """
    Generate an HMAC-SHA256 signature for a webhook payload string.

    Args:
        secret:  The webhook endpoint's signing secret (hex or plain string).
        payload: The JSON string that will be sent in the request body.

    Returns:
        str — hex digest of the HMAC, prefixed with 'sha256=' following
              the GitHub/Stripe webhook convention.

    Usage:
        sig = sign_payload(endpoint.secret, json.dumps(payload))
        headers["X-LMS-Signature"] = sig
    """
    digest = hmac.new(
        key=secret.encode("utf-8"),
        msg=payload.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()
    return f"sha256={digest}"


# ─── Retry Delivery ───────────────────────────────────────────────────────────


async def _deliver_with_retry(
    endpoint: WebhookEndpoint,
    payload_str: str,
    event_type: str,
    lead_id: Optional[UUID],
    db: AsyncSession,
    max_retries: int = 3,
) -> bool:
    """
    Attempt HTTP POST delivery with exponential backoff.

    Attempt delays: 0s (immediate), 1s, 2s, 4s for attempts 1–4.
    Logs each attempt result to WebhookDeliveryLog.

    Returns True if any attempt succeeded (2xx response), else False.
    """
    headers = {
        "Content-Type": "application/json",
        "X-LMS-Event": event_type,
        "X-LMS-Delivery-Id": str(uuid.uuid4()),
        "User-Agent": "LMS-Webhook/1.0",
    }

    # Add HMAC signature if endpoint has a secret configured
    if endpoint.secret:
        headers["X-LMS-Signature"] = sign_payload(endpoint.secret, payload_str)

    success = False
    last_status: Optional[int] = None
    last_body: Optional[str] = None

    for attempt in range(1, max_retries + 1):
        delay = 2 ** (attempt - 1) - 1  # 0, 1, 3 seconds
        if delay > 0:
            await asyncio.sleep(delay)

        try:
            async with httpx.AsyncClient(
                timeout=settings.WEBHOOK_TIMEOUT_SECONDS
            ) as client:
                response = await client.post(
                    url=str(endpoint.url),
                    content=payload_str,
                    headers=headers,
                )
            last_status = response.status_code
            last_body = response.text[:2000]  # Truncate for storage

            if 200 <= response.status_code < 300:
                success = True
                logger.info(
                    f"✅ Webhook delivered to {endpoint.url} "
                    f"[attempt {attempt}] → HTTP {response.status_code}"
                )
                break
            else:
                logger.warning(
                    f"⚠️  Webhook non-2xx from {endpoint.url} "
                    f"[attempt {attempt}]: HTTP {response.status_code}"
                )

        except httpx.TimeoutException:
            last_body = "Request timed out"
            logger.warning(
                f"⏱️  Webhook timeout to {endpoint.url} [attempt {attempt}]"
            )
        except httpx.RequestError as req_exc:
            last_body = str(req_exc)[:2000]
            logger.error(
                f"❌ Webhook request error to {endpoint.url} "
                f"[attempt {attempt}]: {req_exc}"
            )

    # Log delivery result (after all retries)
    try:
        delivery_log = WebhookDeliveryLog(
            endpoint_id=endpoint.id,
            lead_id=lead_id,
            event_type=event_type,
            payload=json.loads(payload_str),
            response_status=last_status,
            response_body=last_body,
            success=success,
            attempt_count=attempt,
        )
        db.add(delivery_log)
        await db.flush()
    except Exception as log_exc:
        logger.error(f"❌ Failed to write WebhookDeliveryLog: {log_exc}")

    return success


# ─── Main Fire Function ────────────────────────────────────────────────────────


async def fire_webhook(
    event_type: str,
    lead_id: UUID,
    payload: dict,
    db: AsyncSession,
) -> None:
    """
    Query all active WebhookEndpoint records subscribed to event_type,
    then deliver the signed JSON payload to each.

    Args:
        event_type: One of WebhookEvent enum values, e.g. 'lead.assigned'.
        lead_id:    UUID of the lead that triggered this event.
        payload:    The event data dict to be serialized and sent.
        db:         Async database session (owned by caller).

    Delivery model:
        - Each endpoint is delivered independently.
        - Failure on endpoint A does not block endpoint B.
        - All delivery results are persisted to WebhookDeliveryLog.

    Note:
        This function flushes (not commits) delivery logs. The caller is
        responsible for committing the outer transaction.
    """
    if not event_type:
        logger.warning("fire_webhook called with empty event_type — skipping.")
        return

    # Serialize payload once for reuse across endpoints
    try:
        payload_str = json.dumps(payload, default=str)
    except (TypeError, ValueError) as ser_exc:
        logger.error(f"❌ fire_webhook: payload serialization failed: {ser_exc}")
        return

    try:
        # Find all active endpoints subscribed to this event type
        result = await db.execute(
            select(WebhookEndpoint).where(
                and_(
                    WebhookEndpoint.is_active.is_(True),
                )
            )
        )
        endpoints = result.scalars().all()

        # Filter in Python — JSONB 'events' contains list of event_type strings
        subscribed = [
            ep for ep in endpoints
            if ep.events and event_type in ep.events
        ]

        if not subscribed:
            logger.debug(
                f"fire_webhook: no active endpoints subscribed to '{event_type}'."
            )
            return

        logger.info(
            f"🔔 fire_webhook: firing '{event_type}' to {len(subscribed)} endpoint(s) "
            f"for lead {lead_id}."
        )

        # Deliver to each endpoint concurrently using asyncio.gather
        delivery_tasks = [
            _deliver_with_retry(
                endpoint=ep,
                payload_str=payload_str,
                event_type=event_type,
                lead_id=lead_id,
                db=db,
            )
            for ep in subscribed
        ]

        results = await asyncio.gather(*delivery_tasks, return_exceptions=True)

        success_count = sum(1 for r in results if r is True)
        fail_count = len(results) - success_count

        logger.info(
            f"✅ fire_webhook complete for '{event_type}': "
            f"{success_count} succeeded, {fail_count} failed."
        )

        # Log webhook-fired activity on the lead
        try:
            entry = LeadActivityLog(
                lead_id=lead_id,
                activity_type=ActivityType.WEBHOOK_FIRED,
                description=(
                    f"Webhook fired for event '{event_type}': "
                    f"{success_count}/{len(results)} endpoints succeeded."
                ),
                activity_metadata={
                    "event_type": event_type,
                    "endpoints_targeted": len(subscribed),
                    "success_count": success_count,
                    "fail_count": fail_count,
                },
                is_meaningful_contact=False,
            )
            db.add(entry)
            await db.flush()
        except Exception as al_exc:
            logger.error(f"❌ Failed to log webhook activity for lead {lead_id}: {al_exc}")

    except Exception as exc:
        # Webhook engine must NEVER raise to callers — log and absorb
        logger.error(
            f"❌ fire_webhook fatal error for event='{event_type}', lead={lead_id}: {exc}"
        )
