"""
Bulk Import Router — /api/v1/imports/

Handle CSV bulk imports of leads.

Endpoints:
  POST /imports/csv   — Upload CSV file, create ImportBatch, enqueue Celery task
  GET  /imports       — List all import batches with status
  GET  /imports/{id}  — Get a specific import batch status and error log
"""

import io
import csv
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from loguru import logger
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import get_current_user, require_tl_plus
from app.database import get_db
from app.models import ImportBatch, User
from app.schemas import ImportBatchResponse

router = APIRouter()

# Maximum allowed file size: 10 MB
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024

# Allowed MIME types for CSV upload
ALLOWED_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "text/plain",
    "application/vnd.ms-excel",
    "application/octet-stream",
}

# Required columns in the CSV
REQUIRED_COLUMNS = {"first_name"}
OPTIONAL_COLUMNS = {
    "last_name", "email", "phone", "lead_source", "lead_type",
    "consent_timestamp", "consent_channel", "utm_source", "utm_medium",
    "utm_campaign", "tags", "notes",
}


# ─── POST /imports/csv ────────────────────────────────────────────────────────────


@router.post(
    "/csv",
    response_model=ImportBatchResponse,
    summary="Upload CSV file to bulk import leads",
    status_code=status.HTTP_202_ACCEPTED,
)
async def upload_csv(
    file: UploadFile = File(..., description="CSV file containing lead data"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> ImportBatchResponse:
    """
    Upload a CSV file to bulk import leads into the system.

    Each row is processed asynchronously by the Celery worker — the same
    pipeline (blacklist → duplicate → regex → scoring) runs per row.

    Returns an ImportBatch record immediately with status='queued'.
    Poll GET /imports/{id} for progress.

    CSV must have at minimum: first_name column.
    Optional: last_name, email, phone, lead_source, lead_type,
              consent_timestamp, consent_channel, utm_*

    Max file size: 10 MB. Max rows: 10,000 per batch.
    """
    # Validate file type
    if file.content_type and file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type '{file.content_type}'. Must be a CSV file.",
        )

    # Read file content (enforce size limit)
    content = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB",
        )

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    # Parse CSV to validate structure and count rows
    try:
        text_content = content.decode("utf-8-sig")  # Handle BOM
        reader = csv.DictReader(io.StringIO(text_content))
        headers = set(reader.fieldnames or [])
    except (UnicodeDecodeError, Exception) as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse CSV file: {str(e)}. Ensure UTF-8 encoding.",
        )

    # Validate required columns
    missing_required = REQUIRED_COLUMNS - headers
    if missing_required:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV is missing required columns: {sorted(missing_required)}. "
                   f"Found columns: {sorted(headers)}",
        )

    # Count rows (read entire CSV for validation — for very large files consider streaming)
    rows = list(reader)
    total_rows = len(rows)

    if total_rows == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file has no data rows (only headers found)",
        )

    if total_rows > 10_000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV file has {total_rows} rows. Maximum allowed is 10,000 rows per batch. "
                   "Split the file and upload in multiple batches.",
        )

    # Create ImportBatch record
    batch = ImportBatch(
        filename=file.filename or "upload.csv",
        total_rows=total_rows,
        status="queued",
        imported_by_id=current_user.id,
    )
    db.add(batch)
    await db.commit()
    await db.refresh(batch)

    logger.info(
        f"📁 Import batch created: {batch.id} — {file.filename} "
        f"({total_rows} rows) by {current_user.email}"
    )

    # Enqueue Celery task with the raw CSV data
    try:
        from app.celery_app import process_import_batch_task  # type: ignore[import]
        process_import_batch_task.delay(str(batch.id), text_content)
        logger.info(f"✅ Celery task enqueued for import batch {batch.id}")
    except ImportError:
        # Development fallback — mark batch as needing processing
        logger.warning(
            f"⚠️  Celery not available — import batch {batch.id} queued but not yet processed. "
            "Start Celery worker to process."
        )

    return ImportBatchResponse.model_validate(batch)


# ─── GET /imports ─────────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=dict,
    summary="List all import batches",
    status_code=status.HTTP_200_OK,
)
async def list_import_batches(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    status_filter: str | None = Query(
        default=None,
        alias="status",
        description="Filter by batch status (queued/processing/completed/failed)",
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Lists all import batches.

    Role scoping:
    - Admin/Manager: see all batches
    - TL/Agent: see only their own batches
    """
    query = select(ImportBatch)

    # Scope TL and Agent to their own batches
    from app.models import UserRole
    if current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        query = query.where(ImportBatch.imported_by_id == current_user.id)

    if status_filter:
        valid_statuses = {"queued", "processing", "completed", "failed"}
        if status_filter not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status filter '{status_filter}'. Valid: {sorted(valid_statuses)}",
            )
        query = query.where(ImportBatch.status == status_filter)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(ImportBatch.created_at.desc()).offset(offset).limit(page_size)
    )
    batches = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [ImportBatchResponse.model_validate(b) for b in batches],
    }


# ─── GET /imports/{id} ────────────────────────────────────────────────────────────


@router.get(
    "/{batch_id}",
    response_model=dict,
    summary="Get import batch status and error log",
    status_code=status.HTTP_200_OK,
)
async def get_import_batch(
    batch_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """
    Returns detailed status of an import batch including:
    - Processing progress (processed_rows / total_rows)
    - Success/failure row counts
    - Per-row error log (if any rows failed validation or pipeline rejection)

    Agents and TLs can only view their own batches.
    """
    result = await db.execute(
        select(ImportBatch).where(ImportBatch.id == batch_id)
    )
    batch = result.scalar_one_or_none()

    if not batch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Import batch {batch_id} not found",
        )

    # Access control — non-admin can only see their own batches
    from app.models import UserRole
    if (
        current_user.role not in (UserRole.ADMIN, UserRole.MANAGER)
        and str(batch.imported_by_id) != str(current_user.id)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this import batch",
        )

    # Calculate progress percentage
    progress_pct = 0.0
    if batch.total_rows and batch.total_rows > 0:
        progress_pct = round((batch.processed_rows / batch.total_rows) * 100, 1)

    return {
        "id": str(batch.id),
        "filename": batch.filename,
        "status": batch.status,
        "total_rows": batch.total_rows,
        "processed_rows": batch.processed_rows,
        "success_rows": batch.success_rows,
        "failed_rows": batch.failed_rows,
        "progress_pct": progress_pct,
        "error_log": batch.error_log,  # List of {row, reason} dicts
        "imported_by_id": str(batch.imported_by_id),
        "started_at": batch.started_at.isoformat() if batch.started_at else None,
        "completed_at": batch.completed_at.isoformat() if batch.completed_at else None,
        "created_at": batch.created_at.isoformat(),
    }
