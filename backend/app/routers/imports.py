"""
Bulk Import Router — /api/v1/imports/

Handle CSV bulk imports of leads — inline processing (no Celery required).

Endpoints:
  POST /imports/csv   — Upload CSV, process rows directly and return summary
"""

import io
import csv
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.__init__ import get_current_active_user
from app.database import get_db
from app.models import User, UserRoleEnum, Lead, LeadIdentity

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

# Required columns in the CSV — at minimum need a name or first_name
REQUIRED_COLUMNS = {"name"} | {"first_name"}
OPTIONAL_COLUMNS = {
    "last_name", "email", "phone", "lead_source", "lead_type", "remarks",
    "mobile", "country", "state", "city", "address",
}


@router.post(
    "/csv",
    summary="Upload CSV file to bulk import leads",
    status_code=status.HTTP_200_OK,
)
async def upload_csv(
    file: UploadFile = File(..., description="CSV file containing lead data"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """
    Upload a CSV file to bulk import leads into the system.

    Each row is processed directly — a Lead record is created for each valid row.

    CSV must have at minimum: name OR first_name column.
    Optional: last_name, email, phone/mobile, lead_source, remarks, country, state, city

    Max file size: 10 MB. Max rows: 5,000 per batch.
    """
    # Validate file type (be lenient — browser CSV may send various content types)
    content_type = file.content_type or ""
    if content_type and content_type not in ALLOWED_CONTENT_TYPES and "csv" not in content_type and "text" not in content_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type '{content_type}'. Please upload a CSV file.",
        )

    # Read file content (enforce size limit)
    content = await file.read(MAX_FILE_SIZE_BYTES + 1)
    if len(content) > MAX_FILE_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large. Maximum allowed size is 10 MB",
        )

    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    # Parse CSV
    try:
        text_content = content.decode("utf-8-sig")  # Handle BOM from Excel
        reader = csv.DictReader(io.StringIO(text_content))
        headers = set(h.strip().lower() for h in (reader.fieldnames or []))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not parse CSV file: {str(e)}. Ensure UTF-8 encoding.",
        )

    # Validate at least one name-like column exists
    has_name = "name" in headers or "first_name" in headers
    if not has_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV must have a 'name' or 'first_name' column. Found: {sorted(headers)}",
        )

    # Read all rows
    rows = list(reader)
    total_rows = len(rows)

    if total_rows == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file has no data rows (only headers found)",
        )

    if total_rows > 5_000:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"CSV file has {total_rows} rows. Maximum allowed is 5,000 rows per batch.",
        )

    # Process each row and create Lead records
    success_count = 0
    failed_count = 0
    errors = []

    for i, row in enumerate(rows, start=2):  # start=2 because row 1 is header
        try:
            # Normalize keys
            norm_row = {k.strip().lower(): v.strip() for k, v in row.items() if v and v.strip()}

            # Build name
            if "name" in norm_row:
                name = norm_row["name"]
            elif "first_name" in norm_row:
                name = norm_row.get("first_name", "")
                if "last_name" in norm_row:
                    name = f"{name} {norm_row['last_name']}".strip()

            if not name:
                failed_count += 1
                errors.append({"row": i, "reason": "Name is empty"})
                continue

            # Create Lead
            lead = Lead(
                name=name,
                current_stage="New",
                status="Active",
                lead_type="Self-Sourced",
                lead_score=50,
                primary_owner_id=current_user.id,
            )
            db.add(lead)
            await db.flush()  # Get the lead ID

            # Add identities for phone and email
            phone = norm_row.get("phone") or norm_row.get("mobile")
            if phone:
                identity = LeadIdentity(
                    lead_id=lead.id,
                    identity_type="phone_raw",
                    raw_value=phone,
                    normalized_value=phone,
                )
                db.add(identity)

            email = norm_row.get("email")
            if email and "@" in email:
                identity = LeadIdentity(
                    lead_id=lead.id,
                    identity_type="email_normalized",
                    raw_value=email,
                    normalized_value=email.lower(),
                )
                db.add(identity)

            success_count += 1

        except Exception as e:
            failed_count += 1
            errors.append({"row": i, "reason": str(e)})
            continue

    # Commit all successful leads
    try:
        await db.commit()
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database error while saving leads: {str(e)}",
        )

    logger.info(
        f"CSV Import complete: {success_count} created, {failed_count} failed "
        f"from {file.filename} by {current_user.email}"
    )

    return {
        "status": "completed",
        "filename": file.filename,
        "total_rows": total_rows,
        "success_rows": success_count,
        "failed_rows": failed_count,
        "errors": errors[:20],  # Return first 20 errors max
        "message": f"Successfully imported {success_count} of {total_rows} leads.",
    }
