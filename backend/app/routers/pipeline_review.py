"""
Pipeline Review Router — /api/v1/pipeline/

Manage the fuzzy match review queue and enrichment queue.

Endpoints:
  GET  /pipeline/fuzzy-review          — List unreviewed fuzzy match pairs
  POST /pipeline/fuzzy-review/{id}/merge   — Merge duplicate leads
  POST /pipeline/fuzzy-review/{id}/dismiss — Dismiss as not a duplicate
  GET  /pipeline/enrichment-queue      — List leads needing enrichment
  GET  /pipeline/stats                 — Pipeline statistics (counts by pipeline_status)
"""

from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_tl_plus
from app.database import get_db
from app.models import (
    ActivityType,
    EnrichmentQueue,
    FuzzyMatchReview,
    Lead,
    LeadActivityLog,
    LeadStatus,
    PipelineStatus,
    User,
)

router = APIRouter()


# ─── GET /pipeline/fuzzy-review ───────────────────────────────────────────────────


@router.get(
    "/fuzzy-review",
    response_model=dict,
    summary="List unreviewed fuzzy match pairs",
    status_code=status.HTTP_200_OK,
)
async def list_fuzzy_review(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    min_score: float = Query(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Minimum match score to include (0-100)",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Lists all unreviewed fuzzy match pairs that require human decision.

    Each pair contains:
    - lead_id_a, lead_id_b: the two leads being compared
    - match_score: Levenshtein similarity (90-100%)
    - match_fields: which fields triggered the match
    - Lead details for both records for side-by-side comparison

    TL+ required — pipeline review is a management-level operation.
    """
    query = (
        select(FuzzyMatchReview)
        .where(
            FuzzyMatchReview.reviewed == False,
            FuzzyMatchReview.match_score >= min_score,
        )
        .order_by(FuzzyMatchReview.match_score.desc())
    )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    reviews = result.scalars().all()

    # Batch-fetch lead details for all pairs
    lead_ids = set()
    for r in reviews:
        lead_ids.add(r.lead_id_a)
        lead_ids.add(r.lead_id_b)

    leads_map: dict[UUID, Lead] = {}
    if lead_ids:
        leads_result = await db.execute(select(Lead).where(Lead.id.in_(lead_ids)))
        for lead in leads_result.scalars().all():
            leads_map[lead.id] = lead

    def _lead_summary(lead_id: UUID) -> dict | None:
        lead = leads_map.get(lead_id)
        if not lead:
            return None
        return {
            "id": str(lead.id),
            "name": f"{lead.first_name} {lead.last_name or ''}".strip(),
            "email": lead.email,
            "phone": lead.phone,
            "lead_source": lead.lead_source,
            "status": lead.status.value,
            "pipeline_status": lead.pipeline_status.value,
            "created_at": lead.created_at.isoformat(),
        }

    items = [
        {
            "id": str(r.id),
            "match_score": r.match_score,
            "match_fields": r.match_fields,
            "created_at": r.created_at.isoformat(),
            "lead_a": _lead_summary(r.lead_id_a),
            "lead_b": _lead_summary(r.lead_id_b),
        }
        for r in reviews
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


# ─── POST /pipeline/fuzzy-review/{id}/merge ───────────────────────────────────────


@router.post(
    "/fuzzy-review/{review_id}/merge",
    response_model=dict,
    summary="Merge two leads — keep lead_a, archive lead_b",
    status_code=status.HTTP_200_OK,
)
async def merge_fuzzy_match(
    review_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Merge a fuzzy match pair by treating lead_a as the canonical record
    and archiving lead_b.

    Merge strategy:
    - lead_a is kept as the primary record (ACTIVE or current status)
    - lead_b is set to TERMINATED status with a note linking to lead_a
    - lead_b's pipeline_status is set to REJECTED
    - Activity logs are preserved on both records

    This is irreversible — the reviewing TL/Manager is responsible for
    verifying the pair is genuinely a duplicate before merging.
    """
    # Fetch the review record
    result = await db.execute(
        select(FuzzyMatchReview).where(FuzzyMatchReview.id == review_id)
    )
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fuzzy match review {review_id} not found",
        )

    if review.reviewed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"This fuzzy match has already been reviewed (action: {review.review_action})",
        )

    # Fetch both leads
    lead_a_result = await db.execute(select(Lead).where(Lead.id == review.lead_id_a))
    lead_a = lead_a_result.scalar_one_or_none()

    lead_b_result = await db.execute(select(Lead).where(Lead.id == review.lead_id_b))
    lead_b = lead_b_result.scalar_one_or_none()

    if not lead_a or not lead_b:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both leads in the fuzzy match pair no longer exist",
        )

    # Archive lead_b (the duplicate)
    lead_b.status = LeadStatus.TERMINATED
    lead_b.pipeline_status = PipelineStatus.REJECTED
    if not lead_b.notes:
        lead_b.notes = ""
    lead_b.notes += f"\n[MERGED] Duplicate of lead {lead_a.id} — merged by {current_user.email} on {datetime.now(timezone.utc).isoformat()}"

    # Log activity on both leads
    now = datetime.now(timezone.utc)
    db.add(LeadActivityLog(
        lead_id=lead_a.id,
        activity_type=ActivityType.STATUS_CHANGED,
        performed_by_id=current_user.id,
        description=f"Duplicate lead {lead_b.id} merged into this record",
        activity_metadata={"merged_lead_id": str(lead_b.id), "review_id": str(review_id)},
    ))
    db.add(LeadActivityLog(
        lead_id=lead_b.id,
        activity_type=ActivityType.STATUS_CHANGED,
        performed_by_id=current_user.id,
        description=f"Merged into lead {lead_a.id} — this record is now terminated",
        activity_metadata={"primary_lead_id": str(lead_a.id), "review_id": str(review_id)},
    ))

    # Mark review as completed
    review.reviewed = True
    review.review_action = "merged"
    review.reviewed_by_id = current_user.id
    review.reviewed_at = now

    await db.commit()

    logger.info(
        f"🔗 Fuzzy match merged: lead {lead_a.id} ← {lead_b.id} (review={review_id}) "
        f"by {current_user.email}"
    )
    return {
        "detail": f"Lead {lead_b.id} has been merged into {lead_a.id}",
        "primary_lead_id": str(lead_a.id),
        "archived_lead_id": str(lead_b.id),
        "review_id": str(review_id),
    }


