"""
Auth utilities: JWT, OTP, password hashing, RBAC enforcement.

Flow:
  1. POST /auth/login  → validate bcrypt → issue OTP (Redis, 5min) → email OTP
  2. POST /auth/verify-otp → validate OTP → issue JWT (role + team_id stamped)
  3. JWT protected routes use get_current_active_user_with_scope(required_roles)
"""

import random
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional, Union
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from loguru import logger
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.database import get_db
from app.models import User, RolePermission

# ─── Password hashing (bcrypt) ───────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ─── OAuth2 scheme ────────────────────────────────────────────────────────────
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


# ─── Role hierarchy (ordered low → high privilege) ───────────────────────────
ROLE_HIERARCHY: List[str] = [
    "Sales Executive",
    "TL",
    "Sales Head",
    "Manager",   # alias for Sales Head
    "Admin",
]

def role_rank(role: str) -> int:
    try:
        return ROLE_HIERARCHY.index(role)
    except ValueError:
        return -1


# ─── Password Utils ───────────────────────────────────────────────────────────

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


# ─── JWT Token Utils ──────────────────────────────────────────────────────────

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    JWT payload stamps: sub (user_id), role, team_id, type=access.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalid or expired",
            headers={"WWW-Authenticate": "Bearer"},
        )


def build_token_payload(user: User) -> dict:
    """Build the standard JWT payload carrying role + team_id scope."""
    return {
        "sub": str(user.id),
        "role": user.role,
        "team_id": str(user.team_id) if user.team_id else None,
        "email": user.email,
    }


# ─── OTP (Redis-backed) ───────────────────────────────────────────────────────

def _generate_otp() -> str:
    """6-digit zero-padded numeric OTP."""
    return f"{random.SystemRandom().randint(0, 999999):06d}"


def _otp_redis_key(user_id: str) -> str:
    return f"{settings.OTP_REDIS_PREFIX}{user_id}"


def _otp_attempts_key(user_id: str) -> str:
    return f"{settings.OTP_REDIS_PREFIX}attempts:{user_id}"


async def _get_redis() -> aioredis.Redis:
    """Return a Redis connection from the URL in settings."""
    return await aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )


async def issue_otp(user_id: str) -> str:
    """
    Generate a 6-digit OTP, store in Redis with a 5-minute TTL,
    and return the plain-text OTP for the caller to email to the user.
    """
    otp = _generate_otp()
    redis = await _get_redis()
    try:
        await redis.set(
            _otp_redis_key(user_id),
            otp,
            ex=settings.OTP_EXPIRE_SECONDS,
        )
        # Reset failed-attempt counter on fresh OTP issue
        await redis.delete(_otp_attempts_key(user_id))
        logger.info(f"OTP issued for user {user_id}")
    finally:
        await redis.aclose()
    return otp


async def verify_otp(user_id: str, provided_otp: str) -> bool:
    """
    Validate OTP from Redis.
    - Increments attempt counter on failure.
    - Locks out user after OTP_MAX_ATTEMPTS wrong tries.
    - Deletes OTP from Redis on success (single-use).
    """
    redis = await _get_redis()
    try:
        attempts_key = _otp_attempts_key(user_id)
        attempts = int(await redis.get(attempts_key) or 0)

        if attempts >= settings.OTP_MAX_ATTEMPTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many incorrect OTP attempts. Request a new code.",
            )

        stored_otp = await redis.get(_otp_redis_key(user_id))
        if not stored_otp:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="OTP expired or not found. Please log in again to receive a new code.",
            )

        if stored_otp != provided_otp:
            await redis.incr(attempts_key)
            await redis.expire(attempts_key, settings.OTP_EXPIRE_SECONDS)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid OTP. {settings.OTP_MAX_ATTEMPTS - attempts - 1} attempts remaining.",
            )

        # ✅ Correct — delete OTP (single-use)
        await redis.delete(_otp_redis_key(user_id))
        await redis.delete(attempts_key)
        return True
    finally:
        await redis.aclose()


# ─── Current User Dependency ──────────────────────────────────────────────────

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_token(token)
    user_id: str = payload.get("sub")
    token_type: str = payload.get("type")

    if not user_id or token_type != "access":
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == UUID(user_id)))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    if current_user.is_pending_activation:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account not yet activated. Please complete the invitation workflow.",
        )
    return current_user


# ─── RBAC: Role Scope Guard ───────────────────────────────────────────────────

def get_current_active_user_with_scope(*required_roles: str) -> Callable:
    """
    FastAPI dependency factory enforcing strict role-based access control.

    Usage:
        @router.get("/admin/something")
        async def admin_only(user = Depends(get_current_active_user_with_scope("Admin", "Sales Head"))):
            ...

    Raises HTTP 403 Forbidden immediately if the user's role is not in required_roles.
    Role comparison is exact-match against the stored string role value.
    """
    async def _scope_checker(current_user: User = Depends(get_current_active_user)) -> User:
        if required_roles and current_user.role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied. Your role '{current_user.role}' does not have permission. "
                    f"Required: {list(required_roles)}"
                ),
            )
        return current_user

    return _scope_checker


# Convenience shorthand scope guards
def require_roles(*roles: str) -> Callable:
    """Alias for get_current_active_user_with_scope for backward compatibility."""
    return get_current_active_user_with_scope(*roles)


require_admin = get_current_active_user_with_scope("Admin")
require_sales_head_plus = get_current_active_user_with_scope("Admin", "Sales Head", "Manager")
require_tl_plus = get_current_active_user_with_scope("Admin", "Sales Head", "Manager", "TL")
require_any_agent = get_current_active_user_with_scope(
    "Admin", "Sales Head", "Manager", "TL", "Sales Executive"
)


async def check_module_permission(
    role: str,
    module: str,
    action: str,  # view/add/edit/delete
    db: AsyncSession
) -> bool:
    """
    Check whether the given role has the requested permission on a module.

    Queries the role_permissions table for a (role, module) pair and returns
    the value of the can_{action} column.

    Args:
        role:   The user's role string (e.g. 'TL', 'Sales Executive').
        module: The module identifier (e.g. 'contacts', 'reports.sla').
        action: One of 'view', 'add', 'edit', 'delete'.
        db:     An active AsyncSession instance.

    Returns:
        True if the permission is granted, False if denied or not configured.
    """
    result = await db.execute(
        select(RolePermission).where(
            RolePermission.role == role,
            RolePermission.module == module
        )
    )
    perm = result.scalar_one_or_none()
    if not perm:
        return False
    return getattr(perm, f"can_{action}", False)
