"""
Permissions Router — /api/v1/permissions/

Admin-only endpoints for managing role-based permissions and menu visibility.

Role Permissions:
  GET  /permissions/{role}             — Get all module permissions for a role
  POST /permissions/{role}             — Upsert module permission for a role

Menu Assignments:
  GET  /permissions/{role}/menu        — Get menu visibility for a role
  POST /permissions/{role}/menu        — Upsert a menu key for a role
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.database import get_db
from app.models import MenuAssignment, RolePermission, User

router = APIRouter()

# Valid roles that can have permissions configured
VALID_ROLES = ("Admin", "Sales Head", "Manager", "TL", "Sales Executive")


def _validate_role(role: str) -> None:
    """Raise 422 if the supplied role string is not recognised."""
    if role not in VALID_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown role '{role}'. Valid roles: {list(VALID_ROLES)}",
        )


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Role Permissions ─────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/{role}",
    response_model=dict,
    summary="Get all module permissions for a role (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def get_role_permissions(
    role: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Return all RolePermission rows for the given role.
    Each row represents one module with can_view/can_add/can_edit/can_delete flags.
    """
    _validate_role(role)

    result = await db.execute(
        select(RolePermission)
        .where(RolePermission.role == role)
        .order_by(RolePermission.module.asc())
    )
    perms = result.scalars().all()

    return {
        "role": role,
        "permissions": [
            {
                "id": str(p.id),
                "module": p.module,
                "can_view": p.can_view,
                "can_add": p.can_add,
                "can_edit": p.can_edit,
                "can_delete": p.can_delete,
                "updated_at": p.updated_at.isoformat() if p.updated_at else None,
            }
            for p in perms
        ],
    }


@router.post(
    "/{role}",
    response_model=dict,
    summary="Upsert module permission for a role (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def upsert_role_permission(
    role: str,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Create or update a single module permission for the given role.
    Uses the unique (role, module) constraint to upsert.

    Body:
      - module (str, required): Module identifier, e.g. 'contacts', 'leads'
      - can_view (bool, default=False)
      - can_add (bool, default=False)
      - can_edit (bool, default=False)
      - can_delete (bool, default=False)
    """
    _validate_role(role)

    module = (payload.get("module") or "").strip()
    if not module:
        raise HTTPException(status_code=422, detail="'module' is required")

    can_view = bool(payload.get("can_view", False))
    can_add = bool(payload.get("can_add", False))
    can_edit = bool(payload.get("can_edit", False))
    can_delete = bool(payload.get("can_delete", False))

    # Fetch existing or create new
    result = await db.execute(
        select(RolePermission).where(
            RolePermission.role == role,
            RolePermission.module == module,
        )
    )
    perm = result.scalar_one_or_none()

    if perm:
        # Update existing
        perm.can_view = can_view
        perm.can_add = can_add
        perm.can_edit = can_edit
        perm.can_delete = can_delete
        action = "updated"
    else:
        # Create new
        perm = RolePermission(
            role=role,
            module=module,
            can_view=can_view,
            can_add=can_add,
            can_edit=can_edit,
            can_delete=can_delete,
        )
        db.add(perm)
        action = "created"

    await db.commit()
    await db.refresh(perm)

    logger.info(
        f"🔐 RolePermission {action}: role={role}, module={module} by {current_user.email}"
    )
    return {
        "id": str(perm.id),
        "role": perm.role,
        "module": perm.module,
        "can_view": perm.can_view,
        "can_add": perm.can_add,
        "can_edit": perm.can_edit,
        "can_delete": perm.can_delete,
        "action": action,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# ─── Menu Assignments ─────────────────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════════


@router.get(
    "/{role}/menu",
    response_model=dict,
    summary="Get menu visibility assignments for a role (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def get_menu_assignments(
    role: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Return all MenuAssignment rows for the given role, ordered by sort_order.
    Each row specifies whether a given menu_key is visible for the role.
    """
    _validate_role(role)

    result = await db.execute(
        select(MenuAssignment)
        .where(MenuAssignment.role == role)
        .order_by(MenuAssignment.sort_order.asc(), MenuAssignment.menu_key.asc())
    )
    assignments = result.scalars().all()

    return {
        "role": role,
        "menu": [
            {
                "id": str(a.id),
                "menu_key": a.menu_key,
                "is_visible": a.is_visible,
                "sort_order": a.sort_order,
            }
            for a in assignments
        ],
    }


@router.post(
    "/{role}/menu",
    response_model=dict,
    summary="Upsert menu assignment for a role (Admin only)",
    status_code=status.HTTP_200_OK,
)
async def upsert_menu_assignment(
    role: str,
    payload: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
) -> dict:
    """
    Create or update a single menu assignment for the given role.
    Uses the unique (role, menu_key) constraint to upsert.

    Body:
      - menu_key (str, required): Menu identifier, e.g. 'contacts', 'reports.sla'
      - is_visible (bool, default=True)
      - sort_order (int, default=0)
    """
    _validate_role(role)

    menu_key = (payload.get("menu_key") or "").strip()
    if not menu_key:
        raise HTTPException(status_code=422, detail="'menu_key' is required")

    is_visible = bool(payload.get("is_visible", True))
    sort_order = int(payload.get("sort_order", 0))

    # Fetch existing or create
    result = await db.execute(
        select(MenuAssignment).where(
            MenuAssignment.role == role,
            MenuAssignment.menu_key == menu_key,
        )
    )
    assignment = result.scalar_one_or_none()

    if assignment:
        assignment.is_visible = is_visible
        assignment.sort_order = sort_order
        action = "updated"
    else:
        assignment = MenuAssignment(
            role=role,
            menu_key=menu_key,
            is_visible=is_visible,
            sort_order=sort_order,
        )
        db.add(assignment)
        action = "created"

    await db.commit()
    await db.refresh(assignment)

    logger.info(
        f"📋 MenuAssignment {action}: role={role}, menu_key={menu_key} by {current_user.email}"
    )
    return {
        "id": str(assignment.id),
        "role": assignment.role,
        "menu_key": assignment.menu_key,
        "is_visible": assignment.is_visible,
        "sort_order": assignment.sort_order,
        "action": action,
    }
