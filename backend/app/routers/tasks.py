"""
Tasks Router — /api/v1/tasks/

All task management endpoints including categories and labels CRUD.

Tasks:
  GET    /tasks                       — List tasks (TL+ sees team, agents see own)
  POST   /tasks                       — Create task
  GET    /tasks/{id}                  — Get single task
  PUT    /tasks/{id}                  — Update task
  DELETE /tasks/{id}                  — Soft-delete (TL+)

Categories:
  GET    /tasks/categories            — List categories
  POST   /tasks/categories            — Create category (TL+)
  PUT    /tasks/categories/{id}       — Update category (TL+)
  DELETE /tasks/categories/{id}       — Deactivate category (Admin)

Labels:
  GET    /tasks/labels                — List labels
  POST   /tasks/labels                — Create label (TL+)
  PUT    /tasks/labels/{id}           — Update label (TL+)
  DELETE /tasks/labels/{id}           — Deactivate label (Admin)

IMPORTANT: Static routes (categories, labels) are declared BEFORE /{task_id}.
"""

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from loguru import logger
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    get_current_active_user,
    require_admin,
    require_tl_plus,
)
from app.database import get_db
from app.models import Task, TaskCategory, TaskLabel, User

router = APIRouter()


# ─── Helpers ──────────────────────────────────────────────────────────────────


def _serialize_task(t: Task) -> dict:
    return {
        "id": str(t.id),
        "title": t.title,
        "description": t.description,
        "status": t.status,
        "category_id": str(t.category_id) if t.category_id else None,
        "contact_id": str(t.contact_id) if t.contact_id else None,
        "start_date": t.start_date.isoformat() if t.start_date else None,
        "due_date": t.due_date.isoformat() if t.due_date else None,
        "without_due_date": t.without_due_date,
        "assigned_to_id": str(t.assigned_to_id),
        "label_id": str(t.label_id) if t.label_id else None,
        "created_by_id": str(t.created_by_id),
        "created_at": t.created_at.isoformat() if t.created_at else None,
        "updated_at": t.updated_at.isoformat() if t.updated_at else None,
    }


def _serialize_category(c: TaskCategory) -> dict:
    return {
        "id": str(c.id),
        "name": c.name,
        "is_active": c.is_active,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def _serialize_label(l: TaskLabel) -> dict:
    return {
        "id": str(l.id),
        "name": l.name,
        "color": l.color,
        "is_active": l.is_active,
        "created_at": l.created_at.isoformat() if l.created_at else None,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Categories (static routes — BEFORE /{task_id}) ───────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/categories",
    response_model=dict,
    summary="List task categories",
    status_code=status.HTTP_200_OK,
)
async def list_categories(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """List all task categories. Available to all authenticated roles."""
    query = select(TaskCategory)
    if is_active is not None:
        query = query.where(TaskCategory.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(TaskCategory.name.asc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_category(c) for c in items],
    }


@router.post(
    "/categories",
    response_model=dict,
    summary="Create a task category (TL+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """Create a new TaskCategory. Requires TL or higher."""
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=422, detail="'name' is required")

    existing = await db.execute(select(TaskCategory).where(TaskCategory.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Category '{name}' already exists")

    record = TaskCategory(name=name, is_active=True)
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ TaskCategory created: '{name}' by {current_user.email}")
    return _serialize_category(record)


@router.put(
    "/categories/{category_id}",
    response_model=dict,
    summary="Update a task category (TL+)",
    status_code=status.HTTP_200_OK,
)
async def update_category(
    category_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """Update a TaskCategory. Requires TL or higher."""
    result = await db.execute(
        select(TaskCategory).where(TaskCategory.id == category_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail=f"Category {category_id} not found")

    if "name" in payload:
        name = (payload["name"] or "").strip()
        if not name:
            raise HTTPException(status_code=422, detail="'name' cannot be empty")
        record.name = name
    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)
    return _serialize_category(record)


@router.delete(
    "/categories/{category_id}",
    summary="Deactivate a task category (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_category(
    category_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Soft-deactivate a TaskCategory. Admin only."""
    result = await db.execute(
        select(TaskCategory).where(TaskCategory.id == category_id)
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail=f"Category {category_id} not found")

    record.is_active = False
    await db.commit()
    return {"detail": f"Category '{record.name}' deactivated"}


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Labels (static routes — BEFORE /{task_id}) ───────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/labels",
    response_model=dict,
    summary="List task labels",
    status_code=status.HTTP_200_OK,
)
async def list_labels(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    is_active: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """List all task labels. Available to all authenticated roles."""
    query = select(TaskLabel)
    if is_active is not None:
        query = query.where(TaskLabel.is_active == is_active)

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(TaskLabel.name.asc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_label(l) for l in items],
    }


@router.post(
    "/labels",
    response_model=dict,
    summary="Create a task label (TL+)",
    status_code=status.HTTP_201_CREATED,
)
async def create_label(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Create a new TaskLabel. Requires TL or higher.
    Body: { "name": str, "color": str (hex or CSS name) }
    """
    name = (payload.get("name") or "").strip()
    color = (payload.get("color") or "").strip()

    if not name:
        raise HTTPException(status_code=422, detail="'name' is required")
    if not color:
        raise HTTPException(status_code=422, detail="'color' is required")

    existing = await db.execute(select(TaskLabel).where(TaskLabel.name == name))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail=f"Label '{name}' already exists")

    record = TaskLabel(name=name, color=color, is_active=True)
    db.add(record)
    await db.commit()
    await db.refresh(record)

    logger.info(f"✅ TaskLabel created: '{name}' by {current_user.email}")
    return _serialize_label(record)


@router.put(
    "/labels/{label_id}",
    response_model=dict,
    summary="Update a task label (TL+)",
    status_code=status.HTTP_200_OK,
)
async def update_label(
    label_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """Update a TaskLabel. Requires TL or higher."""
    result = await db.execute(select(TaskLabel).where(TaskLabel.id == label_id))
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail=f"Label {label_id} not found")

    if "name" in payload:
        record.name = (payload["name"] or "").strip()
    if "color" in payload:
        record.color = (payload["color"] or "").strip()
    if "is_active" in payload:
        record.is_active = bool(payload["is_active"])

    await db.commit()
    await db.refresh(record)
    return _serialize_label(record)


@router.delete(
    "/labels/{label_id}",
    summary="Deactivate a task label (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def deactivate_label(
    label_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """Soft-deactivate a TaskLabel. Admin only."""
    result = await db.execute(select(TaskLabel).where(TaskLabel.id == label_id))
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail=f"Label {label_id} not found")

    record.is_active = False
    await db.commit()
    return {"detail": f"Label '{record.name}' deactivated"}


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Tasks CRUD ────────────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "",
    response_model=dict,
    summary="List tasks (TL+ sees team, agents see own)",
    status_code=status.HTTP_200_OK,
)
async def list_tasks(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    search: Optional[str] = Query(default=None, description="Search by title"),
    task_status: Optional[str] = Query(default=None, description="Filter by status"),
    assigned_to_id: Optional[UUID] = Query(default=None),
    category_id: Optional[UUID] = Query(default=None),
    label_id: Optional[UUID] = Query(default=None),
    overdue_only: bool = Query(default=False, description="Only show overdue tasks"),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Paginated list of tasks.

    Role-based scoping:
    - Sales Executive: sees only tasks assigned to themselves
    - TL: sees tasks assigned to themselves OR any member of their team
    - Sales Head / Admin: sees all tasks
    """
    query = select(Task)

    # Role-based scope
    if current_user.role == "Sales Executive":
        # Agents see only tasks assigned to them
        query = query.where(Task.assigned_to_id == current_user.id)
    elif current_user.role == "TL":
        # TL sees their own tasks + team members' tasks
        # Pull team member IDs
        team_member_sq = (
            select(User.id)
            .where(User.team_id == current_user.team_id, User.is_active == True)  # noqa: E712
            .scalar_subquery()
        )
        query = query.where(
            or_(
                Task.assigned_to_id == current_user.id,
                Task.assigned_to_id.in_(team_member_sq),
            )
        )
    # Admin / Sales Head / Manager see all tasks (no filter)

    # Filters
    if search:
        query = query.where(Task.title.ilike(f"%{search.strip()}%"))
    if task_status:
        query = query.where(Task.status == task_status)
    if assigned_to_id:
        query = query.where(Task.assigned_to_id == assigned_to_id)
    if category_id:
        query = query.where(Task.category_id == category_id)
    if label_id:
        query = query.where(Task.label_id == label_id)
    if overdue_only:
        now = datetime.now(timezone.utc)
        query = query.where(
            Task.due_date < now,
            Task.status != "Complete",
            Task.without_due_date == False,  # noqa: E712
        )

    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar_one()

    # Sorting
    sort_map = {
        "created_at": Task.created_at,
        "updated_at": Task.updated_at,
        "due_date": Task.due_date,
        "start_date": Task.start_date,
        "title": Task.title,
        "status": Task.status,
    }
    sort_col = sort_map.get(sort_by, Task.created_at)
    query = query.order_by(
        sort_col.asc() if sort_order == "asc" else sort_col.desc()
    )

    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    items = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_serialize_task(t) for t in items],
    }


@router.post(
    "",
    response_model=dict,
    summary="Create a new task",
    status_code=status.HTTP_201_CREATED,
)
async def create_task(
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Create a new task and assign it to an agent or yourself.

    Required body:
      - title (str)
      - start_date (ISO datetime)
      - assigned_to_id (UUID)

    Optional:
      - description, category_id, contact_id, due_date,
        without_due_date, label_id
    """
    title = (payload.get("title") or "").strip()
    if not title:
        raise HTTPException(status_code=422, detail="'title' is required")

    start_date_raw = payload.get("start_date")
    if not start_date_raw:
        raise HTTPException(status_code=422, detail="'start_date' is required")
    try:
        start_date = datetime.fromisoformat(str(start_date_raw))
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid 'start_date' format. Use ISO 8601.")

    assigned_to_raw = payload.get("assigned_to_id")
    if not assigned_to_raw:
        raise HTTPException(status_code=422, detail="'assigned_to_id' is required")
    assigned_to_id = UUID(str(assigned_to_raw))

    # Validate assignee exists
    assignee_result = await db.execute(
        select(User).where(User.id == assigned_to_id, User.is_active == True)  # noqa: E712
    )
    if not assignee_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail=f"User {assigned_to_id} not found or inactive")

    # Parse optional due_date
    due_date = None
    due_raw = payload.get("due_date")
    if due_raw:
        try:
            due_date = datetime.fromisoformat(str(due_raw))
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid 'due_date' format. Use ISO 8601.")

    task = Task(
        title=title,
        description=payload.get("description"),
        category_id=UUID(str(payload["category_id"])) if payload.get("category_id") else None,
        contact_id=UUID(str(payload["contact_id"])) if payload.get("contact_id") else None,
        start_date=start_date,
        due_date=due_date,
        without_due_date=bool(payload.get("without_due_date", False)),
        assigned_to_id=assigned_to_id,
        label_id=UUID(str(payload["label_id"])) if payload.get("label_id") else None,
        status=payload.get("status", "Incomplete"),
        created_by_id=current_user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)

    logger.info(f"✅ Task created: '{title}' by {current_user.email} → {assigned_to_id}")
    return _serialize_task(task)


@router.get(
    "/{task_id}",
    response_model=dict,
    summary="Get a single task",
    status_code=status.HTTP_200_OK,
)
async def get_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Retrieve a single task by ID.
    Sales Executives can only access tasks assigned to them.
    TL can access their own + team tasks.
    """
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    # Role-scope access check
    if current_user.role == "Sales Executive" and str(task.assigned_to_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="You do not have access to this task")

    if current_user.role == "TL":
        # TL can access their own or any team member's task
        if str(task.assigned_to_id) != str(current_user.id):
            # Check if assignee is in TL's team
            assignee_result = await db.execute(
                select(User).where(
                    User.id == task.assigned_to_id,
                    User.team_id == current_user.team_id,
                )
            )
            if not assignee_result.scalar_one_or_none():
                raise HTTPException(
                    status_code=403, detail="Task not in your team scope"
                )

    return _serialize_task(task)


@router.put(
    "/{task_id}",
    response_model=dict,
    summary="Update a task",
    status_code=status.HTTP_200_OK,
)
async def update_task(
    task_id: UUID,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    Partial update of a task.
    Agents can only update tasks assigned to them.
    TL+ can update any task in scope.
    """
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    # Access check for agents
    if current_user.role == "Sales Executive" and str(task.assigned_to_id) != str(current_user.id):
        raise HTTPException(status_code=403, detail="You can only update tasks assigned to you")

    # Apply simple field updates
    simple_fields = ("title", "description", "status", "without_due_date")
    for field in simple_fields:
        if field in payload:
            setattr(task, field, payload[field])

    # Date fields
    if "start_date" in payload and payload["start_date"]:
        task.start_date = datetime.fromisoformat(str(payload["start_date"]))
    if "due_date" in payload:
        task.due_date = datetime.fromisoformat(str(payload["due_date"])) if payload["due_date"] else None

    # UUID FK fields
    uuid_fields = ("category_id", "contact_id", "label_id", "assigned_to_id")
    for field in uuid_fields:
        if field in payload:
            val = payload[field]
            setattr(task, field, UUID(str(val)) if val else None)

    await db.commit()
    await db.refresh(task)

    logger.info(f"✏️  Task updated: {task_id} by {current_user.email}")
    return _serialize_task(task)


@router.delete(
    "/{task_id}",
    summary="Delete a task (TL+ only)",
    status_code=status.HTTP_200_OK,
)
async def delete_task(
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_tl_plus),
) -> dict:
    """
    Hard-delete a task record. TL+ only.
    Tasks are small operational records so hard delete is acceptable here.
    """
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")

    await db.delete(task)
    await db.commit()

    logger.info(f"🗑️  Task deleted: {task_id} by {current_user.email}")
    return {"detail": f"Task {task_id} has been deleted"}