# ─── POST /pipeline/fuzzy-review/{id}/dismiss ────────────────────────────────────


@router.post(
    "/fuzzy-review/{review_id}/dismiss",
    response_model=dict,
    summary="Dismiss a fuzzy match pair as not a duplicate",
    status_code=status.HTTP_200_OK,
)
async def dismiss_fuzzy_match(
    review_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Dismiss a fuzzy match pair — confirming the two leads are NOT duplicates.

    After dismissal:
    - Both leads remain in their current state
    - lead_b's pipeline_status is advanced to READY (if still FUZZY_FLAGGED)
    - Review is marked as 'dismissed' — won't appear in the review queue again
    """
    result = await db.execute(
        select(FuzzyMatchReview).where(FuzzyMatchReview.id == review_id)
    )
    review = result.scalar_one_or_none()

    if not review:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Fuzzy match review {review_id} not found",
        )

    if review.reviewed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"This fuzzy match has already been reviewed (action: {review.review_action})",
        )

    # If lead_b is still stuck in FUZZY_FLAGGED, advance it to READY
    lead_b_result = await db.execute(
        select(Lead).where(Lead.id == review.lead_id_b)
    )
    lead_b = lead_b_result.scalar_one_or_none()

    if lead_b and lead_b.pipeline_status == PipelineStatus.FUZZY_FLAGGED:
        lead_b.pipeline_status = PipelineStatus.READY
        logger.info(f"📋 Lead {lead_b.id} advanced from FUZZY_FLAGGED → READY after dismiss")

    # Mark review as dismissed
    now = datetime.now(timezone.utc)
    review.reviewed = True
    review.review_action = "dismissed"
    review.reviewed_by_id = current_user.id
    review.reviewed_at = now

    await db.commit()

    logger.info(
        f"✅ Fuzzy match dismissed: review={review_id} by {current_user.email}"
    )
    return {
        "detail": "Fuzzy match pair dismissed — leads confirmed as separate records",
        "review_id": str(review_id),
        "lead_a_id": str(review.lead_id_a),
        "lead_b_id": str(review.lead_id_b),
    }


# ─── GET /pipeline/enrichment-queue ──────────────────────────────────────────────


@router.get(
    "/enrichment-queue",
    response_model=dict,
    summary="List leads in the enrichment queue (missing data)",
    status_code=status.HTTP_200_OK,
)
async def get_enrichment_queue(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    resolved: bool = Query(default=False, description="Include resolved entries"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Returns leads that are in the Enrichment Bucket — incomplete leads
    awaiting missing data (phone, email, consent, etc.).

    These leads cannot proceed through the pipeline until enriched.
    TL+ can view and manually trigger enrichment or archive stale entries.
    """
    query = select(EnrichmentQueue)
    if not resolved:
        query = query.where(EnrichmentQueue.resolved == False)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(EnrichmentQueue.created_at.asc()).offset(offset).limit(page_size)
    )
    entries = result.scalars().all()

    # Batch-fetch associated lead details
    lead_ids = [e.lead_id for e in entries]
    leads_map: dict[UUID, Lead] = {}
    if lead_ids:
        leads_result = await db.execute(select(Lead).where(Lead.id.in_(lead_ids)))
        for lead in leads_result.scalars().all():
            leads_map[lead.id] = lead

    items = []
    for entry in entries:
        lead = leads_map.get(entry.lead_id)
        items.append({
            "id": str(entry.id),
            "lead_id": str(entry.lead_id),
            "lead_name": (
                f"{lead.first_name} {lead.last_name or ''}".strip() if lead else "Unknown"
            ),
            "lead_email": lead.email if lead else None,
            "lead_phone": lead.phone if lead else None,
            "missing_fields": entry.missing_fields,
            "enrichment_attempts": entry.enrichment_attempts,
            "last_attempt_at": entry.last_attempt_at.isoformat() if entry.last_attempt_at else None,
            "resolved": entry.resolved,
            "resolved_at": entry.resolved_at.isoformat() if entry.resolved_at else None,
            "created_at": entry.created_at.isoformat(),
        })

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items,
    }


# ─── GET /pipeline/stats ──────────────────────────────────────────────────────────


@router.get(
    "/stats",
    response_model=dict,
    summary="Pipeline statistics — counts by pipeline_status",
    status_code=status.HTTP_200_OK,
)
async def get_pipeline_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Returns a summary count of leads grouped by pipeline_status.

    Useful for monitoring the pipeline health:
    - How many are in RAW (just created, awaiting pipeline)
    - How many are in CLEANING (pipeline running)
    - How many are FUZZY_FLAGGED (awaiting human review)
    - How many are ENRICHMENT_NEEDED (incomplete data)
    - How many are READY (passed all checks, awaiting assignment)
    - How many are ASSIGNED (assigned to agents)
    - How many are REJECTED (failed pipeline checks)

    Also includes counts for fuzzy_review (pending/reviewed) and
    enrichment_queue (pending/resolved).
    """
    # Pipeline status breakdown
    pipeline_result = await db.execute(
        select(Lead.pipeline_status, func.count(Lead.id).label("count"))
        .group_by(Lead.pipeline_status)
        .order_by(Lead.pipeline_status)
    )
    pipeline_counts = {row.pipeline_status.value: row.count for row in pipeline_result.all()}

    # Fuzzy review queue stats
    fuzzy_pending_result = await db.execute(
        select(func.count(FuzzyMatchReview.id)).where(FuzzyMatchReview.reviewed == False)
    )
    fuzzy_pending = fuzzy_pending_result.scalar_one()

    fuzzy_reviewed_result = await db.execute(
        select(func.count(FuzzyMatchReview.id)).where(FuzzyMatchReview.reviewed == True)
    )
    fuzzy_reviewed = fuzzy_reviewed_result.scalar_one()

    # Enrichment queue stats
    enrichment_pending_result = await db.execute(
        select(func.count(EnrichmentQueue.id)).where(EnrichmentQueue.resolved == False)
    )
    enrichment_pending = enrichment_pending_result.scalar_one()

    enrichment_resolved_result = await db.execute(
        select(func.count(EnrichmentQueue.id)).where(EnrichmentQueue.resolved == True)
    )
    enrichment_resolved = enrichment_resolved_result.scalar_one()

    # Total leads
    total_result = await db.execute(select(func.count(Lead.id)))
    total_leads = total_result.scalar_one()

    logger.debug(f"📊 Pipeline stats fetched by {current_user.email}")

    return {
        "total_leads": total_leads,
        "pipeline_status_breakdown": pipeline_counts,
        "fuzzy_review": {
            "pending": fuzzy_pending,
            "reviewed_total": fuzzy_reviewed,
        },
        "enrichment_queue": {
            "pending": enrichment_pending,
            "resolved": enrichment_resolved,
        },
        # Convenience computed stats
        "pipeline_health": {
            "ready_pct": round(
                (pipeline_counts.get("ready", 0) / total_leads * 100), 2
            ) if total_leads > 0 else 0.0,
            "rejected_pct": round(
                (pipeline_counts.get("rejected", 0) / total_leads * 100), 2
            ) if total_leads > 0 else 0.0,
            "blocked_pct": round(
                (
                    (pipeline_counts.get("fuzzy_flagged", 0) + pipeline_counts.get("enrichment_needed", 0))
                    / total_leads * 100
                ),
                2,
            ) if total_leads > 0 else 0.0,
        },
    }
