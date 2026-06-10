"""
Webhooks Router — /api/v1/webhooks/

Manage outbound webhook endpoint registrations and delivery logs.

Endpoints:
  GET    /webhooks               — List registered endpoints (Admin only)
  POST   /webhooks               — Register new endpoint
  PUT    /webhooks/{id}          — Update endpoint
  DELETE /webhooks/{id}          — Deactivate endpoint
  GET    /webhooks/delivery-log  — View recent delivery log entries
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_sales_head_plus
from app.database import get_db
from app.models import User, WebhookDeliveryLog, WebhookEndpoint
from app.schemas import WebhookEndpointCreate, WebhookEndpointResponse

router = APIRouter()


# ─── GET /webhooks ────────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=dict,
    summary="List all registered webhook endpoints (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def list_webhooks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    is_active: bool | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Returns all registered outbound webhook endpoints.
    HMAC secrets are masked in the response (only show first 8 chars).
    Admin only — endpoints contain sensitive URLs and secrets.
    """
    query = select(WebhookEndpoint)
    if is_active is not None:
        query = query.where(WebhookEndpoint.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(WebhookEndpoint.created_at.desc()).offset(offset).limit(page_size)
    )
    endpoints = result.scalars().all()

    items = []
    for ep in endpoints:
        resp = WebhookEndpointResponse.model_validate(ep)
        items.append(resp)

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


# ─── POST /webhooks ───────────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=WebhookEndpointResponse,
    summary="Register a new webhook endpoint",
    status_code=status.HTTP_201_CREATED,
)
async def create_webhook(
    payload: WebhookEndpointCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> WebhookEndpointResponse:
    """
    Register a new outbound webhook endpoint.
    The endpoint will receive POST requests for the specified events.

    Events must be valid WebhookEvent enum values:
    - lead.created, lead.updated, lead.assigned, lead.stage_changed,
      lead.closed, lead.sla_breached, lead.age_breached, lead.opt_out,
      lead.ready_for_assignment

    The HMAC secret (if provided) is used to sign outbound payloads.
    Clients should verify the X-LMS-Signature header on receipt.
    """
    # Validate event names
    from app.models import WebhookEvent
    valid_events = {e.value for e in WebhookEvent}
    invalid = [ev for ev in payload.events if ev not in valid_events]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid event types: {invalid}. Valid: {sorted(valid_events)}",
        )

    # Check for duplicate URL
    existing = await db.execute(
        select(WebhookEndpoint).where(
            WebhookEndpoint.url == payload.url,
            WebhookEndpoint.is_active == True,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"An active webhook endpoint with URL '{payload.url}' already exists",
        )

    endpoint = WebhookEndpoint(
        name=payload.name,
        url=payload.url,
        secret=payload.secret,
        events=payload.events,
        created_by_id=current_user.id,
    )
    db.add(endpoint)
    await db.commit()
    await db.refresh(endpoint)

    logger.info(
        f"🔗 Webhook endpoint registered: {endpoint.name} → {endpoint.url} by {current_user.email}"
    )
    return WebhookEndpointResponse.model_validate(endpoint)


# ─── PUT /webhooks/{id} ───────────────────────────────────────────────────────────


@router.put(
    "/{endpoint_id}",
    response_model=WebhookEndpointResponse,
    summary="Update a webhook endpoint",
    status_code=status.HTTP_200_OK,
)
async def update_webhook(
    endpoint_id: UUID,
    payload: WebhookEndpointCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> WebhookEndpointResponse:
    """
    Update an existing webhook endpoint's configuration.
    Full replacement of all fields (PUT semantics).
    """
    result = await db.execute(
        select(WebhookEndpoint).where(WebhookEndpoint.id == endpoint_id)
    )
    endpoint = result.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook endpoint {endpoint_id} not found",
        )

    # Validate events
    from app.models import WebhookEvent
    valid_events = {e.value for e in WebhookEvent}
    invalid = [ev for ev in payload.events if ev not in valid_events]
    if invalid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid event types: {invalid}",
        )

    endpoint.name = payload.name
    endpoint.url = payload.url
    endpoint.secret = payload.secret
    endpoint.events = payload.events

    await db.commit()
    await db.refresh(endpoint)

    logger.info(
        f"✏️  Webhook endpoint updated: {endpoint.name} ({endpoint_id}) by {current_user.email}"
    )
    return WebhookEndpointResponse.model_validate(endpoint)


# ─── DELETE /webhooks/{id} ────────────────────────────────────────────────────────


@router.delete(
    "/{endpoint_id}",
    summary="Deactivate a webhook endpoint",
    status_code=status.HTTP_200_OK,
)
async def deactivate_webhook(
    endpoint_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    Soft-deactivate a webhook endpoint (sets is_active=False).
    Deactivated endpoints will no longer receive event deliveries.
    Historical delivery logs are preserved.
    """
    result = await db.execute(
        select(WebhookEndpoint).where(WebhookEndpoint.id == endpoint_id)
    )
    endpoint = result.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Webhook endpoint {endpoint_id} not found",
        )

    if not endpoint.is_active:
        return {"detail": f"Webhook endpoint '{endpoint.name}' is already inactive"}

    endpoint.is_active = False
    await db.commit()

    logger.info(
        f"🗑️  Webhook endpoint deactivated: {endpoint.name} ({endpoint_id}) by {current_user.email}"
    )
    return {"detail": f"Webhook endpoint '{endpoint.name}' has been deactivated"}


# ─── GET /webhooks/delivery-log ───────────────────────────────────────────────────


@router.get(
    "/delivery-log",
    response_model=dict,
    summary="View recent webhook delivery log entries",
    status_code=status.HTTP_200_OK,
)
async def get_delivery_log(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    endpoint_id: UUID | None = Query(default=None, description="Filter by endpoint"),
    success: bool | None = Query(default=None, description="Filter by success status"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_sales_head_plus),
) -> dict:
    """
    View the delivery log for all outbound webhook attempts.
    Useful for debugging failed deliveries and checking retry status.
    Includes: endpoint, event_type, HTTP status, response body, attempt count.
    Admin only.
    """
    query = select(WebhookDeliveryLog)
    if endpoint_id:
        query = query.where(WebhookDeliveryLog.endpoint_id == endpoint_id)
    if success is not None:
        query = query.where(WebhookDeliveryLog.success == success)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(WebhookDeliveryLog.created_at.desc()).offset(offset).limit(page_size)
    )
    logs = result.scalars().all()

    items = [
        {
            "id": str(log.id),
            "endpoint_id": str(log.endpoint_id),
            "lead_id": str(log.lead_id) if log.lead_id else None,
            "event_type": log.event_type.value,
            "response_status": log.response_status,
            "success": log.success,
            "attempt_count": log.attempt_count,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }
